import asyncio
import logging
from typing import Any

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy import select

from memo.agent.builder import Context, build_agent, get_thread_config
from memo.core.config import settings
from memo.core.db import SessionLocal
from memo.models.job import Job
from memo.models.thread import Thread

logger = logging.getLogger(__name__)


async def claim_job() -> Job | None:
    async with SessionLocal() as session, session.begin():
        job = await session.scalar(
            select(Job)
            .where(Job.status == "queued")
            .order_by(Job.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if job:
            job.status = "running"
            job.attempts += 1
        return job


async def finish_job(job_id: int, status: str, output: str | None = None) -> None:
    async with SessionLocal() as session, session.begin():
        job = await session.get_one(Job, job_id)
        job.status = status
        job.output = output


async def work_once(agent: CompiledStateGraph[Any, Context]) -> bool:
    job = await claim_job()
    if job is None:
        return False

    try:
        async with SessionLocal() as session:
            thread = await session.get_one(Thread, job.thread_id)
            result = await agent.ainvoke(
                {"messages": [{"role": "user", "content": job.text}]},
                config=get_thread_config(thread_id=job.thread_id),
                context=Context(user_id=thread.user_id),
                version="v2",
            )
            if result.interrupts:
                await finish_job(job.id, "waiting")
            else:
                await finish_job(job.id, "done", result.value["messages"][-1].text)
    except Exception:
        logger.exception("작업 %s 실패", job.id)
        await finish_job(job.id, "failed")

    return True


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    url = settings.database_url.replace("+psycopg", "")
    async with AsyncPostgresSaver.from_conn_string(url) as checkpointer:
        await checkpointer.setup()
        agent = build_agent(checkpointer)
        while True:
            if not await work_once(agent):
                await asyncio.sleep(1)


if __name__ == "__main__":
    asyncio.run(main())
