from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app import storage

router = APIRouter()


class ConnectionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    host: str = Field(..., min_length=1)
    port: int = Field(5432, ge=1, le=65535)
    database: str = Field(..., min_length=1)
    user: str = Field(..., min_length=1)
    # Sem campo password — nunca persiste


@router.get("")
async def list_connections():
    rows = await storage.list_connections()
    return [
        {
            "id": r["id"],
            "name": r["name"],
            "host": r["host"],
            "port": r["port"],
            "database": r["database"],
            "user": r["user_name"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


@router.post("", status_code=201)
async def create_connection(body: ConnectionCreate):
    conn_id = await storage.create_connection(
        name=body.name,
        host=body.host,
        port=body.port,
        database=body.database,
        user=body.user,
    )
    return {"id": conn_id, "name": body.name}


@router.delete("/{conn_id}", status_code=204)
async def delete_connection(conn_id: int):
    row = await storage.get_connection(conn_id)
    if not row:
        raise HTTPException(status_code=404, detail="Connection not found")
    await storage.delete_connection(conn_id)
