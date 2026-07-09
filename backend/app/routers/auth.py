import time
from collections import defaultdict
from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel
from app.auth import create_token, verify_credentials
from app.config import settings

router = APIRouter()

# Rate limiting: máx 10 tentativas por IP em 5 minutos
_attempts: dict[str, list[float]] = defaultdict(list)
_MAX_ATTEMPTS = 10
_WINDOW_SECONDS = 300


def _check_rate_limit(ip: str):
    now = time.monotonic()
    window = _attempts[ip]
    # Remove tentativas antigas fora da janela
    _attempts[ip] = [t for t in window if now - t < _WINDOW_SECONDS]
    if len(_attempts[ip]) >= _MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas tentativas de login. Aguarde 5 minutos.",
        )
    _attempts[ip].append(now)


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    expires_in_hours: int


@router.post("/auth/login", response_model=LoginResponse)
async def login(request: Request, body: LoginRequest):
    ip = request.headers.get("X-Real-IP") or request.headers.get("X-Forwarded-For", "").split(",")[0].strip() or request.client.host
    _check_rate_limit(ip)

    if not verify_credentials(body.username, body.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário ou senha incorretos",
        )
    # Login bem-sucedido — limpa contador do IP
    _attempts.pop(ip, None)

    token = create_token(body.username)
    return LoginResponse(
        access_token=token,
        username=body.username,
        expires_in_hours=settings.jwt_expire_hours,
    )
