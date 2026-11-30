import asyncio

from config.settings import get_settings
import json
import logging
from fastapi import APIRouter, Depends, Request

from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from database import get_async_session
from services.run_logger import get_run_logger
from services.db_service import create_conversation, create_run, update_run_status

from agent.graph import build_graph

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["chat"])

# Initialize the LangGraph graph
graph = build_graph()

async def event_generator(queue: asyncio.Queue):
    """Generator that yields SSE events from the queue."""
    while True:
        try:
            message = await queue.get()
            if message is None:
                # Sentinel value indicating completion
                break
            
            # Format as SSE event
            yield f"data: {json.dumps({'text': message})}\n\n"
        except asyncio.CancelledError:
            logger.info("Client disconnected from SSE stream")
            break
        except Exception as exc:
            logger.error(f"SSE generator error: {exc}")
            yield f"data: {json.dumps({'error': str(exc)})}\n\n"
            break

@router.post("")
async def start_chat(
    request: Request,
    payload: dict,
    session: AsyncSession = Depends(get_async_session)
):
    query = payload.get("query")
    if not query:
        return {"error": "Query is required"}, 400

    # 1. Create Conversation & Run in DB
    conv = await create_conversation(session, query)
    run = await create_run(session, conv.id)
    # Initialize per-run logger
    run_logger = get_run_logger(str(run.id))
    run_logger.info(f"Run {run.id} started for query: {query}")

    # 2. Prepare Pipeline State
    queue = asyncio.Queue()

    initial_state = {
        "query": query,
        "max_results": get_settings().max_results,
        "run_id": str(run.id),
        "stream_queue": queue,
        "errors": []
    }

    # 3. Fire-and-forget LangGraph execution
    async def run_pipeline():
        try:
            await graph.ainvoke(initial_state)
            await update_run_status(session, run.id, "complete")
        except Exception as exc:
            logger.error(f"Pipeline failed: {exc}")
            await update_run_status(session, run.id, "failed")


    asyncio.create_task(run_pipeline())

    # 4. Return SSE StreamingResponse
    return StreamingResponse(
        event_generator(queue),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive"
        }
    )
