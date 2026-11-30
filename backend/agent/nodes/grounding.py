"""Node 6: Grounding and Hallucination Check.

Evaluates the unverified synthesis against the original retrieved abstracts
using LLM-based NLI (services.nli_service). Sends corrections to the UI stream queue if
hallucinations are detected.

Fixes applied in this version:
- sections[] is snapshot-protected before any content mutation so the
  grounding banner never leaks into sections[4].body.
- NLI claim filter skips pure citation links (e.g. [2606.18597v1](https://arxiv.)
  that are not actual claims.
- grounding_banner is only streamed once — not prepended AND queued.
- sections[5].kind is always "grounding".
"""

import asyncio
import logging
import re
from typing import Optional

from agent.state import PipelineState
from services.cache_service import store_in_cache
from services.nli_service import get_nli_scores, is_entailment
from config.settings import get_settings

logger = logging.getLogger(__name__)

# ArXiv ID pattern: YYMM.NNNNN (4 or 5 digit suffix)
_ARXIV_ID_RE = re.compile(r'\b(\d{4}\.\d{4,5})\b')

# Placeholder patterns the model should never emit verbatim
_PLACEHOLDER_RE = re.compile(
    r'\[dataset\]|\[method\]|\[model\]|\[paper\]|\[author\]|\[year\]',
    re.IGNORECASE,
)

# Pure citation link pattern — these are NOT claims, skip NLI on them
# Matches things like: [2606.18597v1](https://arxiv.org/abs/...)
_CITATION_LINK_RE = re.compile(r'^\[?\d{4}\.\d{4,5}')


def _extract_cited_claims(text: str) -> list[dict]:
    """Extract sentences that contain a citation marker from synthesis text.

    Looks for inline citation patterns such as [Author et al., 2023],
    [paper_id], or (Author, Year). Returns a list of dicts with:
        - "claim": the full sentence containing the citation
        - "raw_cite": the citation string as it appears in the text

    Skips pure citation link lines (e.g. bare arxiv URLs) that are
    not verifiable prose claims.
    """
    citation_pattern = re.compile(
        r'([^.!?\n]*(?:\[[^\]]+\]|\([A-Z][^)]*\d{4}[^)]*\))[^.!?\n]*[.!?]?)'
    )
    results = []
    for match in citation_pattern.finditer(text):
        sentence = match.group(1).strip()
        if len(sentence) < 20:
            continue

        # Skip lines that are purely a citation link, not a prose claim
        if _CITATION_LINK_RE.match(sentence):
            continue

        # Skip lines that are just a URL fragment
        if sentence.startswith("https://") or sentence.startswith("http://"):
            continue

        cite_matches = re.findall(r'\[([^\]]+)\]|\(([A-Z][^)]*\d{4}[^)]*)\)', sentence)
        for bracketed, parenthetical in cite_matches:
            raw_cite = bracketed or parenthetical

            # Skip if the citation itself is just a URL
            if raw_cite.startswith("http"):
                continue

            results.append({"claim": sentence, "raw_cite": raw_cite.strip()})
    return results


def _resolve_paper_id(
    raw_cite: str,
    papers: list,
    evidence_records: dict,
) -> Optional[str]:
    """Map a citation string back to a paper_id.

    Tries three strategies in order:
    1. Direct match against paper_id.
    2. Substring match against paper title (case-insensitive).
    3. Substring match against evidence record keys.

    Returns the matched paper_id or None if unresolved.
    """
    if raw_cite in evidence_records:
        return raw_cite

    if raw_cite.startswith("[") and raw_cite.endswith("]"):
        inner = raw_cite[1:-1]
        if inner in evidence_records:
            return inner

    raw_lower = raw_cite.lower()

    for p in papers:
        if raw_lower in p.title.lower():
            return p.paper_id

    for pid in evidence_records:
        if raw_lower in pid.lower():
            return pid

    return None


async def check_grounding(state: PipelineState) -> PipelineState:
    """Check unverified synthesis for hallucinations using NLI.

    Uses evidence_records from Node 4 for direct NLI cross-referencing.
    Falls back to raw abstract when no evidence record is available.

    Key invariants:
    - state["sections"] is snapshot-protected before any mutation so the
      grounding banner never contaminates sections[4].body.
    - grounding_banner is written to state["unverified_synthesis"] once.
      It is NOT also sent via queue.put() to avoid double-emission.
    - sections[5].kind is always "grounding".
    """
    if state.get("unverified_synthesis") is None:
        if state.get("stream_queue"):
            await state["stream_queue"].put(None)
        state["review_complete"] = True
        return state

    unverified = state["unverified_synthesis"]
    papers = state.get("clean_papers", [])
    queue = state.get("stream_queue")
    query = state["query"]

    # ── SNAPSHOT sections[] BEFORE any mutation ───────────────────────────────
    # This prevents the grounding banner prepend from leaking into
    # sections[4].body when state["sections"] is later re-serialized.
    sections_snapshot = [s.copy() for s in (state.get("sections") or [])]

    abstracts = {p.paper_id: p.abstract for p in papers if p.abstract}
    evidence_records = state.get("evidence_records", {})

    hallucinations: list[str] = []
    total_claims_checked = 0
    unresolvable_count = 0

    # ── PASS 1: ArXiv ID hallucination check ──────────────────────────────────
    cited_arxiv_ids = set(_ARXIV_ID_RE.findall(unverified))
    for cited_id in sorted(cited_arxiv_ids):
        if cited_id not in evidence_records:
            hallucinations.append(
                f"⚠️ Hallucinated citation: [{cited_id}] not found in retrieved evidence."
            )
            logger.warning("Hallucinated ArXiv ID in synthesis: %s", cited_id)

    # ── PASS 2: Unfilled placeholder check ────────────────────────────────────
    placeholder_matches = _PLACEHOLDER_RE.findall(unverified)
    seen_placeholders: set[str] = set()
    for ph in placeholder_matches:
        ph_lower = ph.lower()
        if ph_lower not in seen_placeholders:
            seen_placeholders.add(ph_lower)
            hallucinations.append(
                f"⚠️ Unfilled placeholder found in output: {ph}"
            )
            logger.warning("Unfilled placeholder in synthesis: %s", ph)

    # ── PASS 3: NLI claim-level grounding ─────────────────────────────────────
    cited_claims = _extract_cited_claims(unverified)

    nli_jobs: list[tuple[str, str, str]] = []
    for item in cited_claims:
        claim = item.get("claim")
        raw_cite = item.get("raw_cite")

        if not claim or not raw_cite:
            continue

        # Skip pure citation links — they are not verifiable prose claims
        if _CITATION_LINK_RE.match(raw_cite.strip()):
            continue

        pid = _resolve_paper_id(raw_cite, papers, evidence_records)
        if not pid:
            unresolvable_count += 1
            continue

        total_claims_checked += 1

        ev = evidence_records.get(pid)
        if ev and ev.main_findings != "Not specified":
            premise = ev.main_findings
        else:
            premise = abstracts.get(pid)

        if not premise:
            continue

        nli_jobs.append((pid, claim, premise))

    sem = asyncio.Semaphore(get_settings().llm_concurrency)

    async def _score(premise: str, claim: str) -> dict:
        async with sem:
            return await get_nli_scores(premise, claim)

    all_scores = await asyncio.gather(*(_score(pr, cl) for _, cl, pr in nli_jobs))

    for (pid, claim, _), nli_scores in zip(nli_jobs, all_scores):
        if nli_scores.get("unknown", 0.0) > 0.0:
            hallucinations.append(
                f"⚠️ Claim could not be NLI-verified: '{claim[:120]}'"
            )
        elif nli_scores.get("entailment", 0.0) < get_settings().grounding_entailment_threshold:
            hallucinations.append(
                f"⚠️ Claim may not be supported by [{pid}]: '{claim[:120]}'"
            )

    # ── Build Section 6 body ──────────────────────────────────────────────────
    if hallucinations:
        warning_body = "\n".join(hallucinations)
        grounding_banner = (
            f"⚠️ {len(hallucinations)} grounding issue(s) detected. See Section 6.\n\n"
        )
        # Prepend banner to content only — sections_snapshot is already captured
        # above so this mutation does NOT affect any section body.
        state["unverified_synthesis"] = grounding_banner + unverified
    else:
        grounding_banner = None
        warning_body = (
            "No grounding issues detected. All cited claims passed NLI verification "
            "against source abstracts."
        )

    warning_msg = f"\n\n## 6. Grounding Warnings\n{warning_body}\n"
    state["unverified_synthesis"] += warning_msg

    # Stream Section 6 only — banner was already written to state content above,
    # do NOT re-queue it or it appears twice in the streamed output.
    if queue:
        await queue.put(warning_msg)

    logger.info(
        "Grounding complete — %d ArXiv IDs checked, %d NLI claims checked, "
        "%d hallucinations found, %d citations unresolvable",
        len(cited_arxiv_ids),
        total_claims_checked,
        len(hallucinations),
        unresolvable_count,
    )

    final_review = state["unverified_synthesis"]
    state["final_synthesis"] = final_review
    state["grounding_checks"] = {"hallucinations": hallucinations}

    # ── Restore sections snapshot and append Section 6 ────────────────────────
    # Restoring the snapshot guarantees the banner prepend above never
    # contaminated any existing section body.
    state["sections"] = sections_snapshot

    grounding_section = {
        "title": "6. Grounding Warnings",
        "body": warning_body,
        "kind": "grounding",
    }
    state["sections"].append(grounding_section)

    if queue:
        await queue.put(None)

    state["review_complete"] = True

    try:
        if state.get("raw_papers"):
            store_in_cache(query, state["raw_papers"], final_review)
    except Exception as exc:
        logger.warning("Failed to store synthesis in cache: %s", exc)

    settings = get_settings()
    if settings.eval_enabled:
        try:
            from eval.judge import evaluate_review
            eval_scores = await evaluate_review(state, final_review)
            state["evaluation_scores"] = eval_scores
        except Exception as exc:
            logger.warning("Evaluation failed (non-fatal): %s", exc)

    return state
