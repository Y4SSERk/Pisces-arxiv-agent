# Pisces - Architecture Visualisation

This structural diagram outlines the separation of concerns across the Frontend, Backend, Orchestration layer, and Data persistence logic.

```mermaid
flowchart TD
    subgraph Frontend [Client Layer]
        UI[React 19 SPA]
        Tailwind[Tailwind CSS Styling]
        State[React Hooks State Mgt]
    end

    subgraph Backend [Server Layer]
        API[FastAPI Server]
        Router[API Routers]
        SSE[SSE Streaming Interface]
    end

    subgraph Orchestration [Agentic Engine]
        Graph[LangGraph StateGraph]
        Nodes[6 Autonomous Nodes]
        StateDict[PipelineState TypedDict]
    end

    subgraph Databases [Persistence Layer]
        SQLite[(SQLite Relational DB)]
        Qdrant[(Local Qdrant Vector Store)]
    end

    subgraph External [External APIs]
        ArXiv[ArXiv Open API]
        Gemini[Google Gemini API]
        OpenRouter[OpenRouter Fallback API]
    end

    %% Internal Connections
    UI <-->|REST / Server-Sent Events| API
    API --> Graph
    Graph --> Nodes
    Nodes <--> StateDict

    %% Database Connections
    Nodes -->|Runs & Evaluation Logs| SQLite
    Nodes -->|Embeddings & Payload| Qdrant

    %% External Connections
    Nodes -->|XML Metadata| ArXiv
    Nodes -->|Synthesis, NLI, Embeds| Gemini
    Nodes -.->|Synthesis Fallback| OpenRouter

    %% Styling
    classDef frontend fill:#0f172a,stroke:#3b82f6,stroke-width:2px,color:#fff
    classDef backend fill:#1e293b,stroke:#10b981,stroke-width:2px,color:#fff
    classDef orchestration fill:#334155,stroke:#f59e0b,stroke-width:2px,color:#fff
    classDef database fill:#020617,stroke:#6366f1,stroke-width:2px,color:#fff
    classDef external fill:#475569,stroke:#94a3b8,stroke-width:2px,color:#fff

    class UI,Tailwind,State frontend
    class API,Router,SSE backend
    class Graph,Nodes,StateDict orchestration
    class SQLite,Qdrant database
    class ArXiv,Gemini,OpenRouter external
```
