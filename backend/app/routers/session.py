from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.auth import SESSION_COOKIE, create_session_token
from app.config import settings
from app.errors import api_error

router = APIRouter()


class SessionRequest(BaseModel):
    password: str


@router.post("/session")
def create_session(payload: SessionRequest, response: Response):
    if payload.password != settings.operator_password:
        raise api_error(401, "unauthenticated", "Invalid operator password.")
    response.set_cookie(
        SESSION_COOKIE,
        create_session_token(),
        httponly=True,
        samesite="lax",
        secure=False,
    )
    return {"status": "ok"}


@router.post("/session/logout")
def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE)
    return {"status": "ok"}
