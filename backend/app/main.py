from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.storage import init_db
from app.auth import get_current_user
from app.config import settings
from app.routers import health, connections, audit, report
from app.routers.auth import router as auth_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="PostgreSQL Healthcheck",
    description="Sistema de auditoria completa do PostgreSQL",
    version="1.0.0",
    lifespan=lifespan,
    # Desabilita docs em produção se quiser — basta comentar as linhas abaixo
    # docs_url=None, redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.allowed_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

# Rotas públicas (sem autenticação)
app.include_router(health.router, tags=["Health"])
app.include_router(auth_router, tags=["Auth"])

# Rotas protegidas (exigem JWT)
protected = {"dependencies": [Depends(get_current_user)]}
app.include_router(connections.router, prefix="/connections", tags=["Connections"], **protected)
app.include_router(audit.router, prefix="/audit", tags=["Audit"], **protected)
app.include_router(report.router, prefix="/report", tags=["Report"], **protected)
