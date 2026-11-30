# Pisces — LangGraph Pipeline Graph

Verified against `backend/agent/graph.py`. Reflects the actual compiled StateGraph exactly:
- `route_after_search` → returns `END` on cache hit, `"clean_papers"` otherwise
- `route_after_embed` → **always** returns `"cluster_and_detect_conflicts"` (fallback bypass is structurally wired but not activated)
- `route_after_cluster` → always returns `"synthesize_review"`

```mermaid
flowchart TD

    %% ── Node styles ────────────────────────────────────────────
    classDef startend    fill:#1e293b,stroke:#ef4444,stroke-width:2.5px,color:#fff,font-weight:bold
    classDef pipeline    fill:#0f172a,stroke:#14b8a6,stroke-width:2px,color:#e2e8f0
    classDef conditional fill:#1e293b,stroke:#f59e0b,stroke-width:2px,color:#fbbf24,font-style:italic
    classDef external    fill:#1e3a5f,stroke:#3b82f6,stroke-width:1.5px,color:#93c5fd

    %% ── Start / End ────────────────────────────────────────────
    START(["▶ START"]):::startend
    END_CACHE(["■ END\n(cache hit)"]):::startend
    END_FULL(["■ END\n(full run)"]):::startend

    %% ── Decision Gates ─────────────────────────────────────────
    D1{"cache_hit?"}:::conditional

    %% ── Pipeline Nodes ─────────────────────────────────────────
    N1["Node 1 · arxiv_search\n────────────────\nArXiv Atom/RSS fetch\nasyncio.sleep(5) rate-limit\nSHA-256 query hashing"]:::pipeline

    N2["Node 2 · clean_papers\n────────────────\n3-stage LaTeX regex clean\nPydantic CleanPaper validation\n50-word abstract minimum"]:::pipeline

    N3["Node 3 · embed_and_store\n────────────────\nGemini text-embedding-004 (768-dim)\nRelevance filter (cosine threshold)\nQdrant upsert (local file mode)\nSQLite run status update"]:::pipeline

    N4["Node 4 · cluster_and_detect_conflicts\n────────────────\nGemini claim extraction → EvidenceRecord\nHybrid TF-IDF (0.7) + cosine (0.3) clustering\nGemini NLI on ALL claim pairs\nConflictPair if nli_score ≥ 0.75"]:::pipeline

    N5["Node 5 · synthesize_review\n────────────────\nGemini streaming (gemini-2.0-flash-lite)\nOpenRouter fallback (llama-3.3-70b)\nTokens → asyncio.Queue → SSE"]:::pipeline

    N6["Node 6 · check_grounding\n────────────────\nClaim-level hallucination check\nGemini LLM-as-Judge\n5-dimension rubric scoring\nSQLite persistence of scores"]:::pipeline

    %% ── Flow ───────────────────────────────────────────────────
    START --> N1
    N1    --> D1

    D1 -->|"Yes → route_after_search\nreturns END"| END_CACHE
    D1 -->|"No → route_after_search\nreturns clean_papers"| N2

    N2 --> N3

    N3 -->|"route_after_embed\nalways → cluster_and_detect_conflicts"| N4

    N4 -->|"route_after_cluster\nalways → synthesize_review"| N5

    N5 --> N6
    N6 --> END_FULL

    %% ── Annotation ─────────────────────────────────────────────
    NOTE["⚠ Design note:\nThe embedding fallback path\n(embed fail → skip clustering)\nis structurally wired in graph.py\nbut route_after_embed is hardcoded\nto always proceed to Node 4."]:::external
    N3 -.->|"see note"| NOTE
```
