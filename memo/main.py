from contextlib import asynccontextmanager

from fastapi import FastAPI
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from memo.agent.builder import build_agent
from memo.core.config import settings
from memo.core.db import engine
from memo.routers import notes, threads, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    url = settings.database_url.replace("+psycopg", "")
    async with AsyncPostgresSaver.from_conn_string(url) as checkpointer:
        await checkpointer.setup()
        app.state.agent = build_agent(checkpointer)
        yield
    await engine.dispose()


app = FastAPI(lifespan=lifespan)
app.include_router(users.router)
app.include_router(notes.router)
app.include_router(threads.router)
