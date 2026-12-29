async def get_courses(pool):
    async with pool.acquire() as c: return await c.fetch("SELECT id,title FROM courses WHERE is_active=TRUE ORDER BY id ASC")
async def get_schedule(pool):
    async with pool.acquire() as c: return await c.fetch("SELECT c.id,c.title,e.exam_date,e.exam_time FROM courses c LEFT JOIN exam_info e ON e.course_id=c.id WHERE c.is_active=TRUE ORDER BY e.exam_date NULLS LAST,e.exam_time NULLS LAST,c.id ASC")
async def add_course(pool,title):
    async with pool.acquire() as c: return await c.fetchval("INSERT INTO courses(title) VALUES($1) ON CONFLICT(title) DO UPDATE SET is_active=TRUE RETURNING id",title)
async def rename_course(pool,cid,title):
    async with pool.acquire() as c: return await c.execute("UPDATE courses SET title=$2 WHERE id=$1 AND is_active=TRUE",cid,title)
async def delete_course(pool,cid):
    async with pool.acquire() as c:
        async with c.transaction():
            await c.execute("UPDATE courses SET is_active=FALSE WHERE id=$1",cid)
            await c.execute("UPDATE resources SET is_active=FALSE WHERE course_id=$1",cid)
            await c.execute("DELETE FROM exam_info WHERE course_id=$1",cid)
async def get_exam_info(pool,cid):
    async with pool.acquire() as c: return await c.fetchrow("SELECT c.title,e.exam_date,e.exam_time,e.location,e.details FROM courses c LEFT JOIN exam_info e ON e.course_id=c.id WHERE c.id=$1 AND c.is_active=TRUE",cid)
async def set_exam_info(pool,cid,d,t,loc,details):
    async with pool.acquire() as c: await c.execute("INSERT INTO exam_info(course_id,exam_date,exam_time,location,details) VALUES($1,$2,$3,$4,$5) ON CONFLICT(course_id) DO UPDATE SET exam_date=EXCLUDED.exam_date,exam_time=EXCLUDED.exam_time,location=EXCLUDED.location,details=EXCLUDED.details,updated_at=NOW()",cid,d,t,loc,details)
async def delete_exam(pool,cid):
    async with pool.acquire() as c: return await c.execute("DELETE FROM exam_info WHERE course_id=$1",cid)
async def get_professors_for_resources(pool,cid,kind):
    async with pool.acquire() as c:
        return await c.fetch("""SELECT DISTINCT p.id,p.name FROM professors p
            JOIN resources r ON r.professor_id=p.id
            WHERE p.course_id=$1 AND p.is_active=TRUE AND r.kind=$2 AND r.is_active=TRUE
            ORDER BY p.name""",cid,kind)
async def has_general_resources(pool,cid,kind):
    async with pool.acquire() as c:
        return await c.fetchval("SELECT EXISTS(SELECT 1 FROM resources WHERE course_id=$1 AND professor_id IS NULL AND kind=$2 AND is_active=TRUE)",cid,kind)
async def get_resources(pool,cid,kind,professor_id="all"):
    async with pool.acquire() as c:
        if professor_id == "all":
            return await c.fetch("SELECT r.id,r.course_id,r.title,r.telegram_file_id,r.kind,r.professor_id,p.name AS professor_name FROM resources r LEFT JOIN professors p ON p.id=r.professor_id WHERE r.course_id=$1 AND r.kind=$2 AND r.is_active=TRUE ORDER BY r.created_at DESC",cid,kind)
        if professor_id is None:
            return await c.fetch("SELECT id,course_id,title,telegram_file_id,kind,professor_id,NULL::TEXT AS professor_name FROM resources WHERE course_id=$1 AND kind=$2 AND professor_id IS NULL AND is_active=TRUE ORDER BY created_at DESC",cid,kind)
        return await c.fetch("SELECT r.id,r.course_id,r.title,r.telegram_file_id,r.kind,r.professor_id,p.name AS professor_name FROM resources r JOIN professors p ON p.id=r.professor_id WHERE r.course_id=$1 AND r.kind=$2 AND r.professor_id=$3 AND r.is_active=TRUE AND p.is_active=TRUE ORDER BY r.created_at DESC",cid,kind,professor_id)
async def get_resource_details(pool,rid):
    async with pool.acquire() as c:
        return await c.fetchrow("SELECT id,course_id,professor_id FROM resources WHERE id=$1 AND is_active=TRUE",rid)
async def get_or_create_professor(pool,cid,name):
    async with pool.acquire() as c:
        return await c.fetchval("INSERT INTO professors(course_id,name) VALUES($1,$2) ON CONFLICT(course_id,name) DO UPDATE SET is_active=TRUE RETURNING id",cid,name)
async def add_resource(pool,cid,kind,title,fid,unique,uid,professor_id=None):
    async with pool.acquire() as c: await c.execute("INSERT INTO resources(course_id,kind,professor_id,title,telegram_file_id,telegram_file_unique_id,uploaded_by) VALUES($1,$2,$3,$4,$5,$6,$7)",cid,kind,professor_id,title,fid,unique,uid)
async def update_resource(pool,rid,title=None,fid=None,unique=None,professor_id=None,change_professor=False):
    async with pool.acquire() as c:
        if change_professor:
            await c.execute("UPDATE resources SET professor_id=$2,updated_at=NOW() WHERE id=$1",rid,professor_id)
        elif fid:
            await c.execute("UPDATE resources SET telegram_file_id=$2,telegram_file_unique_id=$3,updated_at=NOW() WHERE id=$1",rid,fid,unique)
        else:
            await c.execute("UPDATE resources SET title=$2,updated_at=NOW() WHERE id=$1",rid,title)
async def delete_resource(pool,rid):
    async with pool.acquire() as c: return await c.execute("UPDATE resources SET is_active=FALSE WHERE id=$1",rid)
async def get_media(pool,kind):
    async with pool.acquire() as c: return await c.fetch("SELECT id,title,kind FROM media WHERE kind=$1 AND is_active=TRUE ORDER BY title",kind)
async def get_media_item(pool,mid):
    async with pool.acquire() as c: return await c.fetchrow("SELECT id,kind,title,release_year,genre,description,poster_file_id FROM media WHERE id=$1 AND is_active=TRUE",mid)
async def add_media(pool,kind,title,year,genre,desc,poster_file_id=None):
    async with pool.acquire() as c: await c.execute("INSERT INTO media(kind,title,release_year,genre,description,poster_file_id) VALUES($1,$2,$3,$4,$5,$6)",kind,title,year,genre,desc,poster_file_id)
async def update_media(pool,mid,field,value):
    cols={'title':'title','year':'release_year','genre':'genre','description':'description','poster':'poster_file_id'}
    if field not in cols: raise ValueError('invalid field')
    async with pool.acquire() as c: await c.execute(f"UPDATE media SET {cols[field]}=$2,updated_at=NOW() WHERE id=$1",mid,value)
async def delete_media(pool,mid):
    async with pool.acquire() as c: return await c.execute("UPDATE media SET is_active=FALSE WHERE id=$1",mid)
