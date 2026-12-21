from pathlib import Path
import asyncpg

SCHEMA_PATH = Path(__file__).with_name("schema.sql")

async def init_db(database_url: str):
    if not database_url:
        raise RuntimeError("DATABASE_URL تنظیم نشده است.")
    database_url = database_url.replace("postgres://", "postgresql://", 1)
    pool = await asyncpg.create_pool(database_url, min_size=1, max_size=5)
    try:
        schema = SCHEMA_PATH.read_text(encoding="utf-8")
        async with pool.acquire() as conn:
            await conn.execute(schema)
    except Exception:
        await pool.close()
        raise
    return pool

async def close_db(pool):
    if pool:
        await pool.close()
