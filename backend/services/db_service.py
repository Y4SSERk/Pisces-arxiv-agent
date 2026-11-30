import uuid
from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.db_models import Conversation, Run

async def create_conversation(session: AsyncSession, query: str) -> Conversation:
    conv = Conversation(query=query)
    session.add(conv)
    await session.commit()
    await session.refresh(conv)
    return conv

async def get_all_conversations(session: AsyncSession) -> List[Conversation]:
    result = await session.execute(
        select(Conversation).order_by(Conversation.created_at.desc())
    )
    return list(result.scalars().all())

async def create_run(session: AsyncSession, conversation_id: uuid.UUID) -> Run:
    run = Run(conversation_id=conversation_id, status="running")
    session.add(run)
    await session.commit()
    await session.refresh(run)
    return run

async def update_run_status(session: AsyncSession, run_id: uuid.UUID, status: str, **kwargs) -> Optional[Run]:
    result = await session.execute(select(Run).where(Run.id == run_id))
    run = result.scalars().first()
    if run:
        run.status = status
        for key, value in kwargs.items():
            setattr(run, key, value)
        await session.commit()
        await session.refresh(run)
    return run

async def get_conversation_runs(session: AsyncSession, conversation_id: uuid.UUID) -> List[Run]:
    result = await session.execute(
        select(Run).where(Run.conversation_id == conversation_id).order_by(Run.created_at.desc())
    )
    return list(result.scalars().all())
