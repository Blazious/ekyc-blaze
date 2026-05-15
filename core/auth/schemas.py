from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class SignupRequest(BaseModel):
    email: str
    phone_number: str
    full_name: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


class AuthTokenResponse(BaseModel):
    user_id: str
    email: str
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class MeResponse(BaseModel):
    user_id: str
    email: str
    full_name: str | None
    phone_number: str | None


class RefreshResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"

