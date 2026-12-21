import logging
from datetime import date, time
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters
from config import TOKEN, DATABASE_URL, ADMIN_IDS
from database import init_db, close_db
from keyboards import main_menu, courses_keyboard, course_content_keyboard, back_keyboard, admin_menu
from repository import (get_courses, get_schedule, add_course, get_exam_info, set_exam_info,
                        get_resources, add_resource, get_media, get_media_item, add_media)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)
STATE = "admin_state"
DATA = "admin_data"

def is_admin(user_id):
    return user_id in ADMIN_IDS

def fmt_date(value):
    return value.strftime("%Y-%m-%d") if value else "اعلام نشده"

def fmt_time(value):
    return value.strftime("%H:%M") if value else None

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop(STATE, None)
    context.user_data.pop(DATA, None)
    await update.effective_message.reply_text(
        "🦷 به ربات امتحانات پایان‌ترم دندانپزشکی خوش اومدی!\nاز منوی زیر انتخاب کن:",
        reply_markup=main_menu(is_admin(update.effective_user.id)))

async def show_courses(query, pool):
    courses = await get_courses(pool)
    if not courses:
        await query.edit_message_text("هنوز درسی ثبت نشده است.", reply_markup=back_keyboard())
    else:
        await query.edit_message_text("اول برنامه کلی امتحانات رو ببین؛ بعد درس موردنظرت رو انتخاب کن:", reply_markup=courses_keyboard(courses))

async def show_schedule(query, pool):
    rows = await get_schedule(pool)
    if not rows:
        await query.edit_message_text("هنوز برنامه امتحانات ثبت نشده است.", reply_markup=back_keyboard())
        return
    lines = ["🗓 برنامه کلی امتحانات پایان‌ترم", ""]
    for row in rows:
        when = fmt_date(row["exam_date"])
        if row["exam_time"]:
            when += "، ساعت " + fmt_time(row["exam_time"])
        lines.append(f"• {row['title']}: {when}")
    courses = await get_courses(pool)
    await query.edit_message_text("\n".join(lines) + "\n\nحالا درس موردنظرت رو انتخاب کن:", reply_markup=courses_keyboard(courses))

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data or ""
    pool = context.application.bot_data["pool"]
    uid = update.effective_user.id
    try:
        if data == "home":
            context.user_data.pop(STATE, None); context.user_data.pop(DATA, None)
            await q.edit_message_text("منوی اصلی:", reply_markup=main_menu(is_admin(uid)))
        elif data == "exams":
            await show_schedule(q, pool)
        elif data.startswith("course:"):
            cid = int(data.split(":", 1)[1])
            await q.edit_message_text("برای این درس کدوم بخش رو می‌خوای؟", reply_markup=course_content_keyboard(cid))
        elif data.startswith("resource:"):
            _, kind, cid_s = data.split(":")
            cid = int(cid_s)
            items = await get_resources(pool, cid, kind)
            if not items:
                await q.edit_message_text("فعلاً فایلی برای این بخش ثبت نشده.", reply_markup=back_keyboard(f"course:{cid}"))
                return
            await q.edit_message_text("فایل‌های این بخش در پیام‌های بعدی ارسال می‌شن.", reply_markup=back_keyboard(f"course:{cid}"))
            for item in items:
                await context.bot.send_document(q.message.chat_id, document=item["telegram_file_id"], caption=item["title"])
        elif data.startswith("exam:"):
            cid = int(data.split(":", 1)[1])
            item = await get_exam_info(pool, cid)
            if not item:
                text = "اطلاعات این درس پیدا نشد."
            else:
                text = f"📚 {item['title']}\n📅 تاریخ: {fmt_date(item['exam_date'])}"
                if item["exam_time"]: text += f"\n🕒 ساعت: {fmt_time(item['exam_time'])}"
                if item["location"]: text += f"\n📍 محل: {item['location']}"
                if item["details"]: text += f"\n\nℹ️ توضیحات: {item['details']}"
            await q.edit_message_text(text, reply_markup=back_keyboard(f"course:{cid}"))
        elif data in ("movies", "series"):
            kind = "movie" if data == "movies" else "series"
            items = await get_media(pool, kind)
            label = "فیلم‌ها" if kind == "movie" else "سریال‌ها"
            if not items:
                await q.edit_message_text(f"هنوز {label}ی معرفی نشده.", reply_markup=back_keyboard())
            else:
                rows = [[InlineKeyboardButton(x["title"], callback_data=f"media:{x['id']}")] for x in items]
                rows.append([InlineKeyboardButton("🏠 منوی اصلی", callback_data="home")])
                await q.edit_message_text(f"{label}؛ یکی رو انتخاب کن:", reply_markup=InlineKeyboardMarkup(rows))
        elif data.startswith("media:"):
            item = await get_media_item(pool, int(data.split(":", 1)[1]))
            if not item:
                await q.edit_message_text("این مورد در دسترس نیست.", reply_markup=back_keyboard())
                return
            label = "فیلم" if item["kind"] == "movie" else "سریال"
            text = f"🎞 {item['title']}\nنوع: {label}"
            if item["release_year"]: text += f"\nسال: {item['release_year']}"
            if item["genre"]: text += f"\nژانر: {item['genre']}"
            text += f"\n\n{item['description']}"
            await q.edit_message_text(text, reply_markup=back_keyboard("movies" if item["kind"] == "movie" else "series"))
        elif data == "admin":
            if not is_admin(uid):
                await q.edit_message_text("⛔️ دسترسی مجاز نیست."); return
            await q.edit_message_text("⚙️ پنل مدیریت", reply_markup=admin_menu())
        elif data.startswith("admin:"):
            if not is_admin(uid):
                await q.edit_message_text("⛔️ دسترسی مجاز نیست."); return
            action = data.split(":", 1)[1]
            prompts = {
                "course": ("course_title", "نام درس جدید رو بفرست."),
                "exam": ("exam_course", "شناسه درس رو بفرست. برای دیدن شناسه‌ها دستور /courses رو بزن."),
                "notes": ("resource_course", "شناسه درس رو برای افزودن جزوه بفرست."),
                "summary": ("resource_course", "شناسه درس رو برای افزودن خلاصه بفرست."),
                "movie": ("media_title", "عنوان فیلم رو بفرست."),
                "series": ("media_title", "عنوان سریال رو بفرست."),
            }
            if action not in prompts: return
            context.user_data[DATA] = {"action": action}
            context.user_data[STATE] = prompts[action][0]
            await q.edit_message_text(prompts[action][1], reply_markup=back_keyboard("admin"))
    except (ValueError, TypeError):
        await q.edit_message_text("درخواست نامعتبر بود. دوباره از منو انتخاب کن.", reply_markup=back_keyboard())

async def courses_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    courses = await get_courses(context.application.bot_data["pool"])
    if not courses:
        await update.effective_message.reply_text("هنوز درسی ثبت نشده."); return
    await update.effective_message.reply_text("فهرست درس‌ها:\n" + "\n".join(f"{c['id']} — {c['title']}" for c in courses))

async def admin_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    state = context.user_data.get(STATE)
    if not state: return
    pool = context.application.bot_data["pool"]
    data = context.user_data.setdefault(DATA, {})
    msg = update.effective_message
    text = (msg.text or "").strip()

    if state == "course_title":
        if not text: await msg.reply_text("نام درس خالیه؛ دوباره بفرست."); return
        await add_course(pool, text)
        context.user_data.pop(STATE, None); context.user_data.pop(DATA, None)
        await msg.reply_text("✅ درس ثبت شد.", reply_markup=admin_menu())
    elif state in ("exam_course", "resource_course"):
        try: cid = int(text)
        except ValueError: await msg.reply_text("لطفاً شناسه عددی درس رو بفرست."); return
        courses = await get_courses(pool)
        if not any(c["id"] == cid for c in courses): await msg.reply_text("این شناسه درس وجود نداره؛ دوباره بررسی کن."); return
        data["course_id"] = cid
        if state == "exam_course":
            context.user_data[STATE] = "exam_date"
            await msg.reply_text("تاریخ امتحان رو به شکل میلادی YYYY-MM-DD بفرست؛ اگر هنوز مشخص نیست، - بفرست.")
        else:
            data["kind"] = "notes" if data["action"] == "notes" else "summary"
            context.user_data[STATE] = "resource_title"
            await msg.reply_text("عنوان فایل رو بفرست.")
    elif state == "exam_date":
        if text == "-": data["exam_date"] = None
        else:
            try: data["exam_date"] = date.fromisoformat(text)
            except ValueError: await msg.reply_text("تاریخ معتبر نیست. نمونه: 2027-01-20 یا -"); return
        context.user_data[STATE] = "exam_time"
        await msg.reply_text("ساعت امتحان رو به شکل HH:MM بفرست؛ اگر مشخص نیست - بفرست.")
    elif state == "exam_time":
        if text == "-": data["exam_time"] = None
        else:
            try: data["exam_time"] = time.fromisoformat(text)
            except ValueError: await msg.reply_text("ساعت معتبر نیست. نمونه: 09:30 یا -"); return
        if data.get("exam_date") is None and data["exam_time"] is not None:
            await msg.reply_text("وقتی تاریخ مشخص نیست، ساعت هم باید - باشد."); return
        context.user_data[STATE] = "exam_location"
        await msg.reply_text("محل برگزاری رو بفرست؛ اگر مشخص نیست - بفرست.")
    elif state == "exam_location":
        data["location"] = None if text == "-" else text
        context.user_data[STATE] = "exam_details"
        await msg.reply_text("توضیحات تکمیلی رو بفرست؛ اگر نداری - بفرست.")
    elif state == "exam_details":
        data["details"] = None if text == "-" else text
        await set_exam_info(pool, data["course_id"], data["exam_date"], data["exam_time"], data["location"], data["details"])
        context.user_data.pop(STATE, None); context.user_data.pop(DATA, None)
        await msg.reply_text("✅ اطلاعات امتحان ثبت / به‌روزرسانی شد.", reply_markup=admin_menu())
    elif state == "resource_title":
        if not text: await msg.reply_text("عنوان فایل خالیه؛ دوباره بفرست."); return
        data["title"] = text; context.user_data[STATE] = "resource_file"
        await msg.reply_text("حالا فایل PDF رو به‌صورت Document بفرست.")
    elif state == "resource_file":
        if not msg.document: await msg.reply_text("لطفاً فایل رو به‌صورت Document بفرست."); return
        doc = msg.document
        await add_resource(pool, data["course_id"], data["kind"], data["title"], doc.file_id, doc.file_unique_id, update.effective_user.id)
        context.user_data.pop(STATE, None); context.user_data.pop(DATA, None)
        await msg.reply_text("✅ فایل ثبت شد.", reply_markup=admin_menu())
    elif state == "media_title":
        if not text: await msg.reply_text("عنوان خالیه؛ دوباره بفرست."); return
        data["title"] = text; data["kind"] = "movie" if data["action"] == "movie" else "series"
        context.user_data[STATE] = "media_year"
        await msg.reply_text("سال انتشار رو بفرست (یا -).")
    elif state == "media_year":
        if text == "-": data["year"] = None
        else:
            try: data["year"] = int(text)
            except ValueError: await msg.reply_text("سال باید عدد باشه یا -."); return
        context.user_data[STATE] = "media_genre"; await msg.reply_text("ژانر رو بفرست (یا -).")
    elif state == "media_genre":
        data["genre"] = None if text == "-" else text
        context.user_data[STATE] = "media_description"; await msg.reply_text("یک توضیح کوتاه درباره اثر بفرست.")
    elif state == "media_description":
        if not text: await msg.reply_text("توضیح خالیه؛ دوباره بفرست."); return
        await add_media(pool, data["kind"], data["title"], data["year"], data["genre"], text)
        context.user_data.pop(STATE, None); context.user_data.pop(DATA, None)
        await msg.reply_text("✅ معرفی ثبت شد.", reply_markup=admin_menu())

async def post_init(app: Application):
    app.bot_data["pool"] = await init_db(DATABASE_URL)
    log.info("Database initialized; bot is starting.")

async def post_shutdown(app: Application):
    await close_db(app.bot_data.get("pool"))

def main():
    if not TOKEN: raise RuntimeError("متغیر TOKEN تنظیم نشده است.")
    if not DATABASE_URL: raise RuntimeError("متغیر DATABASE_URL تنظیم نشده است.")
    app = Application.builder().token(TOKEN).post_init(post_init).post_shutdown(post_shutdown).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("courses", courses_command))
    app.add_handler(CallbackQueryHandler(callback_handler))
    app.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND, admin_message_handler))
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
