import asyncio
import logging

import numpy as np
from google import genai
from google.genai import types
from google.genai.errors import APIError
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from config.settings import get_settings
from services.llm_service import _gemini_client

logger = logging.getLogger(__name__)

BATCH_SIZE = 100

class EmbeddingError(Exception):
    """Raised when embedding requests fail after all retries."""

@retry(
    wait=wait_exponential(min=1, max=10),
    stop=stop_after_attempt(3),
    retry=retry_if_exception_type(APIError),
    reraise=True,
)
async def _embed_batch(client: genai.Client, texts: list[str], model: str) -> list[list[float]]:
    response = await client.aio.models.embed_content(
        model=model,
        contents=texts,
    )
    return [e.values for e in response.embeddings]

async def embed_texts(texts: list[str]) -> np.ndarray | None:
    settings = get_settings()
    client = _gemini_client(settings.gemini_api_key)
    backup_client = None
    if settings.gemini_backup_api_key:
        backup_client = _gemini_client(settings.gemini_backup_api_key)
        
    all_embeddings = []
    current_model = settings.gemini_embedding_model

    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i : i + BATCH_SIZE]
        logger.info("Embedding batch %d/%d (%d texts) with model %s",
                    i // BATCH_SIZE + 1,
                    (len(texts) + BATCH_SIZE - 1) // BATCH_SIZE,
                    len(batch), current_model)
        try:
            try:
                result = await _embed_batch(client, batch, model=current_model)
            except APIError as e:
                if e.code in (429, 503) and backup_client:
                    logger.warning(f"Embedding API Error {e.code} on primary key. Falling back to BACKUP key.")
                    result = await _embed_batch(backup_client, batch, model=current_model)
                else:
                    raise
            all_embeddings.extend(result)
        except Exception as exc:
            logger.error("Embedding completely failed: %s. Switching to lexical-only mode.", exc)
            return None

    return np.array(all_embeddings, dtype=np.float32)
