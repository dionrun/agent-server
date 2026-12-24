from fastapi import APIRouter

from memo.core.auth import create_user
from memo.dependencies import SessionDep
from memo.schemas.user import UserOut

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserOut, status_code=201)
async def signup(session: SessionDep) -> UserOut:
    return UserOut(token=await create_user(session))
