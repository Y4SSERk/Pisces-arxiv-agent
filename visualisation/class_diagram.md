# Pisces — Class Diagram

100% verified against the actual source code. No fabricated fields or relationships.

```mermaid
classDiagram
    direction TB

    %% ─────────────────────────────────────────
    %%  CENTRAL PIPELINE STATE
    %% ─────────────────────────────────────────
    class PipelineState {
        <<TypedDict>>
        +str query
        +str arxiv_query
        +int max_results
        +str run_id
        +bool cache_hit
        +list~RawPaper~ raw_papers
        +list~CleanPaper~ clean_papers
        +list~str~ paper_ids
        +ndarray embeddings
        +dict~int,list~ clusters
        +dict~str,EvidenceRecord~ evidence_records
        +dict theme_analytics
        +list~ConflictPair~ conflicts
        +dict gap_result
        +str unverified_synthesis
        +str final_synthesis
        +dict grounding_checks
        +dict evaluation_scores
        +Queue stream_queue
        +bool review_complete
        +list~str~ errors
    }

    %% ─────────────────────────────────────────
    %%  PYDANTIC DATA MODELS
    %% ─────────────────────────────────────────
    class RawPaper {
        <<Pydantic>>
        +str paper_id
        +str title
        +str abstract
        +list~str~ authors
        +str published
        +list~str~ categories
        +str url
    }

    class CleanPaper {
        <<Pydantic>>
        +str paper_id
        +str title
        +str abstract
        +list~str~ authors
        +date published
        +HttpUrl url
        +abstract_min_length()
        +cap_authors()
    }

    class EvidenceRecord {
        <<Pydantic>>
        +str paper_id
        +str research_problem
        +str research_goal
        +str method_type
        +str model_type
        +str dataset_or_benchmark
        +str evaluation_strategy
        +str main_findings
        +str claimed_advantages
        +str stated_limitations
        +str assumptions
        +str future_work
        +str methodological_family
        +str contribution_type
    }

    class ConflictPair {
        <<Pydantic>>
        +str paper_a_id
        +str paper_b_id
        +str paper_a_title
        +str paper_b_title
        +str claim_a
        +str claim_b
        +float nli_score
        +str conflict_summary
    }

    %% ─────────────────────────────────────────
    %%  SQLALCHEMY ORM MODELS (SQLite)
    %% ─────────────────────────────────────────
    class Conversation {
        <<SQLAlchemy>>
        +UUID id
        +str query
        +datetime created_at
    }

    class Run {
        <<SQLAlchemy>>
        +UUID id
        +UUID conversation_id
        +str status
        +str final_review
        +int paper_count
        +int cluster_count
        +int conflict_count
        +float eval_coverage
        +float eval_accuracy
        +float eval_coherence
        +float eval_conflict_qual
        +float eval_citation_qual
        +float eval_overall
        +datetime created_at
    }

    %% ─────────────────────────────────────────
    %%  SERVICE LAYER
    %% ─────────────────────────────────────────
    class QdrantService {
        <<service>>
        +ensure_collection()
        +upsert_vectors()
        +search_by_metadata()
    }

    class QdrantConnectionManager {
        <<singleton>>
        -QdrantClient _instance
        +get_client() QdrantClient
    }

    class db_service {
        <<functions>>
        +create_conversation()
        +create_run()
        +update_run_status()
        +get_all_conversations()
        +get_conversation_runs()
    }

    class llm_service {
        <<functions>>
        +llm_complete()
        +extract_claims_batch()
        +build_synthesis_prompt()
        +build_claim_extraction_prompt()
    }

    %% ─────────────────────────────────────────
    %%  RELATIONSHIPS
    %% ─────────────────────────────────────────

    %% PipelineState holds data models
    PipelineState "1" *-- "1..*" RawPaper        : raw_papers
    PipelineState "1" *-- "1..*" CleanPaper       : clean_papers
    PipelineState "1" *-- "0..*" ConflictPair     : conflicts
    PipelineState "1" *-- "0..*" EvidenceRecord   : evidence_records

    %% DB Relationship — Conversation owns Runs
    Conversation "1" *-- "1..*" Run              : runs

    %% Services used by pipeline (dashed usage)
    PipelineState ..> llm_service  : «uses»
    PipelineState ..> db_service   : «uses» via run_id
    PipelineState ..> QdrantService : «uses» in Node 3

    %% db_service operates on ORM models
    db_service ..> Conversation : «creates / queries»
    db_service ..> Run          : «creates / updates»

    %% QdrantService internal delegation
    QdrantService --> QdrantConnectionManager : delegates to
```

> **Design Notes (verified from source code):**
>
> - `clusters` in `PipelineState` is `dict[int, list[CleanPaper]]` — there is **no separate Cluster model class**.
> - `embeddings` is `Optional[np.ndarray]` — `None` if embedding fails, triggering lexical-only fallback.
> - `Conversation` is created in the **FastAPI router** before the graph runs; `PipelineState` only carries the resulting `run_id` string.
> - `QdrantService` implements `VectorStoreInterface` (ABC in `models/interfaces.py`).
> - Persistence target is **SQLite** (`sqlite+aiosqlite:///./test.db`) via SQLAlchemy async engine.
> - `llm_service.py` contains a `CircuitBreaker` class that manages per-provider failure counts and 60-second cooldowns across Gemini Flash, Gemini Backup, and OpenRouter.
