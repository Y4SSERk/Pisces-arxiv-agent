---
title: Pisces ArXiv Research Agent
emoji: ♓
colorFrom: indigo
colorTo: blue
sdk: docker
pinned: false
---

# ♓ Pisces — ArXiv Research Agent

> **Type a research topic → get a full literature review in minutes, for free.**

Pisces is an AI-powered research agent that automates the scientific literature review process. It fetches papers from ArXiv, clusters them by theme using a hybrid TF-IDF + Cosine Similarity approach, detects genuine contradictions using Natural Language Inference (NLI) via LLMs, and synthesizes a structured, cited report streamed live to your browser.

## ✨ Core Features

- **🔍 Intelligent ArXiv Search** — Fetches the latest relevant papers with built-in rate-limit handling.
- **🧹 Precision Cleaning** — 3-stage LaTeX stripping pipeline that preserves critical metrics and numerical data.
- **🧠 Semantic Clustering & Embedding** — Uses Gemini embeddings and a hybrid TF-IDF/Cosine weighting to group papers into thematic clusters.
- **⚔️ Conflict Detection** — Uses Gemini API for NLI grounding to identify factual contradictions across clusters.
- **📝 Live Streaming Synthesis** — Streams a structured literature review (via Gemini-Flash or OpenRouter fallback) using Server-Sent Events (SSE) with inline citations.
- **📊 LLM-as-Judge Evaluation** — Automated scoring of every review on 5 dimensions: Coverage, Accuracy, Coherence, Conflict Quality, and Citation Quality.

## 🏗️ System Architecture

Pisces consists of a **React/Vite Frontend** and a **FastAPI Backend** orchestrating a 5-node LangGraph pipeline.

```mermaid
graph LR
    UI["React Frontend<br/>Vite + TypeScript"] <-->|SSE / REST| API["FastAPI Backend<br/>main.py"]
    API --> G["graph.py<br/>LangGraph Orchestrator"]
    G --> N1["Node 1: Search<br/>ArXiv API"]
    N1 --> N2["Node 2: Clean<br/>LaTeX Regex"]
    N2 --> N3["Node 3: Embed<br/>Gemini + Qdrant (Local)"]
    N3 --> N4["Node 4: Cluster<br/>TF-IDF + NLI Grounding"]
    N4 --> N5["Node 5: Synthesize<br/>Gemini/OpenRouter Streaming"]
    N5 --> END["END"]
    N1 -->|Cache Hit (SQLite)| END
```

### 🛠️ Tech Stack & Infrastructure
- **Frontend**: React, Vite, TypeScript.
- **Backend**: FastAPI, Python, LangGraph, SQLAlchemy, Alembic.
- **Vector Database**: Qdrant (Local persistent file mode via `qdrant-client`, no Docker required).
- **Relational Database**: SQLite (`aiosqlite`) via SQLAlchemy for tracking runs, conversations, and evaluation scores.
- **LLM Providers**: Google Gemini API (Embeddings, NLI, Synthesis) with OpenRouter (`llama-3.3-70b-instruct`) as a circuit-breaker fallback.

## 🚀 Quick Start

### 1. Clone & Install

```bash
git clone https://github.com/Y4SSERk/Pisces-arxiv-agent.git
cd Pisces-arxiv-agent

# Install Backend dependencies
cd backend
uv sync            # or: pip install -e .

# Install Frontend dependencies
cd ../frontend
npm install
```

### 2. Configure Environment

Copy the template and fill in your API keys in the `backend` directory:

```bash
cp .env.example .env   # at the repo root
```

Required keys:
- **Gemini API**: For embeddings, NLI classification, and synthesis.
- **OpenRouter API**: For LLM fallback generation.

### 3. Initialize the SQLite Database

Run Alembic to create the SQLite schema locally:

```bash
cd backend
alembic upgrade head
```

### 4. Run the Application

Start the backend (FastAPI):
```bash
cd backend
uvicorn main:app --reload
```

Start the frontend (Vite):
```bash
cd frontend
npm run dev
```

## ☁️ Deploying to Azure

See [DEPLOY_AZURE.md](DEPLOY_AZURE.md): frontend on Azure Static Web Apps, backend on Azure App Service, with CI on GitHub Actions.

## 📁 Project Structure

```text
pisces/
├── backend/
│   ├── main.py               # FastAPI entry point
│   ├── agent/                # LangGraph orchestration logic
│   ├── services/             # External API clients & Services (Gemini, Qdrant, DB)
│   ├── utils/                # Pure utilities (LaTeX cleaning, hashing, text processing)
│   ├── models/               # Pydantic and SQLAlchemy data models
│   ├── routers/              # FastAPI routers (Chat, History)
│   ├── eval/                 # LLM-as-a-Judge Evaluation Logic
│   └── alembic/              # Database migrations
├── frontend/
│   ├── src/                  # React UI components
│   └── package.json
└── pisces_report_source.json # Single source of truth for architecture tracking
```

## ⚠️ Development Status & Known Issues

Pisces is currently in active development. Note the following known issues:
- **Database Architecture**: Currently uses local SQLite/Qdrant. PostgreSQL migration is planned.
- **Authentication**: JWT authentication using `fastapi-users` is planned but not yet implemented.

## ⚖️ License

MIT © [Yasser KHATTACH](https://github.com/Y4SSERk)

## 🙏 Acknowledgements

Built with [LangGraph](https://github.com/langchain-ai/langgraph) • [FastAPI](https://fastapi.tiangolo.com) • [Google Gemini](https://ai.google.dev/) • [Qdrant](https://qdrant.tech) • [React](https://react.dev).
