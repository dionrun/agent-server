from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from memo.agent.builder import open_agent
from memo.core.db import engine
from memo.routers import jobs, notes, threads, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with open_agent() as agent:
        app.state.agent = agent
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
