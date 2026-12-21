async def get_courses(pool):
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT id, title FROM courses WHERE is_active=TRUE ORDER BY title")

async def get_schedule(pool):
    async with pool.acquire() as conn:
        return await conn.fetch("""
            SELECT c.id, c.title, e.exam_date, e.exam_time
            FROM courses c LEFT JOIN exam_info e ON e.course_id=c.id
            WHERE c.is_active=TRUE
            ORDER BY e.exam_date NULLS LAST, e.exam_time NULLS LAST, c.title
        """)

async def add_course(pool, title):
    async with pool.acquire() as conn:
        return await conn.fetchval(
            "INSERT INTO courses(title) VALUES($1) ON CONFLICT(title) DO UPDATE SET is_active=TRUE RETURNING id", title
        )

async def get_exam_info(pool, course_id):
    async with pool.acquire() as conn:
        return await conn.fetchrow("""
            SELECT c.title, e.exam_date, e.exam_time, e.location, e.details
            FROM courses c LEFT JOIN exam_info e ON e.course_id=c.id
            WHERE c.id=$1 AND c.is_active=TRUE
        """, course_id)

async def set_exam_info(pool, course_id, exam_date, exam_time, location, details):
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO exam_info(course_id, exam_date, exam_time, location, details)
            VALUES($1,$2,$3,$4,$5)
            ON CONFLICT(course_id) DO UPDATE SET
                exam_date=EXCLUDED.exam_date, exam_time=EXCLUDED.exam_time,
                location=EXCLUDED.location, details=EXCLUDED.details, updated_at=NOW()
        """, course_id, exam_date, exam_time, location, details)

async def get_resources(pool, course_id, kind):
    async with pool.acquire() as conn:
        return await conn.fetch("""
            SELECT title, telegram_file_id FROM resources
            WHERE course_id=$1 AND kind=$2 AND is_active=TRUE ORDER BY created_at DESC
        """, course_id, kind)

async def add_resource(pool, course_id, kind, title, file_id, file_unique_id, uploaded_by):
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO resources(course_id, kind, title, telegram_file_id, telegram_file_unique_id, uploaded_by)
            VALUES($1,$2,$3,$4,$5,$6)
        """, course_id, kind, title, file_id, file_unique_id, uploaded_by)

async def get_media(pool, kind):
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT id, title FROM media WHERE kind=$1 AND is_active=TRUE ORDER BY title", kind)

async def get_media_item(pool, media_id):
    async with pool.acquire() as conn:
        return await conn.fetchrow("""
            SELECT id, kind, title, release_year, genre, description
            FROM media WHERE id=$1 AND is_active=TRUE
        """, media_id)

async def add_media(pool, kind, title, year, genre, description):
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO media(kind,title,release_year,genre,description) VALUES($1,$2,$3,$4,$5)
        """, kind, title, year, genre, description)
