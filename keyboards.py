from telegram import InlineKeyboardButton, InlineKeyboardMarkup

def main_menu(is_admin=False):
    rows = [
        [InlineKeyboardButton("🗓 درباره امتحانات پایان ترم بگو", callback_data="exams")],
        [InlineKeyboardButton("🎬 چند فیلم معرفی کن تو فرجه ها ببینم", callback_data="movies")],
        [InlineKeyboardButton("📺 سریال معرفی کن", callback_data="series")],
    ]
    if is_admin:
        rows.append([InlineKeyboardButton("⚙️ پنل مدیریت", callback_data="admin")])
    return InlineKeyboardMarkup(rows)

def courses_keyboard(courses):
    rows = [[InlineKeyboardButton(c["title"], callback_data=f"course:{c['id']}")] for c in courses]
    rows.append([InlineKeyboardButton("🏠 منوی اصلی", callback_data="home")])
    return InlineKeyboardMarkup(rows)

def course_content_keyboard(course_id):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("جزوه", callback_data=f"resource:notes:{course_id}")],
        [InlineKeyboardButton("خلاصه", callback_data=f"resource:summary:{course_id}")],
        [InlineKeyboardButton("اطلاعات کامل امتحان", callback_data=f"exam:{course_id}")],
        [InlineKeyboardButton("⬅️ بازگشت به دروس", callback_data="exams")],
    ])

def back_keyboard(target="home"):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("⬅️ بازگشت", callback_data=target)],
        [InlineKeyboardButton("🏠 منوی اصلی", callback_data="home")],
    ])

def admin_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ افزودن درس", callback_data="admin:course")],
        [InlineKeyboardButton("📅 ثبت / ویرایش امتحان", callback_data="admin:exam")],
        [InlineKeyboardButton("📄 افزودن جزوه", callback_data="admin:notes"), InlineKeyboardButton("📝 افزودن خلاصه", callback_data="admin:summary")],
        [InlineKeyboardButton("🎬 افزودن فیلم", callback_data="admin:movie"), InlineKeyboardButton("📺 افزودن سریال", callback_data="admin:series")],
        [InlineKeyboardButton("🏠 منوی اصلی", callback_data="home")],
    ])
