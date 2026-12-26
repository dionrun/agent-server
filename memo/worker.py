import asyncio
import logging
from typing import Any

from langgraph.graph.state import CompiledStateGraph
from sqlalchemy import select

from memo.agent.builder import Context, get_thread_config, open_agent
from memo.core.db import SessionLocal
from memo.models import Job, Thread
from memo.models.job import JobStatus
from memo.services.runs import is_waiting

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


async def finish_job(job_id: int, status: JobStatus, output: str | None = None) -> None:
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
        # 여기부터는 오래 걸리므로 DB 연결을 돌려준 뒤에 실행한다.
        if await is_waiting(agent, thread):
            # 접수한 뒤에 앞선 작업이 승인 대기에 들어간 경우
            await finish_job(
                job.id, "failed", "승인 대기 중인 대화라 실행하지 않았어요."
            )
            return True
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
    async with open_agent() as agent:
        while True:
            if not await work_once(agent):
                await asyncio.sleep(1)


if __name__ == "__main__":
    asyncio.run(main())
