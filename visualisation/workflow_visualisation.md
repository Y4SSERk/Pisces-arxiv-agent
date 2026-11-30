# Pisces - Workflow Visualisation

A high-level view of the data transformation pipeline from initial query to final grounded report.

```mermaid
flowchart LR
    A([User Query]) --> B[1. Search & Fetch]
    
    subgraph Processing Pipeline [Core Processing]
        direction LR
        B -->|Raw Papers| C[2. Clean LaTeX]
        C -->|Clean Papers| D[3. Embed Vectors]
        D -->|Embeddings| E[4a. Thematic Clustering]
        E -->|Clusters| F[4b. NLI Conflict Detection]
    end
    
    F -->|Conflicts + Evidence| G[5. Live Synthesis]
    
    subgraph Delivery & Validation [Output Phase]
        direction LR
        G -->|Streamed Output| H[6. Grounding Check]
        H -->|Scores| I([Validated Final Report])
    end

    %% Styling
    classDef input fill:#1e3a8a,stroke:#3b82f6,stroke-width:2px,color:#fff
    classDef processing fill:#0f172a,stroke:#14b8a6,stroke-width:2px,color:#fff
    classDef output fill:#064e3b,stroke:#10b981,stroke-width:2px,color:#fff
    
    class A input
    class B,C,D,E,F processing
    class G,H,I output
```
