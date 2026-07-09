import os
from fastapi import APIRouter
from app.database import test_connection

router = APIRouter()

def _get_version() -> str:
    version_file = os.path.join(os.path.dirname(__file__), "..", "..", "..", "VERSION")
    try:
        with open(os.path.abspath(version_file)) as f:
            return f.read().strip()
    except FileNotFoundError:
        return "0.0.0"

APP_VERSION = _get_version()


@router.get("/health")
async def health():
    return {"status": "ok", "service": "pg-healthcheck", "version": APP_VERSION}


@router.get("/version")
async def version():
    return {"version": APP_VERSION}


@router.post("/test-connection")
async def test_conn(body: dict):
    result = await test_connection(
        host=body.get("host", "localhost"),
        port=body.get("port", 5432),
        database=body.get("database", "postgres"),
        user=body.get("user", "postgres"),
        password=body.get("password", ""),
    )
    return result
