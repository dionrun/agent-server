import hashlib
import secrets
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from memo.core.db import get_session
from memo.models import User

bearer = HTTPBearer(auto_error=False)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def create_user(session: AsyncSession) -> str:
    token = secrets.token_urlsafe(32)
    user = User(token_hash=hash_token(token))
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return token


async def current_user(
    session: Annotated[AsyncSession, Depends(get_session, scope="function")],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if credentials:
        statement = select(User).where(
            User.token_hash == hash_token(credentials.credentials)
        )
        if user := await session.scalar(statement):
            return user
    raise HTTPException(
        401, "로그인이 필요합니다.", headers=({"WWW-Authenticate": "Bearer"})
    )
