# Pisces — Sequential Diagram

Verified against `backend/routers/chat.py`, `backend/agent/graph.py`, and all node implementations.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant React as React Frontend
    participant API as FastAPI (chat.py)
    participant DB as SQLite (db_service)
    participant Graph as LangGraph Engine
    participant ArXiv as ArXiv API
    participant Gemini as Gemini API
    participant Qdrant as Qdrant (Local File)

    User->>React: Enters research query
    React->>API: POST /api/chat {query}

    API->>DB: create_conversation(query)
    DB-->>API: Conversation {id}
    API->>DB: create_run(conversation_id)
    DB-->>API: Run {id, status="running"}

    API->>Graph: asyncio.create_task(graph.ainvoke(initial_state))
    API-->>React: StreamingResponse (SSE, text/event-stream)

    Note over Graph: Node 1 — arxiv_search

    Graph->>ArXiv: GET feed?search_query=... (+ asyncio.sleep(5))
    ArXiv-->>Graph: Raw Atom/XML papers

    alt cache_hit == True
        Graph-->>Graph: route_after_search → END
        Note over Graph: Pipeline terminates immediately
    else cache_hit == False
        Note over Graph: Node 2 — clean_papers
        Graph->>Graph: 3-stage LaTeX regex clean<br/>Pydantic CleanPaper validation

        Note over Graph: Node 3 — embed_and_store
        Graph->>Gemini: embed_texts(title + abstract) × N papers
        Gemini-->>Graph: np.ndarray [N × 768]
        Graph->>Gemini: filter_by_relevance(embeddings, query)
        Gemini-->>Graph: Filtered papers + embeddings
        Graph->>Qdrant: upsert_papers(ids, vectors, payloads)
        Qdrant-->>Graph: OK (or degraded mode on failure)
        Graph->>DB: update_run_status(run_id, "running", paper_count=N)

        Note over Graph: Node 4 — cluster_and_detect_conflicts
        Graph->>Gemini: extract_claims_batch(abstracts) → EvidenceRecords
        Gemini-->>Graph: Structured evidence per paper
        Graph->>Graph: Hybrid TF-IDF + cosine clustering (0.7/0.3)
        Graph->>Gemini: NLI conflict check on ALL claim pairs
        Gemini-->>Graph: ConflictPair list (nli_score > 0.75)

        Note over Graph: Node 5 — synthesize_review
        Graph->>Gemini: stream generate_content(synthesis prompt)

        loop SSE Token Streaming
            Gemini-->>Graph: Markdown token chunk
            Graph->>Graph: asyncio.Queue.put(token)
            Graph-->>React: data: {"text": "..."} (SSE event)
        end

        Note over Graph: Node 6 — check_grounding
        Graph->>Gemini: Grounding check + LLM-as-Judge eval
        Gemini-->>Graph: 5-dimension rubric scores

        Graph->>Graph: asyncio.Queue.put(None) [sentinel → close stream]
        Graph->>DB: update_run_status(run_id, "complete", eval scores)
    end

    React-->>User: Renders formatted review + evaluation scores
```
