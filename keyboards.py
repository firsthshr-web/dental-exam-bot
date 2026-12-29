from telegram import InlineKeyboardButton, InlineKeyboardMarkup

def main_menu(is_admin=False):
    rows=[[InlineKeyboardButton('🗓 درباره امتحانات پایان ترم بگو',callback_data='exams')],[InlineKeyboardButton('🎬 چند فیلم معرفی کن تو فرجه ها ببینم',callback_data='movies')],[InlineKeyboardButton('📺 سریال معرفی کن',callback_data='series')]]
    if is_admin: rows.append([InlineKeyboardButton('⚙️ پنل مدیریت',callback_data='admin')])
    return InlineKeyboardMarkup(rows)
def courses_keyboard(courses):
    return InlineKeyboardMarkup([[InlineKeyboardButton(c['title'],callback_data=f"course:{c['id']}")] for c in courses]+[[InlineKeyboardButton('🏠 منوی اصلی',callback_data='home')]])
def course_content_keyboard(cid):
    return InlineKeyboardMarkup([[InlineKeyboardButton('📚 منبع اصلی',callback_data=f'resource:notes:{cid}')],[InlineKeyboardButton('خلاصه',callback_data=f'resource:summary:{cid}')],[InlineKeyboardButton('اطلاعات کامل امتحان',callback_data=f'exam:{cid}')],[InlineKeyboardButton('⬅️ بازگشت به دروس',callback_data='exams')]])
def back_keyboard(target='home'):
    return InlineKeyboardMarkup([[InlineKeyboardButton('⬅️ بازگشت',callback_data=target)],[InlineKeyboardButton('🏠 منوی اصلی',callback_data='home')]])
def admin_menu():
    rows=[[('➕ افزودن درس','admin:course'),('✏️ ویرایش درس','manage:courses')],[('🗑 حذف درس','delete:courses')],[('📅 ثبت / ویرایش امتحان','admin:exam'),('🗑 حذف اطلاعات امتحان','delete:exam_course')],[('📚 افزودن منبع اصلی','admin:notes'),('📝 افزودن خلاصه','admin:summary')],[('🛠 مدیریت فایل‌ها','manage:resources')],[('🎬 افزودن فیلم','admin:movie'),('📺 افزودن سریال','admin:series')],[('🛠 مدیریت فیلم و سریال','manage:media')],[('🏠 منوی اصلی','home')]]
    return InlineKeyboardMarkup([[InlineKeyboardButton(t,callback_data=d) for t,d in row] for row in rows])
def choose(items,prefix):
    return InlineKeyboardMarkup([[InlineKeyboardButton(f"{x['id']} — {x['title']}",callback_data=f'{prefix}:{x["id"]}')] for x in items]+[[InlineKeyboardButton('⬅️ پنل مدیریت',callback_data='admin')]])
def confirm(prefix,item_id):
    return InlineKeyboardMarkup([[InlineKeyboardButton('بله، حذف شود',callback_data=f'confirmdel:{prefix}:{item_id}'),InlineKeyboardButton('انصراف',callback_data='admin')]])
