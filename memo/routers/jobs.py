from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from memo.dependencies import SessionDep, ThreadDep, UserDep
from memo.models.job import Job
from memo.models.thread import Thread
from memo.schemas.job import JobIn, JobOut

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/{thread_id}/jobs", response_model=JobOut, status_code=202)
async def create_job(body: JobIn, thread: ThreadDep, session: SessionDep) -> Job:
    job = Job(
        thread_id=thread.id,
        text=body.text,
    )
    session.add(job)
    await session.commit()
    await session.refresh(job)
    return job


@router.get("/{job_id}", response_model=JobOut)
async def get_job(job_id: int, user: UserDep, session: SessionDep):
    statement = (
        select(Job)
        .join(Thread, Thread.id == Job.thread_id)
        .where(Job.id == job_id, Thread.user_id == user.id)
    )
    if job := await session.scalar(statement):
        return job
    raise HTTPException(status_code=404, detail="작업이 없습니다")
