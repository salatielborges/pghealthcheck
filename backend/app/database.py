import asyncpg
from typing import Optional


async def get_connection(host: str, port: int, database: str,
                          user: str, password: str,
                          timeout: float = 10.0) -> asyncpg.Connection:
    return await asyncpg.connect(
        host=host,
        port=port,
        database=database,
        user=user,
        password=password,
        timeout=timeout,
        command_timeout=3600.0,  # pgstatindex pode demorar muito
    )


async def test_connection(host: str, port: int, database: str,
                           user: str, password: str) -> dict:
    try:
        conn = await get_connection(host, port, database, user, password, timeout=5.0)
        version = await conn.fetchval("SELECT version()")
        pg_version = await conn.fetchval("SELECT current_setting('server_version_num')::int")
        await conn.close()
        return {"ok": True, "version": version, "version_num": pg_version}
    except Exception as e:
        return {"ok": False, "error": str(e)}
