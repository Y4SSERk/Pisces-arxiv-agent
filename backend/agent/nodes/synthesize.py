"""Node 5: Synthesize Review — stream a literature review via Gemini (OpenRouter fallback).

Constructs a structured prompt from clusters and conflicts, streams
tokens through ``state["stream_queue"]`` for SSE consumption by the frontend, and
triggers the LLM-as-judge evaluation post-completion.

Changes from original:
- Gap detection no longer short-circuits when conflicts == 0.
  Gaps derive from theme_analytics limitations, not from conflict count.
- _build_gap_prompt now injects evidence fields (method_type,
  stated_limitations, assumptions) alongside title/abstract so the gap
  LLM reasons from structured evidence, not raw text.
- build_synthesis_prompt_with_evidence replaces the bare
  build_synthesis_prompt call, injecting EvidenceRecord fields per paper
  so synthesis.txt receives structured evidence, not just abstracts.
- papers_context block injected for Section 5 so the LLM receives
  real paper_ids and titles — preventing fabricated citations in the
  Canonical Paper Map.
"""

import asyncio
import json
import logging
import jsonschema
from sklearn.feature_extraction.text import TfidfVectorizer
from utils.path_utils import read_prompt

from agent.state import PipelineState
from config.settings import get_settings
from services.cache_service import store_in_cache
from services.llm_service import llm_complete, build_synthesis_prompt

logger = logging.getLogger(__name__)


GAP_SCHEMA = {
    "type": "object",
    "properties": {
        "gaps": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "cluster_id": {"type": "integer"},
                    "description": {"type": "string"},
                    "priority": {"type": "string", "enum": ["high", "medium", "low"]},
                },
                "required": ["cluster_id", "description", "priority"],
            },
        },
        "summary": {"type": "string"},
        "errors": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["gaps", "summary", "errors"],
}

_GAP_DETECTION_SYSTEM = (
    "You are a scientific research gap validator. Review algorithmically generated gap candidates "
    "using theme analytics and structured evidence records. "
    "Validate, rank, and explain the top 3 gaps strongly supported by evidence. "
    "Do NOT invent gaps outside the candidates. "
    "Each gap description MUST embed: (1) root cause — why the gap persists, "
    "(2) evidence anchor — specific paper-level justification using the method_type, "
    "stated_limitations, and assumptions fields provided, "
    "(3) real-world consequence — concrete impact. "
    "Derive gaps from the specific methodological choices and limitations recorded in the evidence, "
    "not from general field knowledge. "
    "Avoid generic gaps like 'lack of data' unless explicitly present in stated_limitations. "
    "Respond ONLY with valid JSON conforming to the following JSON schema: \n"
    "{\n"
    '  "type": "object",\n'
    '  "properties": {\n'
    '    "gaps": {\n'
    '      "type": "array",\n'
    '      "items": {\n'
    '        "type": "object",\n'
    '        "properties": {\n'
    '          "cluster_id": {"type": "integer"},\n'
    '          "description": {"type": "string"},\n'
    '          "priority": {"type": "string", "enum": ["high", "medium", "low"]}\n'
    '        },\n'
    '        "required": ["cluster_id", "description", "priority"]\n'
    '      }\n'
    '    },\n'
    '    "summary": {"type": "string"},\n'
    '    "errors": {"type": "array", "items": {"type": "string"}}\n'
    '  },\n'
    '  "required": ["gaps", "summary", "errors"]\n'
    "}"
)


def _generate_gap_candidates(theme_analytics: dict) -> list[dict]:
    candidates = []
    for cid, analytics in theme_analytics.items():
        if len(analytics.get("shared_limitations", [])) > 0:
            candidates.append({
                "cluster_id": cid,
                "reason": "Recurring limitation",
                "detail": analytics["shared_limitations"],
            })
        if analytics.get("evidence_strength") == "Low":
            candidates.append({
                "cluster_id": cid,
                "reason": "Weak validation strength",
                "detail": "Theme relies on sparse evidence (1-2 papers)",
            })
        if not analytics.get("shared_datasets"):
            candidates.append({
                "cluster_id": cid,
                "reason": "Missing benchmark coverage",
                "detail": "No shared dataset standard found",
            })
    return candidates


def _build_gap_prompt(
    clusters: dict,
    conflicts: list,
    query: str,
    gap_candidates: list,
    evidence_records: dict,
) -> str:
    """Build the gap detection prompt with structured evidence per paper.

    Injects method_type, stated_limitations, and assumptions alongside
    title/abstract so the LLM reasons from structured evidence fields, not
    just raw text. This is the key change that prevents generic gap output.
    """
    clusters_info = {}
    for cid, papers in clusters.items():
        cluster_entries = []
        for p in papers:
            if not p.abstract:
                continue
            entry: dict = {"title": p.title, "abstract": p.abstract}
            ev = evidence_records.get(p.paper_id)
            if ev:
                entry["evidence"] = {
                    "method_type": ev.method_type,
                    "stated_limitations": ev.stated_limitations,
                    "assumptions": ev.assumptions,
                    "dataset_or_benchmark": ev.dataset_or_benchmark,
                    "main_findings": ev.main_findings,
                }
            cluster_entries.append(entry)
        clusters_info[cid] = cluster_entries

    conflicts_info = [
        {
            "paper_a": c.paper_a_id,
            "paper_b": c.paper_b_id,
            "description": c.conflict_summary,
        }
        for c in conflicts
    ]
    limitations_summary = {}
    for cid, papers in clusters.items():
        for p in papers:
            ev = evidence_records.get(p.paper_id)
            if ev and ev.stated_limitations != "Not specified":
                limitations_summary[p.paper_id] = {
                    "title": p.title,
                    "stated_limitation": ev.stated_limitations,
                    "dataset": ev.dataset_or_benchmark,
                    "method": ev.method_type,
                }

    user_content = {
        "query": query,
        "gap_candidates": gap_candidates,
        "limitations_summary": limitations_summary,
        "clusters": clusters_info,
        "conflicts": conflicts_info,
    }
    return json.dumps(user_content, ensure_ascii=False)


def _detect_gaps_tfidf(clusters: dict, errors: list) -> dict:
    gaps = []
    for cid, papers in clusters.items():
        try:
            texts = [f"{p.title} {p.abstract}" for p in papers if p.abstract]
            if not texts:
                continue
            vectorizer = TfidfVectorizer(max_features=5, stop_words="english")
            vectorizer.fit(texts)
            keywords = list(vectorizer.vocabulary_.keys())
            keywords_str = ", ".join(keywords)
            gaps.append({
                "cluster_id": int(cid),
                "description": f"Underexplored area within cluster {cid} focusing on: {keywords_str}.",
                "priority": "low",
            })
        except Exception as exc:
            logger.warning("TF-IDF extraction failed for cluster %s: %s", cid, exc)
            gaps.append({
                "cluster_id": int(cid),
                "description": f"Thematic area for cluster {cid} requires further exploration.",
                "priority": "low",
            })
    return {
        "gaps": gaps,
        "summary": "TF-IDF fallback gap detection because LLM calls failed.",
        "errors": errors,
    }


async def _generate_gap_result_llm(state: PipelineState) -> dict:
    clusters = state.get("clusters", {})
    conflicts = state.get("conflicts", [])
    evidence_records = state.get("evidence_records", {})
    query = state["query"]

    gap_candidates = _generate_gap_candidates(state.get("theme_analytics", {}))
    state["gap_candidates"] = gap_candidates

    # FIX: Gaps derive from theme_analytics limitations, NOT from conflict count.
    # Original: short-circuited to empty when len(conflicts) == 0, causing all
    # gaps to fall through to TF-IDF garbage. Removed that guard.
    if not clusters:
        return {"gaps": [], "summary": "No clusters available.", "errors": []}

    if not evidence_records:
        return {"gaps": [], "summary": "Gap detection skipped: no evidence records available.", "errors": ["evidence_records empty"]}

    if not gap_candidates:
        return {"gaps": [], "summary": "No gap candidates generated from theme analytics.", "errors": []}

    prompt = _build_gap_prompt(clusters, conflicts, query, gap_candidates, evidence_records)
    errors = []

    for attempt in range(2):
        try:
            raw = await asyncio.wait_for(
                llm_complete(
                    prompt,
                    system_prompt=_GAP_DETECTION_SYSTEM,
                    node="synthesize_gaps",
                    temperature=0.1,
                ),
                timeout=15,
            )
            raw = raw.strip()
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[-1]
            if raw.endswith("```"):
                raw = raw.rsplit("```", 1)[0]
            raw = raw.strip()

            result = json.loads(raw)
            jsonschema.validate(instance=result, schema=GAP_SCHEMA)
            return result
        except Exception as exc:
            errors.append(f"Attempt {attempt + 1} failed: {exc}")
            logger.warning("Gap detection attempt %d failed: %s", attempt + 1, exc)
            await asyncio.sleep(2 if attempt == 0 else 4)

    logger.warning("Both gap detection LLM attempts failed. Engaging TF-IDF fallback.")
    return _detect_gaps_tfidf(clusters, errors)


def _build_papers_context_block(
    clusters: dict,
    evidence_records: dict,
) -> str:
    """Build the AVAILABLE PAPERS block for Section 5.

    Returns a plaintext block listing every paper with its real paper_id,
    title, and cluster label. Injected into the prompt so the LLM cannot
    invent author names, years, or ArXiv IDs for Section 5.
    """
    lines = []
    for cid, papers in clusters.items():
        for p in papers:
            ev = evidence_records.get(p.paper_id)
            cluster_label = str(cid)
            if ev:
                # Use cluster label from analytics if present, else cluster id
                cluster_label = str(cid)
            lines.append(
                f"- paper_id: {p.paper_id}\n"
                f"  cite_as: [{p.paper_id}]\n"
                f"  title: {p.title}\n"
                f"  cluster: {cluster_label}"
            )
    return "\n".join(lines) if lines else "(no papers available)"


def _build_synthesis_prompt_with_evidence(state: PipelineState) -> str:
    """Construct the synthesis prompt, injecting structured evidence per paper.

    This replaces the bare build_synthesis_prompt call. The key difference:
    each paper entry inside clusters_json now carries its EvidenceRecord fields
    (method_type, main_findings, stated_limitations, assumptions,
    dataset_or_benchmark, methodological_family) so synthesis.txt operates on
    structured evidence, not just title + abstract.

    The theme_analytics block also carries representative_sentences (added in
    cluster.py) so the model derives theme names from actual paper content.

    A papers_context block is appended for Section 5 so the model uses only
    real paper_ids from the retrieved set — preventing hallucinated citations
    in the Canonical Paper Map.

    Args:
        state: Full pipeline state.

    Returns:
        Formatted prompt string ready for the synthesis LLM.
    """
    template = read_prompt("synthesis.txt")

    clusters = state.get("clusters", {})
    evidence_records = state.get("evidence_records", {})
    conflicts = state.get("conflicts", [])
    theme_analytics = state.get("theme_analytics", {})
    gap_result = state.get("gap_result", {})
    query = state.get("query", "")

    # Build enriched clusters_json: each paper carries its evidence fields
    clusters_serializable = {}
    for cid, papers in clusters.items():
        cluster_entries = []
        for p in papers:
            entry: dict = {
                "paper_id": p.paper_id,
                "title": p.title,
                "citation": getattr(p, "citation", f"[{p.paper_id}]"),
                "cite_as": f"[{p.paper_id}]",
                "abstract": p.abstract or "",
            }
            ev = evidence_records.get(p.paper_id)
            if ev:
                entry["evidence"] = {
                    "research_problem": ev.research_problem,
                    "method_type": ev.method_type,
                    "model_type": ev.model_type,
                    "methodological_family": ev.methodological_family,
                    "dataset_or_benchmark": ev.dataset_or_benchmark,
                    "evaluation_strategy": ev.evaluation_strategy,
                    "main_findings": ev.main_findings,
                    "claimed_advantages": ev.claimed_advantages,
                    "stated_limitations": ev.stated_limitations,
                    "assumptions": ev.assumptions,
                    "contribution_type": ev.contribution_type,
                }
            cluster_entries.append(entry)
        clusters_serializable[str(cid)] = cluster_entries

    # Conflicts serialization
    conflicts_serializable = [
        {
            "paper_a_id": c.paper_a_id,
            "paper_a_title": c.paper_a_title,
            "paper_b_id": c.paper_b_id,
            "paper_b_title": c.paper_b_title,
            "claim_a": c.claim_a,
            "claim_b": c.claim_b,
            "conflict_summary": c.conflict_summary,
            "score": c.nli_score,
        }
        for c in conflicts
    ]

    # Theme analytics serialization (includes representative_sentences from cluster.py)
    theme_analytics_serializable = {
        str(cid): analytics for cid, analytics in theme_analytics.items()
    }

    # Gaps serialization
    gaps_serializable = gap_result.get("gaps", []) if gap_result else []

    # FIX 3: Build the AVAILABLE PAPERS block for Section 5.
    # This gives the model an explicit list of real paper_ids so it cannot
    # invent author names or ArXiv IDs in the Canonical Paper Map.
    papers_context_block = _build_papers_context_block(clusters, evidence_records)

    prompt = (
        template
        .replace("{query}", query)
        .replace("{theme_analytics_json}", json.dumps(theme_analytics_serializable, ensure_ascii=False, indent=2))
        .replace("{clusters_json}", json.dumps(clusters_serializable, ensure_ascii=False, indent=2))
        .replace("{conflicts_json}", json.dumps(conflicts_serializable, ensure_ascii=False, indent=2))
        .replace("{gaps_json}", json.dumps(gaps_serializable, ensure_ascii=False, indent=2))
        .replace("{papers_context}", papers_context_block)
    )

    return prompt


async def synthesize_review(state: PipelineState) -> PipelineState:
    """Generate the final literature review markdown using Gemini.

    Consumes the pipeline context and streams output to the UI queue.
    """
    if not state.get("clean_papers"):
        await state["stream_queue"].put(
            "No papers retrieved from ArXiv. This is usually a rate limit (429) — wait 30 seconds and retry."
        )
        await state["stream_queue"].put(None)
        state["review_complete"] = True
        state["gap_result"] = {"gaps": [], "summary": "No papers retrieved.", "errors": []}
        return state

    queue = state.get("stream_queue")
    query = state["query"]
    run_id = state["run_id"]

    logger.info("Node 5 — Synthesizing review for: %s", query[:60])

    # Gap detection (decoupled from conflict count)
    try:
        gap_result = await _generate_gap_result_llm(state)
        state["gap_result"] = gap_result
    except Exception as exc:
        logger.error("Gap result generation failed: %s", exc)
        state["gap_result"] = {
            "gaps": [],
            "summary": "Gap result generation failed.",
            "errors": [str(exc)],
        }
        state["errors"].append(f"Gap detection failed: {exc}")

    # Build prompt with structured evidence injected per paper
    prompt = _build_synthesis_prompt_with_evidence(state)

    # FIX 1: Single canonical evidence guard.
    # Uses `populated` to detect the case where evidence_records exists as a
    # dict but all values are falsy/empty — the only case where synthesis will
    # be degraded. This is the ONE AND ONLY place this warning may fire.
    evidence_records = state.get("evidence_records") or {}
    populated = any(bool(v) for v in evidence_records.values()) if evidence_records else False

    if not populated:
        if queue:
            await queue.put(
                "⚠️ Evidence extraction failed — synthesis will be low quality\n\n"
            )
        logger.warning("synthesize_review: evidence_records empty or all values falsy")

    logger.info(
        "evidence_records count: %d, populated: %s",
        len(evidence_records),
        populated,
    )

    accumulated_review = ""

    try:
        stream_gen = await llm_complete(prompt, stream=True, node="synthesize_review")

        async for chunk in stream_gen:
            accumulated_review += chunk
            if queue:
                await queue.put(chunk)

        state["unverified_synthesis"] = accumulated_review

        # None sentinel is sent by Node 6 after grounding checks complete
        state["review_complete"] = False
        logger.info("Unverified synthesis complete — %d characters", len(accumulated_review))

    except Exception as exc:
        state["errors"].append(f"Synthesis failed: {exc}")
        if queue:
            await queue.put(f"\n\n[Synthesis Error: {exc}]")
            await queue.put(None)
        logger.error("Synthesis failed: %s", exc)

    return state
