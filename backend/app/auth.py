from fastapi import Request
from itsdangerous import BadSignature, URLSafeSerializer

from app.config import settings
from app.errors import api_error

SESSION_COOKIE = "studio_session"
serializer = URLSafeSerializer(settings.operator_session_secret, salt="studio-session")


def create_session_token() -> str:
    return serializer.dumps({"role": "operator"})


def require_operator(request: Request) -> None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise api_error(401, "unauthenticated", "Operator session required.")
    try:
        payload = serializer.loads(token)
    except BadSignature as exc:
        raise api_error(401, "unauthenticated", "Operator session required.") from exc
    if payload.get("role") != "operator":
        raise api_error(401, "unauthenticated", "Operator session required.")
