from __future__ import annotations

import sys
from pathlib import Path

import bcrypt
from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# Ensure monorepo root is importable when running directly from `core/auth/`.
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.auth.dependencies import get_current_user, get_db_session
from core.auth.jwt import create_access_token
from core.auth.schemas import (
    AuthTokenResponse,
    LoginRequest,
    MeResponse,
    RefreshResponse,
    SignupRequest,
)
from core.database.models import User


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


app = FastAPI(title="KYC Auth Service", version="1.0.0")


@app.post("/auth/signup", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
async def signup(
    req: SignupRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AuthTokenResponse:
    existing = await session.execute(select(User).where(User.email == req.email))
    user = existing.scalar_one_or_none()
    if user is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered.")

    hashed_password = hash_password(req.password)
    user = User(
        email=req.email,
        phone_number=req.phone_number,
        full_name=req.full_name,
        hashed_password=hashed_password,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)

    access_token = create_access_token(user_id=str(user.id), email=user.email)
    return AuthTokenResponse(
        user_id=str(user.id),
        email=user.email,
        access_token=access_token,
        token_type="bearer",
    )


@app.post("/auth/login", response_model=AuthTokenResponse)
async def login(
    req: LoginRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AuthTokenResponse:
    result = await session.execute(select(User).where(User.email == req.email))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    if not verify_password(req.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    access_token = create_access_token(user_id=str(user.id), email=user.email)
    return AuthTokenResponse(
        user_id=str(user.id),
        email=user.email,
        access_token=access_token,
        token_type="bearer",
    )


@app.get("/auth/me", response_model=MeResponse)
async def me(current_user: User = Depends(get_current_user)) -> MeResponse:
    return MeResponse(
        user_id=str(current_user.id),
        email=current_user.email,
        full_name=current_user.full_name,
        phone_number=current_user.phone_number,
    )


@app.post("/auth/refresh", response_model=RefreshResponse)
async def refresh_token(current_user: User = Depends(get_current_user)) -> RefreshResponse:
    new_access_token = create_access_token(user_id=str(current_user.id), email=current_user.email)
    return RefreshResponse(access_token=new_access_token, token_type="bearer")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("core.auth.main:app", host="0.0.0.0", port=8010, reload=False)

