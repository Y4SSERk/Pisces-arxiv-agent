"""Node 4: Cluster and Detect Conflicts.

Performs evidence extraction → Evidence-first theme grouping → Automatic Theme Analytics
→ LLM-based contradiction detection on evidence records.

Changes from original:
- _deduplicate_clusters: ensures each paper appears in exactly one cluster
- Conflict detection now runs on ALL pairs (intra + cross-cluster)
- _compute_theme_analytics: injects representative_sentences per cluster
  so synthesis can derive theme names from actual paper content
"""

import asyncio
import json
import logging
from collections import Counter
from utils.path_utils import read_prompt

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity as cos_sim
from sklearn.feature_extraction.text import TfidfVectorizer

from agent.state import PipelineState
from config.settings import get_settings
from models.conflict import ConflictPair
from models.paper import CleanPaper, EvidenceRecord
from services.llm_service import llm_complete, extract_claims_batch, build_claim_extraction_prompt
from services.nli_service import is_contradiction

logger = logging.getLogger(__name__)


async def _extract_evidence_records(papers: list[CleanPaper]) -> dict[str, EvidenceRecord]:
    """Extract structured evidence from paper abstracts via LLM.

    All papers are batched into a single LLM call to minimise API usage.

    Args:
        papers: List of cleaned papers.

    Returns:
        Dict mapping ``paper_id`` to EvidenceRecord object.
    """
    prompt_template = read_prompt("claim_extraction.txt")

    prompt = build_claim_extraction_prompt(papers, prompt_template)

    logger.info("Extracting evidence for %d papers passed in", len(papers))
    try:
        results = await extract_claims_batch(prompt, node="cluster_evidence")
        logger.info("Raw LLM response (first 500 chars) before JSON parsing: %s", str(results)[:500])
        valid_ids = {p.paper_id for p in papers}
        evidence_map: dict[str, EvidenceRecord] = {}
        for entry in results:
            pid = entry.get("paper_id", "")
            if pid in valid_ids:
                try:
                    evidence_map[pid] = EvidenceRecord(**entry)
                except Exception as e:
                    logger.warning("Failed to validate EvidenceRecord for %s: %s", pid, e)
            elif pid:
                logger.warning("Evidence extraction returned hallucinated paper_id: %s", pid)

        logger.info("Extracted %d valid EvidenceRecords for %d papers", len(evidence_map), len(papers))
        return evidence_map
    except Exception as exc:
        logger.error("Evidence extraction failed: %s", exc)
        return {}


def _build_themes_evidence_first(
    evidence_records: dict[str, EvidenceRecord],
    embeddings: dict[str, np.ndarray],
    papers: list[CleanPaper],
    min_sim: float = 0.3,
) -> dict[int, list[CleanPaper]]:
    """Build themes using evidence-field similarity and embedding similarity.

    Args:
        evidence_records: Map of paper_id to EvidenceRecord.
        embeddings: Map of paper_id to embedding array.
        papers: List of papers.
        min_sim: Similarity threshold for grouping.

    Returns:
        Dict mapping cluster id to list of CleanPaper.
    """
    if not papers:
        return {}
    if not evidence_records:
        return {0: papers}

    paper_ids = []
    evidence_texts = []
    for p in papers:
        pid = p.paper_id
        if pid in evidence_records:
            ev = evidence_records[pid]
            text = (
                f"{ev.research_problem} {ev.methodological_family} "
                f"{ev.method_type} {ev.evaluation_strategy} {ev.assumptions}"
            )
            evidence_texts.append(text)
            paper_ids.append(pid)

    if len(evidence_texts) < 2:
        return {0: papers}

    # 1. Evidence-field similarity (Primary)
    vectorizer = TfidfVectorizer(stop_words="english", max_features=1000)
    tfidf_matrix = vectorizer.fit_transform(evidence_texts)
    evidence_sim = cos_sim(tfidf_matrix)

    # 2. Embedding similarity (Secondary)
    n = len(paper_ids)
    embed_sim = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            pid_i = paper_ids[i]
            pid_j = paper_ids[j]
            if pid_i in embeddings and pid_j in embeddings:
                embed_sim[i, j] = cos_sim(
                    embeddings[pid_i].reshape(1, -1),
                    embeddings[pid_j].reshape(1, -1),
                )[0][0]

    # Combine: 0.7 evidence + 0.3 embedding
    combined_sim = 0.7 * evidence_sim + 0.3 * embed_sim

    # Simple greedy clustering
    visited = set()
    clusters: dict[int, list[CleanPaper]] = {}
    cluster_idx = 0
    paper_map = {p.paper_id: p for p in papers}

    for i in range(n):
        if i in visited:
            continue
        cluster_pids = [paper_ids[i]]
        visited.add(i)

        for j in range(i + 1, n):
            if j not in visited and combined_sim[i, j] >= min_sim:
                cluster_pids.append(paper_ids[j])
                visited.add(j)

        clusters[cluster_idx] = [paper_map[pid] for pid in cluster_pids if pid in paper_map]
        cluster_idx += 1

    # Papers with no evidence → standalone clusters
    missing_pids = set(p.paper_id for p in papers) - set(paper_ids)
    for pid in missing_pids:
        clusters[cluster_idx] = [paper_map[pid]]
        cluster_idx += 1

    logger.info("Evidence-first clustering generated %d themes", len(clusters))
    return clusters


def _avg_sim_to_cluster(
    pid: str,
    cluster_papers: list[CleanPaper],
    embeddings: dict[str, np.ndarray],
) -> float:
    """Return average cosine similarity of pid to all other papers in cluster.

    Used to break ties when a paper appears in multiple clusters after greedy
    assignment. Falls back to 0.0 when embeddings are unavailable.
    """
    if pid not in embeddings:
        return 0.0
    vec = embeddings[pid].reshape(1, -1)
    scores = []
    for p in cluster_papers:
        if p.paper_id == pid or p.paper_id not in embeddings:
            continue
        scores.append(
            float(cos_sim(vec, embeddings[p.paper_id].reshape(1, -1))[0][0])
        )
    return float(np.mean(scores)) if scores else 0.0


def _deduplicate_clusters(
    clusters: dict[int, list[CleanPaper]],
    embeddings: dict[str, np.ndarray],
) -> dict[int, list[CleanPaper]]:
    """Ensure each paper appears in exactly one cluster.

    The greedy forward pass can assign paper j to multiple seeds when its
    similarity exceeds min_sim for more than one cluster head. This function
    resolves such duplicates by keeping the paper in the cluster where it has
    the highest average cosine similarity to other members.

    Args:
        clusters: Raw cluster dict from _build_themes_evidence_first.
        embeddings: Map of paper_id to embedding vector (may be empty).

    Returns:
        Cleaned cluster dict with no duplicate paper assignments and no
        empty clusters.
    """
    # Build: paper_id → list of cluster ids that claimed it
    paper_to_clusters: dict[str, list[int]] = {}
    for cid, papers in clusters.items():
        for p in papers:
            paper_to_clusters.setdefault(p.paper_id, []).append(cid)

    duplicates = {pid: cids for pid, cids in paper_to_clusters.items() if len(cids) > 1}
    if not duplicates:
        return clusters

    logger.info(
        "Deduplicating %d papers that appear in multiple clusters: %s",
        len(duplicates),
        list(duplicates.keys()),
    )

    for pid, cids in duplicates.items():
        # Pick the cluster where this paper has highest avg sim to other members
        best_cid = max(
            cids,
            key=lambda cid: _avg_sim_to_cluster(pid, clusters[cid], embeddings),
        )
        # Remove from all other clusters
        for cid in cids:
            if cid != best_cid:
                clusters[cid] = [p for p in clusters[cid] if p.paper_id != pid]

    # Drop clusters that became empty after deduplication
    cleaned = {cid: papers for cid, papers in clusters.items() if papers}
    removed = len(clusters) - len(cleaned)
    if removed:
        logger.info("Dropped %d empty cluster(s) after deduplication", removed)

    return cleaned


def _compute_evidence_strength(
    cluster_papers: list[CleanPaper],
    evidence_records: dict[str, EvidenceRecord],
) -> str:
    """Label evidence density without inflation.

    High: 3+ papers with aligned methodology.
    Medium: 2 partially aligned papers, or 3+ with partial overlap.
    Low: 1 paper or weak thematic linkage.
    """
    num_papers = len(cluster_papers)
    if num_papers <= 1:
        return "Low"

    families: list[str] = []
    methods: list[str] = []
    for paper in cluster_papers:
        ev = evidence_records.get(paper.paper_id)
        if not ev:
            continue
        if ev.methodological_family != "Not specified":
            families.append(ev.methodological_family.strip().lower())
        if ev.method_type != "Not specified":
            methods.append(ev.method_type.strip().lower())

    family_counts = Counter(families)
    method_counts = Counter(methods)
    top_family_count = family_counts.most_common(1)[0][1] if family_counts else 0
    top_method_count = method_counts.most_common(1)[0][1] if method_counts else 0
    aligned_count = max(top_family_count, top_method_count)

    if num_papers >= 3 and aligned_count >= 3:
        return "High"
    if num_papers == 2 and aligned_count >= 2:
        return "Medium"
    if num_papers >= 3 and aligned_count >= 2:
        return "Medium"
    return "Low"


def _compute_theme_analytics(
    clusters: dict[int, list[CleanPaper]],
    evidence_records: dict[str, EvidenceRecord],
) -> dict[int, dict]:
    """Compute per-cluster analytics for synthesis consumption.

    Adds ``representative_sentences`` — the top method_type + main_findings
    strings per paper — so the synthesis model can derive theme names from
    actual paper content rather than inventing them from scratch.
    """
    analytics = {}
    for cid, cluster_papers in clusters.items():
        methods = []
        limitations = []
        assumptions = []
        datasets = []
        representative_sentences = []

        for p in cluster_papers:
            if p.paper_id in evidence_records:
                ev = evidence_records[p.paper_id]
                if ev.method_type != "Not specified":
                    methods.append(ev.method_type)
                if ev.stated_limitations != "Not specified":
                    limitations.append(ev.stated_limitations)
                if ev.assumptions != "Not specified":
                    assumptions.append(ev.assumptions)
                if ev.dataset_or_benchmark != "Not specified":
                    datasets.append(ev.dataset_or_benchmark)
                # Build representative sentence from the most specific evidence fields
                parts = []
                if ev.method_type != "Not specified":
                    parts.append(ev.method_type)
                if ev.main_findings != "Not specified":
                    parts.append(ev.main_findings)
                if parts:
                    representative_sentences.append(
                        f"[{p.paper_id}] " + " — ".join(parts[:2])
                    )

        analytics[cid] = {
            "papers_per_theme": len(cluster_papers),
            "unique_methods": list(set(methods))[:3],
            "shared_limitations": list(set(limitations))[:3],
            "shared_assumptions": list(set(assumptions))[:3],
            "shared_datasets": list(set(datasets))[:3],
            "evidence_strength": _compute_evidence_strength(cluster_papers, evidence_records),
            # Injected so synthesis.txt can name themes from evidence, not abstracts
            "representative_sentences": representative_sentences[:5],
        }
    return analytics


_CONFLICT_DETECTION_SYSTEM = (
    "You are a scientific contradiction and divergence detector. Evaluate pairs of papers using their extracted evidence records. "
    "Actively surface: (1) conflicting conclusions on the same problem, (2) methodological differences under similar conditions, "
    "(3) differing reported outcomes or metrics. "
    "Report a high contradiction_score when findings are incompatible OR when comparable setups yield materially different conclusions. "
    "Do NOT manufacture false disagreements, but do NOT collapse genuine tension into 'complementary' language. "
    "Summaries must be specific and neutral, ideally: '[A] suggests X, while [B] reports Y under similar conditions.' "
    "Respond ONLY with valid JSON — no markdown fences, no explanation."
)

_CONFLICT_DETECTION_TEMPLATE = """\
Evaluate each pair of evidence records below.
Return a JSON array where each element has:
- "pair_index": the 0-based index of the pair
- "contradiction_score": float from 0.0 (no tension) to 1.0 (direct contradiction or strong divergent outcomes)
- "summary": one sentence describing the disagreement, methodological divergence, or outcome difference. If score < 0.5, write "Complementary findings" or "No contradiction".

Pairs:
{pairs_json}

Return ONLY the JSON array. No markdown. No explanation."""


async def _detect_conflicts_evidence(
    pairs: list[tuple],
    paper_titles: dict[str, str],
    threshold: float = 0.75,
    batch_size: int = 15,
) -> list[ConflictPair]:
    if not pairs:
        return []

    conflicts: list[ConflictPair] = []

    sem = asyncio.Semaphore(get_settings().llm_concurrency)

    async def _run_batch(batch_start: int) -> list[ConflictPair]:
        found: list[ConflictPair] = []
        async with sem:
            batch = pairs[batch_start : batch_start + batch_size]
            pairs_for_prompt = []
            for i, item in enumerate(batch):
                ev_a: EvidenceRecord = item[0]
                ev_b: EvidenceRecord = item[1]
                pairs_for_prompt.append({
                    "pair_index": i,
                    "paper_a": {
                        "findings": ev_a.main_findings,
                        "assumptions": ev_a.assumptions,
                        "evaluation": ev_a.evaluation_strategy,
                    },
                    "paper_b": {
                        "findings": ev_b.main_findings,
                        "assumptions": ev_b.assumptions,
                        "evaluation": ev_b.evaluation_strategy,
                    },
                })

            prompt = _CONFLICT_DETECTION_TEMPLATE.replace(
                "{pairs_json}", json.dumps(pairs_for_prompt, ensure_ascii=False, indent=2)
            )

            try:
                raw = await llm_complete(
                    prompt,
                    system_prompt=_CONFLICT_DETECTION_SYSTEM,
                    node="cluster_conflict_detection",
                    temperature=0.1,
                    max_tokens=1500,
                )

                raw = raw.strip()
                if raw.startswith("```"):
                    raw = raw.split("\n", 1)[-1]
                if raw.endswith("```"):
                    raw = raw.rsplit("```", 1)[0]
                if raw.startswith("json"):
                    raw = raw[4:].strip()
                raw = raw.strip()

                results = json.loads(raw)

                for entry in results:
                    idx = entry.get("pair_index", -1)
                    score = float(entry.get("contradiction_score", 0.0))
                    summary = entry.get("summary", "")

                    if score >= threshold and 0 <= idx < len(batch):
                        item = batch[idx]
                        found.append(ConflictPair(
                            paper_a_id=item[2],
                            paper_b_id=item[3],
                            paper_a_title=paper_titles.get(item[2], "Unknown"),
                            paper_b_title=paper_titles.get(item[3], "Unknown"),
                            claim_a=item[0].main_findings,
                            claim_b=item[1].main_findings,
                            nli_score=score,
                            conflict_summary=summary,
                        ))

            except Exception as exc:
                logger.warning(
                    "LLM conflict detection failed for batch %d-%d: %s",
                    batch_start,
                    batch_start + len(batch),
                    exc,
                )
                return found
        return found

    results_per_batch = await asyncio.gather(
        *(_run_batch(b) for b in range(0, len(pairs), batch_size))
    )
    for found in results_per_batch:
        conflicts.extend(found)

    logger.info(
        "LLM conflict detection: %d/%d pairs above threshold %.2f",
        len(conflicts),
        len(pairs),
        threshold,
    )
    return conflicts


async def cluster_and_detect_conflicts(state: PipelineState) -> PipelineState:
    settings = get_settings()
    papers = state.get("clean_papers", [])

    # 1. Structured Evidence Extraction
    evidence_records = await _extract_evidence_records(papers)
    state["evidence_records"] = evidence_records

    # DEBUG — remove after diagnosis
    print("DEBUG evidence_records:", list(state.get("evidence_records", {}).keys()))
    print("DEBUG papers:", [p.paper_id for p in state.get("clean_papers", [])])
    print("DEBUG evidence (raw):", list(state.get("evidence", [])))

    if len(evidence_records) == 0:
        state["errors"].append("CRITICAL: evidence extraction returned 0 records")
        state["evidence_quality"] = "failed"
    elif len(evidence_records) < len(papers) * 0.5:
        state["errors"].append(
            f"WARNING: evidence extraction partial — {len(evidence_records)}/{len(papers)} papers"
        )
        state["evidence_quality"] = "partial"
    else:
        state["evidence_quality"] = "ok"

    # 2. Evidence-First Theme Construction
    paper_embeddings: dict[str, np.ndarray] = {}
    if state.get("embeddings") is not None and state.get("paper_ids"):
        paper_embeddings = {
            paper_id: state["embeddings"][i]
            for i, paper_id in enumerate(state["paper_ids"])
        }

    clusters = _build_themes_evidence_first(
        evidence_records, paper_embeddings, papers, min_sim=0.25
    )

    # FIX: Deduplicate — ensure each paper belongs to exactly one cluster
    clusters = _deduplicate_clusters(clusters, paper_embeddings)
    state["clusters"] = clusters

    # 3. Theme Analytics (now includes representative_sentences)
    state["theme_analytics"] = _compute_theme_analytics(clusters, evidence_records)

    # 4. Conflict Detection — ALL pairs, both intra- and cross-cluster
    # Original code skipped intra-cluster pairs, silently dropping contradictions
    # between papers that happen to share a theme. Removed that guard entirely.
    if evidence_records:
        paper_titles = {p.paper_id: p.title for p in papers}
        pairs = []
        paper_ids = list(evidence_records.keys())
        MAX_PAIRS = 500

        for i, pid_a in enumerate(paper_ids):
            if len(pairs) >= MAX_PAIRS:
                break
            for pid_b in paper_ids[i + 1:]:
                if len(pairs) >= MAX_PAIRS:
                    break
                # No cluster-assignment filter — check ALL pairs
                pairs.append(
                    (evidence_records[pid_a], evidence_records[pid_b], pid_a, pid_b)
                )

        conflicts = await _detect_conflicts_evidence(
            pairs,
            paper_titles,
            threshold=settings.conflict_nli_threshold,
        )
        state["conflicts"] = conflicts
    else:
        state["conflicts"] = []

    return state
