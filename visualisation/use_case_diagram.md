# Pisces — Use Case Diagram

Verified against `backend/routers/chat.py`, `backend/routers/history.py`, and all pipeline nodes.

```mermaid
flowchart TB

    %% ── Actor ──────────────────────────────────────────────────
    User((Researcher /\nStudent))

    %% ── System Boundary ────────────────────────────────────────
    subgraph Pisces ["Pisces System Boundary"]
        direction TB

        subgraph Input ["Query & Configuration"]
            UC1(["Submit Research Query"])
            UC2(["Configure Max Results"])
        end

        subgraph Pipeline ["Automated Pipeline (6 Nodes)"]
            UC3(["Fetch ArXiv Papers"])
            UC4(["Clean & Normalize Abstracts"])
            UC5(["Generate & Store Embeddings"])
            UC6(["Cluster Themes & Detect Conflicts"])
            UC7(["Stream Literature Review"])
            UC8(["Grounding Check & Evaluation"])
        end

        subgraph Output ["Review Output"]
            UC9(["View Live Streamed Review"])
            UC10(["Inspect Detected Conflicts"])
            UC11(["View Grounding & Eval Scores"])
        end

        subgraph History ["Session Management"]
            UC12(["View Conversation History"])
            UC13(["Browse Past Runs"])
        end
    end

    %% ── External Systems ───────────────────────────────────────
    ArXiv[[ArXiv Open API]]
    Gemini[[Google Gemini API]]
    OpenRouter[[OpenRouter API\n(LLM Fallback)]]
    Qdrant[(Qdrant\nLocal Vector Store)]
    SQLite[(SQLite\nLocal Database)]

    %% ── Actor → Use Cases ──────────────────────────────────────
    User --> UC1
    User --> UC2
    User --> UC9
    User --> UC10
    User --> UC11
    User --> UC12
    User --> UC13

    %% ── Include relationships ──────────────────────────────────
    UC1 -.->|«include»| UC3
    UC3 -.->|«include»| UC4
    UC4 -.->|«include»| UC5
    UC5 -.->|«include»| UC6
    UC6 -.->|«include»| UC7
    UC7 -.->|«include»| UC8

    UC9 -.->|«include»| UC7
    UC10 -.->|«include»| UC6
    UC11 -.->|«include»| UC8
    UC13 -.->|«include»| UC12

    %% ── System → External ─────────────────────────────────────
    UC3 -->|fetch papers| ArXiv
    UC5 -->|embed texts| Gemini
    UC6 -->|extract claims / NLI| Gemini
    UC7 -->|stream synthesis| Gemini
    UC7 -.->|«extend» fallback| OpenRouter
    UC8 -->|LLM-as-judge eval| Gemini
    UC5 -->|upsert vectors| Qdrant
    UC8 -->|persist scores| SQLite
    UC12 -->|query conversations| SQLite
    UC13 -->|query runs| SQLite

    %% ── Styling ────────────────────────────────────────────────
    classDef actor    fill:#1d4ed8,stroke:#1e40af,stroke-width:2px,color:#fff
    classDef usecase  fill:#0f172a,stroke:#14b8a6,stroke-width:1.5px,color:#e2e8f0,rx:20
    classDef external fill:#334155,stroke:#64748b,stroke-width:1.5px,color:#e2e8f0

    class User actor
    class UC1,UC2,UC3,UC4,UC5,UC6,UC7,UC8,UC9,UC10,UC11,UC12,UC13 usecase
    class ArXiv,Gemini,OpenRouter,Qdrant,SQLite external
```
