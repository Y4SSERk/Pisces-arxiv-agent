import uuid
from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_async_session
from services.db_service import get_all_conversations, get_conversation_runs

router = APIRouter(prefix="/api/history", tags=["history"])

@router.get("/conversations")
async def list_conversations(
    session: AsyncSession = Depends(get_async_session)
):
    """Get all conversations."""
    convs = await get_all_conversations(session)
    return [{"id": c.id, "query": c.query, "created_at": c.created_at} for c in convs]

@router.get("/conversations/{conversation_id}/runs")
async def list_runs(
    conversation_id: uuid.UUID,
    session: AsyncSession = Depends(get_async_session)
):
    """Get all runs for a specific conversation."""
    runs = await get_conversation_runs(session, conversation_id)
    return [
        {
            "id": r.id,
            "status": r.status,
            "cluster_count": r.cluster_count,
            "conflict_count": r.conflict_count,
            "created_at": r.created_at,
            "completed_at": r.completed_at
        }
        for r in runs
    ]
