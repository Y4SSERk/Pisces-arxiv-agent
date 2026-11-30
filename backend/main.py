import logging
from pathlib import Path

_log_dir = Path(__file__).resolve().parent / "logs"
_log_dir.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(_log_dir / "backend.log", encoding="utf-8"),
    ],
)
# Silence noisy third-party loggers
for _noisy in ("numba", "httpx", "httpcore", "hpack", "markdown_it", "qdrant_client"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import engine, Base
from routers import chat, history
from services.qdrant_service import QdrantService

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize Qdrant collection on startup
    logger.info("Initializing Qdrant collection...")
    try:
        qdrant = QdrantService()
        qdrant.ensure_collection()
    except Exception as e:
        logger.error(f"Failed to initialize Qdrant at startup: {e}")
        logger.warning("FastAPI booting in degraded mode (Qdrant unavailable).")
    yield
    logger.info("Shutting down...")

app = FastAPI(title="Pisces ArXiv Agent API", lifespan=lifespan)

# CORS config for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API routes
app.include_router(chat.router)
app.include_router(history.router)

@app.get("/health")
async def health_check():
    return {"status": "ok"}
