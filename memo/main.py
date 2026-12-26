from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from memo.agent.builder import build_agent
from memo.core.config import settings
from memo.core.db import engine
from memo.routers import jobs, notes, threads, users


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
app.include_router(jobs.router)

# 프론트엔드 데모: http://127.0.0.1:8000/demo/
DEMO_DIR = Path(__file__).parent.parent / "demo"
app.mount("/demo", StaticFiles(directory=DEMO_DIR, html=True), name="demo")
