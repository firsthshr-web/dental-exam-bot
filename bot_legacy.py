import logging
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

# --- تنظیمات اولیه ---
# توکن از تنظیمات سرور (Variables در Railway) خونده می‌شه
TOKEN = os.environ.get("TOKEN")

# فعال کردن لاگ‌ها برای دیباگ
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# --- تعریف منوها ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("📝 امتحانات", callback_data='exams_menu')],
        [InlineKeyboardButton("📚 جزوات و منابع", callback_data='resources_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("سلام! به ربات خدمات‌رسانی خوش آمدید. لطفاً یک گزینه را انتخاب کنید:", reply_markup=reply_markup)

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer() # به تلگرام خبر می‌دهیم که دکمه زده شد

    data = query.data

    if data == 'exams_menu':
        keyboard = [
            [InlineKeyboardButton("📅 آزمون پیش رو", callback_data='upcoming_exam')],
            [InlineKeyboardButton("⬅️ بازگشت به صفحه قبل", callback_data='main_menu')]
        ]
        await query.edit_message_text("بخش امتحانات. یک گزینه را انتخاب کنید:", reply_markup=InlineKeyboardMarkup(keyboard))

    elif data == 'upcoming_exam':
        keyboard = [
            [InlineKeyboardButton("ℹ️ اطلاعات کلی", callback_data='general_info')],
            [InlineKeyboardButton("📂 منابع", callback_data='send_files')],
            [InlineKeyboardButton("⬅️ بازگشت به صفحه قبل", callback_data='exams_menu')]
        ]
        await query.edit_message_text("بخش آزمون پیش رو. یک گزینه را انتخاب کنید:", reply_markup=InlineKeyboardMarkup(keyboard))

    elif data == 'general_info':
        keyboard = [
            [InlineKeyboardButton("⬅️ بازگشت به صفحه قبل", callback_data='upcoming_exam')]
        ]
        await query.edit_message_text("اطلاعات کلی آزمون: (اینجا می‌تونی تاریخ و ساعت رو بنویسی)", reply_markup=InlineKeyboardMarkup(keyboard))

    elif data == 'send_files':
        # اینجا فایل PDF ارسال می‌شود
        # نکته: نام فایل باید دقیقاً با نام فایلی که در سرور آپلود می‌کنی یکی باشد
        await query.edit_message_text("در حال ارسال فایل...")
        
        try:
            # باز کردن و ارسال فایل
            with open('lesson.pdf', 'rb') as f:
                await context.bot.send_document(chat_id=query.message.chat_id, document=f, filename="جزوه.pdf")
            
            keyboard = [
                [InlineKeyboardButton("⬅️ بازگشت به صفحه قبل", callback_data='upcoming_exam')]
            ]
            await context.bot.send_message(chat_id=query.message.chat_id, text="فایل ارسال شد. کاری دیگر لازم است؟", reply_markup=InlineKeyboardMarkup(keyboard))
        except FileNotFoundError:
            await context.bot.send_message(chat_id=query.message.chat_id, text="خطا: فایل پیدا نشد. لطفاً به مدیر اطلاع دهید.")

    elif data == 'resources_menu':
        keyboard = [
            [InlineKeyboardButton("⬅️ بازگشت به صفحه قبل", callback_data='main_menu')]
        ]
        await query.edit_message_text("بخش جزوات و منابع (به زودی تکمیل می‌شود...)", reply_markup=InlineKeyboardMarkup(keyboard))

    elif data == 'main_menu':
        # برگشت به منوی اصلی
        keyboard = [
            [InlineKeyboardButton("📝 امتحانات", callback_data='exams_menu')],
            [InlineKeyboardButton("📚 جزوات و منابع", callback_data='resources_menu')]
        ]
        await query.edit_message_text("منوی اصلی. یک گزینه را انتخاب کنید:", reply_markup=InlineKeyboardMarkup(keyboard))

def main():
    # بررسی اینکه توکن تنظیم شده باشد
    if not TOKEN:
        print("خطا: توکن تنظیم نشده است. لطفاً متغیر TOKEN را در تنظیمات سرور تنظیم کنید.")
        return

    # توکن رو توی این تابع استفاده می‌کنیم
    application = Application.builder().token(TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(button_handler))

    print("ربات روشن شد...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()