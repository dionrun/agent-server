from contextlib import asynccontextmanager

from fastapi import FastAPI

from memo.agent.builder import build_agent
from memo.core.db import engine
from memo.routers import notes, threads, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.agent = build_agent()
    yield
    await engine.dispose()


app = FastAPI(lifespan=lifespan)
app.include_router(users.router)
app.include_router(notes.router)
app.include_router(threads.router)
