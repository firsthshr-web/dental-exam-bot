import asyncio
import logging
import re
from datetime import date, time
import jdatetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters
from config import TOKEN, DATABASE_URL, ADMIN_IDS
from database import init_db, close_db
from keyboards import main_menu,courses_keyboard,course_content_keyboard,back_keyboard,admin_menu,choose,confirm
import repository as repo
logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(name)s: %(message)s')
log=logging.getLogger(__name__); STATE='admin_state'; DATA='admin_data'
# Telegram delivers an album as several updates sharing one media_group_id.
_RESOURCE_ALBUMS = {}
_RESOURCE_ALBUM_TASKS = {}
def is_admin(uid): return uid in ADMIN_IDS
PERSIAN_MONTHS = {
    'فروردین': 1, 'اردیبهشت': 2, 'خرداد': 3, 'تیر': 4,
    'مرداد': 5, 'شهریور': 6, 'مهر': 7, 'آبان': 8,
    'آذر': 9, 'دی': 10, 'بهمن': 11, 'اسفند': 12,
}
PERSIAN_MONTH_NAMES = {v: k for k, v in PERSIAN_MONTHS.items()}

def normalize_digits(value):
    return value.translate(str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789'))

def parse_exam_date(value):
    """Accept Jalali dates such as ۲۸ دی ماه, ۲۸/۱۰, ۱۴۰۵/۱۰/۲۸."""
    value = normalize_digits(value.strip()).replace('ي', 'ی').replace('ك', 'ک')
    if value == '-':
        return None

    # Day + Persian month name; the cohort's exam year is 1405.
    named = re.fullmatch(r'(\d{1,2})\s+([آ-ی]+)(?:\s+ماه)?', value)
    if named:
        day = int(named.group(1))
        month_name = named.group(2)
        month = PERSIAN_MONTHS.get(month_name)
        if month is None:
            raise ValueError('نام ماه معتبر نیست')
        return jdatetime.date(1405, month, day).togregorian()

    # Numeric Jalali date: year/month/day or day/month (year defaults to 1405).
    parts = re.fullmatch(r'(\d{1,4})[/-](\d{1,2})(?:[/-](\d{1,2}))?', value)
    if parts:
        a, b, c = parts.groups()
        if c is None:
            return jdatetime.date(1405, int(b), int(a)).togregorian()
        return jdatetime.date(int(a), int(b), int(c)).togregorian()

    # Preserve compatibility with previously entered Gregorian ISO dates.
    return date.fromisoformat(value)

def fmt_date(value):
    if not value:
        return 'اعلام نشده'
    jalali = jdatetime.date.fromgregorian(date=value)
    return f'{jalali.day} {PERSIAN_MONTH_NAMES[jalali.month]} {jalali.year}' 
def fmt_time(v): return v.strftime('%H:%M') if v else None
def clear(ctx): ctx.user_data.pop(STATE,None); ctx.user_data.pop(DATA,None)
def setstate(ctx,state,**data): ctx.user_data[STATE]=state; ctx.user_data[DATA]=data
async def start(u,c):
    clear(c); await u.effective_message.reply_text('سلام، خوش اومدی! 👋\nچکار از دستم برمیاد برات انجام بدم؟ 😊',reply_markup=main_menu(is_admin(u.effective_user.id)))
async def show_schedule(q,pool):
    courses=await repo.get_courses(pool)
    if not courses: await q.edit_message_text('هنوز درسی ثبت نشده است.',reply_markup=back_keyboard()); return
    rows=await repo.get_schedule(pool); lines=['🗓 برنامه کلی امتحانات پایان‌ترم','']
    for r in rows:
        when=fmt_date(r['exam_date'])
        if r['exam_time']: when+='، ساعت '+fmt_time(r['exam_time'])
        lines.append(f"• {r['title']}: {when}")
    await q.edit_message_text('\n'.join(lines)+'\n\nحالا درس موردنظرت رو انتخاب کن:',reply_markup=courses_keyboard(courses))
async def callback_handler(u,c):
    q=u.callback_query; await q.answer(); d=q.data or ''; pool=c.application.bot_data['pool']; uid=u.effective_user.id
    try:
      if d=='home': clear(c); await q.edit_message_text('منوی اصلی:',reply_markup=main_menu(is_admin(uid)))
      elif d=='exams': await show_schedule(q,pool)
      elif d.startswith('course:'):
        cid=int(d.split(':')[1]); await q.edit_message_text('برای این درس کدوم بخش رو می‌خوای؟',reply_markup=course_content_keyboard(cid))
      elif d.startswith('resource:'):
        _,kind,cs=d.split(':'); cid=int(cs)
        professors=await repo.get_professors_for_resources(pool,cid,kind)
        has_general=await repo.has_general_resources(pool,cid,kind)
        if professors:
          rows=[[InlineKeyboardButton(p['name'],callback_data=f"resourceprof:{kind}:{cid}:{p['id']}")] for p in professors]
          if has_general: rows.append([InlineKeyboardButton('📁 منابع عمومی درس',callback_data=f'resourceprof:{kind}:{cid}:0')])
          rows.append([InlineKeyboardButton('⬅️ بازگشت',callback_data=f'course:{cid}')])
          await q.edit_message_text('منابع کدوم استاد رو می‌خوای؟ هر بار می‌تونی یکی رو انتخاب کنی و بعداً برای استادهای دیگه هم برگردی.',reply_markup=InlineKeyboardMarkup(rows)); return
        items=await repo.get_resources(pool,cid,kind,None)
        if not items:
            empty_text = '📦 هنوز منبع اصلی به دستمون نرسیده؛ به‌محض رسیدن اینجا می‌ذاریمش! 😄' if kind == 'notes' else '📝 هنوز خلاصه‌ای آماده نشده؛ به‌محض آماده‌شدن همین‌جا می‌بینیش! ✨'
            await q.edit_message_text(empty_text,reply_markup=back_keyboard(f'course:{cid}')); return
        await q.edit_message_text('فایل‌های این بخش در پیام‌های بعدی ارسال می‌شن.',reply_markup=back_keyboard(f'resource:{kind}:{cid}'))
        for x in items: await c.bot.send_document(q.message.chat_id,document=x['telegram_file_id'],caption=x['title'])
      elif d.startswith('resourceprof:'):
        _,kind,cs,ps=d.split(':'); cid=int(cs); professor_id=int(ps)
        items=await repo.get_resources(pool,cid,kind,None if professor_id==0 else professor_id)
        if not items:
          await q.edit_message_text('هنوز فایلی برای این استاد در این بخش ثبت نشده.',reply_markup=back_keyboard(f'resource:{kind}:{cid}')); return
        await q.edit_message_text('فایل‌های استاد انتخاب‌شده:',reply_markup=back_keyboard(f'resource:{kind}:{cid}'))
        for x in items: await c.bot.send_document(q.message.chat_id,document=x['telegram_file_id'],caption=x['title'])
      elif d.startswith('exam:'):
        cid=int(d.split(':')[1]); x=await repo.get_exam_info(pool,cid)
        if not x: t='اطلاعات این درس پیدا نشد.'
        else:
          t=f"📚 {x['title']}\n📅 تاریخ: {fmt_date(x['exam_date'])}"
          if x['exam_time']: t+=f"\n🕒 ساعت: {fmt_time(x['exam_time'])}"
          if x['location']: t+=f"\n📍 محل: {x['location']}"
          if x['details']: t+='\n\nℹ️ توضیحات: '+x['details']
        await q.edit_message_text(t,reply_markup=back_keyboard(f'course:{cid}'))
      elif d in ('movies','series'):
        kind='movie' if d=='movies' else 'series'; items=await repo.get_media(pool,kind); label='فیلم‌ها' if kind=='movie' else 'سریال‌ها'
        if not items: await q.edit_message_text(f'هنوز {label}ی معرفی نشده.',reply_markup=back_keyboard())
        else: await q.edit_message_text(f'{label}؛ یکی رو انتخاب کن:',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(x['title'],callback_data=f"media:{x['id']}")] for x in items]+[[InlineKeyboardButton('🏠 منوی اصلی',callback_data='home')]]))
      elif d.startswith('media:'):
        x=await repo.get_media_item(pool,int(d.split(':')[1]))
        if not x: await q.edit_message_text('این مورد در دسترس نیست.',reply_markup=back_keyboard()); return
        label='فیلم' if x['kind']=='movie' else 'سریال'; t=f"🎞 {x['title']}\nنوع: {label}"
        if x['release_year']: t+=f"\nسال: {x['release_year']}"
        if x['genre']: t+=f"\nژانر: {x['genre']}"
        t+='\n\n'+x['description']
        if x.get('poster_file_id'):
          await q.message.delete()
          await c.bot.send_photo(chat_id=q.message.chat_id,photo=x['poster_file_id'])
          await c.bot.send_message(chat_id=q.message.chat_id,text=t,reply_markup=back_keyboard('movies' if x['kind']=='movie' else 'series'))
        else:
          await q.edit_message_text(t,reply_markup=back_keyboard('movies' if x['kind']=='movie' else 'series'))
      elif d=='admin':
        if not is_admin(uid): await q.edit_message_text('⛔️ دسترسی مجاز نیست.'); return
        clear(c); await q.edit_message_text('⚙️ پنل مدیریت',reply_markup=admin_menu())
      elif d.startswith('admin:'):
        if not is_admin(uid): return
        action=d.split(':')[1]; prompts={'course':('course_title','نام درس جدید رو بفرست.'),'exam':('exam_course','شناسه درس رو بفرست. برای دیدن شناسه‌ها /courses رو بزن.'),'notes':('resource_course','شناسه درس رو برای افزودن منبع اصلی بفرست.'),'summary':('resource_course','شناسه درس رو برای افزودن خلاصه بفرست.'),'movie':('media_title','عنوان فیلم رو بفرست.'),'series':('media_title','عنوان سریال رو بفرست.')}
        if action in prompts: setstate(c,prompts[action][0],action=action); await q.edit_message_text(prompts[action][1],reply_markup=back_keyboard('admin'))
      elif d.startswith('manage:') or d.startswith('delete:'):
        if not is_admin(uid): return
        mode,kind=d.split(':'); items=await repo.get_courses(pool) if kind in ('courses','exam_course') else []
        if kind=='media':
          a=await repo.get_media(pool,'movie'); b=await repo.get_media(pool,'series'); items=[dict(x, title=('🎬 ' if await_kind(x)=='movie' else '📺 ')+x['title']) for x in a+b]
        if kind=='resources':
          courses=await repo.get_courses(pool)
          await q.edit_message_text('برای مدیریت فایل‌ها ابتدا شناسه درس را انتخاب کن:',reply_markup=choose(courses,'resourcecourse')); return
        if kind=='exam_course':
          if not items: await q.edit_message_text('درسی ثبت نشده.',reply_markup=back_keyboard('admin')); return
          await q.edit_message_text('درس موردنظر برای حذف اطلاعات امتحان را انتخاب کن:',reply_markup=choose(items,'deleteexam')); return
        if not items: await q.edit_message_text('موردی برای مدیریت وجود ندارد.',reply_markup=back_keyboard('admin')); return
        await q.edit_message_text('مورد موردنظر را انتخاب کن:',reply_markup=choose(items,('editcourse' if mode=='manage' else 'deletecourse') if kind=='courses' else 'editmedia'))
      elif d.startswith('resourcecourse:'):
        if not is_admin(uid): return
        cid=int(d.split(':')[1]); c.user_data['manage_cid']=cid
        items=await repo.get_resources(pool,cid,'notes')+await repo.get_resources(pool,cid,'summary')
        if not items: await q.edit_message_text('برای این درس فایلی ثبت نشده.',reply_markup=back_keyboard('admin')); return
        await q.edit_message_text('فایل را انتخاب کن:',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(f"{x['id']} — {'منبع اصلی' if x['kind']=='notes' else 'خلاصه'} ({x.get('professor_name') or 'عمومی'}): {x['title']}",callback_data=f"editresource:{x['id']}")] for x in items]+[[InlineKeyboardButton('⬅️ پنل مدیریت',callback_data='admin')]]))
      elif d.startswith('editcourse:'):
        cid=int(d.split(':')[1]); setstate(c,'rename_course',course_id=cid); await q.edit_message_text('نام جدید درس را بفرست:',reply_markup=back_keyboard('admin'))
      elif d.startswith('deletecourse:'):
        cid=int(d.split(':')[1]); await q.edit_message_text('حذف این درس باعث حذف اطلاعات امتحان و غیرفعال شدن فایل‌های وابسته هم می‌شود. مطمئنی؟',reply_markup=confirm('course',cid))
      elif d.startswith('deleteexam:'):
        cid=int(d.split(':')[1]); await q.edit_message_text('اطلاعات امتحان این درس حذف شود؟',reply_markup=confirm('exam',cid))
      elif d.startswith('editresource:'):
        if not is_admin(uid): return
        rid=int(d.split(':')[1]); resource=await repo.get_resource_details(pool,rid); setstate(c,'resource_edit_choice',resource_id=rid,course_id=resource['course_id'] if resource else None); await q.edit_message_text('چه تغییری می‌خواهی؟',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('ویرایش عنوان',callback_data='resourceedit:title')],[InlineKeyboardButton('تغییر استاد / عمومی',callback_data='resourceedit:professor')],[InlineKeyboardButton('جایگزینی فایل',callback_data='resourceedit:file')],[InlineKeyboardButton('حذف فایل',callback_data=f'confirmdel:resource:{rid}')],[InlineKeyboardButton('⬅️ پنل مدیریت',callback_data='admin')]]))
      elif d.startswith('resourceedit:'):
        if not is_admin(uid): return
        action=d.split(':')[1]; rid=c.user_data.get(DATA,{}).get('resource_id')
        if not rid: await q.edit_message_text('درخواست منقضی شده؛ دوباره وارد مدیریت فایل‌ها شو.',reply_markup=back_keyboard('admin')); return
        setstate(c,{'title':'resource_new_title','file':'resource_new_file','professor':'resource_new_professor'}[action],resource_id=rid); await q.edit_message_text('عنوان جدید را بفرست.' if action=='title' else ('نام استاد جدید را بفرست؛ برای عمومی‌کردن فایل - بفرست.' if action=='professor' else 'فایل PDF جایگزین را بفرست.'),reply_markup=back_keyboard('admin'))
      elif d.startswith('editmedia:'):
        mid=int(d.split(':')[1]); setstate(c,'media_edit_choice',media_id=mid); await q.edit_message_text('کدام بخش ویرایش شود؟',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('عنوان',callback_data='mediafield:title')],[InlineKeyboardButton('سال',callback_data='mediafield:year')],[InlineKeyboardButton('ژانر',callback_data='mediafield:genre')],[InlineKeyboardButton('توضیحات',callback_data='mediafield:description')],[InlineKeyboardButton('تغییر پوستر',callback_data='mediafield:poster')],[InlineKeyboardButton('حذف پوستر',callback_data='mediafield:poster_remove')],[InlineKeyboardButton('حذف این مورد',callback_data=f'confirmdel:media:{mid}')],[InlineKeyboardButton('⬅️ پنل مدیریت',callback_data='admin')]]))
      elif d.startswith('mediafield:'):
        field=d.split(':')[1]; mid=c.user_data.get(DATA,{}).get('media_id')
        if field=='poster_remove':
          await repo.update_media(pool,mid,'poster',None); clear(c); await q.edit_message_text('✅ پوستر حذف شد.',reply_markup=admin_menu())
        elif field=='poster':
          setstate(c,'media_edit_poster',media_id=mid); await q.edit_message_text('عکس پوستر جدید را بفرست؛ برای حذف پوستر - بفرست.',reply_markup=back_keyboard('admin'))
        else:
          setstate(c,'media_edit_value',media_id=mid,field=field); await q.edit_message_text('مقدار جدید را بفرست (برای خالی‌کردن مقدار اختیاری، - بفرست):',reply_markup=back_keyboard('admin'))
      elif d.startswith('confirmdel:'):
        if not is_admin(uid): return
        _,kind,sid=d.split(':'); ident=int(sid)
        if kind=='course': await repo.delete_course(pool,ident)
        elif kind=='exam': await repo.delete_exam(pool,ident)
        elif kind=='resource': await repo.delete_resource(pool,ident)
        elif kind=='media': await repo.delete_media(pool,ident)
        clear(c); await q.edit_message_text('✅ مورد انتخاب‌شده حذف/غیرفعال شد.',reply_markup=admin_menu())
    except Exception as e:
      log.exception('Callback failed'); await q.edit_message_text('خطایی رخ داد. دوباره تلاش کن یا گزارش خطا را بررسی کنیم.',reply_markup=back_keyboard('admin' if is_admin(uid) else 'home'))
def await_kind(x): return x.get('kind','movie')
async def courses_command(u,c):
    if not is_admin(u.effective_user.id): return
    xs=await repo.get_courses(c.application.bot_data['pool']); await u.effective_message.reply_text('فهرست درس‌ها:\n'+('\n'.join(f"{x['id']} — {x['title']}" for x in xs) if xs else 'هنوز درسی ثبت نشده.'))
async def admin_message_handler(u,c):
    if not is_admin(u.effective_user.id): return
    state=c.user_data.get(STATE)
    if not state: return
    pool=c.application.bot_data['pool']; data=c.user_data.setdefault(DATA,{}); m=u.effective_message; txt=(m.text or '').strip()
    async def done(message): clear(c); await m.reply_text(message,reply_markup=admin_menu())
    if state=='course_title':
      if not txt: await m.reply_text('نام درس خالیه؛ دوباره بفرست.'); return
      cid=await repo.add_course(pool,txt); await done(f'✅ درس ثبت شد. شناسه درس: {cid}')
    elif state=='rename_course':
      if not txt: await m.reply_text('نام خالیه.'); return
      await repo.rename_course(pool,data['course_id'],txt); await done('✅ نام درس ویرایش شد.')
    elif state in ('exam_course','resource_course'):
      try: cid=int(txt)
      except: await m.reply_text('لطفاً شناسه عددی درس رو بفرست.'); return
      if not any(x['id']==cid for x in await repo.get_courses(pool)): await m.reply_text('این شناسه درس وجود نداره.'); return
      data['course_id']=cid
      if state=='exam_course': c.user_data[STATE]='exam_date'; await m.reply_text('تاریخ امتحان را فارسی بفرست؛ مثلاً ۲۸ دی ماه یا ۲۸/۱۰ (سال به‌صورت خودکار ۱۴۰۵ در نظر گرفته می‌شود). اگر نامشخص است - بفرست.')
      else: data['kind']='notes' if data['action']=='notes' else 'summary'; c.user_data[STATE]='resource_professor'; await m.reply_text('نام استاد مربوط به این فایل را بفرست. اگر فایل عمومی و مشترک بین استادهاست، - بفرست.')
    elif state=='exam_date':
      try: data['exam_date']=parse_exam_date(txt)
      except (ValueError, TypeError): await m.reply_text('تاریخ معتبر نیست؛ نمونه: ۲۸ دی ماه، ۲۸/۱۰ یا ۱۴۰۵/۱۰/۲۸.'); return
      c.user_data[STATE]='exam_time'; await m.reply_text('ساعت HH:MM یا - را بفرست.')
    elif state=='exam_time':
      try: data['exam_time']=None if txt=='-' else time.fromisoformat(txt)
      except: await m.reply_text('ساعت معتبر نیست؛ نمونه 09:30 یا -.'); return
      if data.get('exam_date') is None and data['exam_time'] is not None: await m.reply_text('بدون تاریخ، ساعت هم باید - باشد.'); return
      c.user_data[STATE]='exam_location'; await m.reply_text('محل برگزاری یا - را بفرست.')
    elif state=='exam_location': data['location']=None if txt=='-' else txt; c.user_data[STATE]='exam_details'; await m.reply_text('توضیحات تکمیلی یا - را بفرست.')
    elif state=='exam_details': await repo.set_exam_info(pool,data['course_id'],data['exam_date'],data['exam_time'],data['location'],None if txt=='-' else txt); await done('✅ اطلاعات امتحان ثبت/به‌روزرسانی شد.')
    elif state=='resource_professor':
      if txt=='-': data['professor_id']=None
      elif not txt: await m.reply_text('نام استاد خالیه؛ نام استاد یا - رو بفرست.'); return
      else: data['professor_id']=await repo.get_or_create_professor(pool,data['course_id'],txt)
      c.user_data[STATE]='resource_title'; await m.reply_text('عنوان فایل را بفرست.')
    elif state=='resource_title':
      if not txt: await m.reply_text('عنوان خالیه.'); return
      data['title']=txt; c.user_data[STATE]='resource_file'; await m.reply_text('حالا فایل PDF را به‌صورت Document بفرست.')
    elif state=='resource_file':
      if not m.document: await m.reply_text('لطفاً فایل را به‌صورت Document بفرست.'); return
      if m.media_group_id:
        # Keep the upload state active until all messages in the album arrive.
        key=(m.chat_id,u.effective_user.id,str(m.media_group_id))
        _RESOURCE_ALBUMS.setdefault(key,[]).append((m.document.file_id,m.document.file_unique_id))
        previous=_RESOURCE_ALBUM_TASKS.get(key)
        if previous and not previous.done(): previous.cancel()
        async def save_album(album_key, saved_data, admin_id, chat_id, message):
          try:
            # Debounce incoming album updates; Telegram sends each item separately.
            await asyncio.sleep(1.8)
            files=_RESOURCE_ALBUMS.pop(album_key,[])
            _RESOURCE_ALBUM_TASKS.pop(album_key,None)
            if not files: return
            for file_id, unique_id in files:
              await repo.add_resource(pool,saved_data['course_id'],saved_data['kind'],saved_data['title'],file_id,unique_id,admin_id,saved_data.get('professor_id'))
            # Clear only if the admin is still in the same upload step.
            if c.user_data.get(STATE)=='resource_file':
              clear(c)
            await c.bot.send_message(chat_id=chat_id,text=f'✅ {len(files)} فایل با عنوان «{saved_data["title"]}» ثبت شد.',reply_markup=admin_menu())
          except asyncio.CancelledError:
            raise
          except Exception:
            log.exception('Failed to save resource album')
            await c.bot.send_message(chat_id=chat_id,text='ثبت گروهی فایل‌ها با خطا روبه‌رو شد. لطفاً گزارش خطا را بررسی کنیم.')
        _RESOURCE_ALBUM_TASKS[key]=asyncio.create_task(save_album(key,dict(data),u.effective_user.id,m.chat_id,m))
        return
      x=m.document; await repo.add_resource(pool,data['course_id'],data['kind'],data['title'],x.file_id,x.file_unique_id,u.effective_user.id,data.get('professor_id')); await done('✅ فایل ثبت شد.')
    elif state=='resource_new_title':
      if not txt: await m.reply_text('عنوان خالیه.'); return
      await repo.update_resource(pool,data['resource_id'],title=txt); await done('✅ عنوان فایل ویرایش شد.')
    elif state=='resource_new_file':
      if not m.document: await m.reply_text('فایل را به‌صورت Document بفرست.'); return
      x=m.document; await repo.update_resource(pool,data['resource_id'],fid=x.file_id,unique=x.file_unique_id); await done('✅ فایل جایگزین شد.')
    elif state=='resource_new_professor':
      if not txt: await m.reply_text('نام استاد خالیه؛ نام استاد یا - رو بفرست.'); return
      professor_id=None if txt=='-' else await repo.get_or_create_professor(pool,data['course_id'],txt)
      await repo.update_resource(pool,data['resource_id'],professor_id=professor_id,change_professor=True); await done('✅ استاد فایل به‌روزرسانی شد.')
    elif state=='media_title':
      if not txt: await m.reply_text('عنوان خالیه.'); return
      data['title']=txt; data['kind']='movie' if data['action']=='movie' else 'series'; c.user_data[STATE]='media_year'; await m.reply_text('سال انتشار یا - را بفرست.')
    elif state=='media_year':
      try: data['year']=None if txt=='-' else int(txt)
      except: await m.reply_text('سال باید عدد یا - باشد.'); return
      c.user_data[STATE]='media_genre'; await m.reply_text('ژانر یا - را بفرست.')
    elif state=='media_genre': data['genre']=None if txt=='-' else txt; c.user_data[STATE]='media_description'; await m.reply_text('یک توضیح کوتاه بفرست.')
    elif state=='media_description':
      if not txt: await m.reply_text('توضیح خالیه.'); return
      data['description']=txt; c.user_data[STATE]='media_poster'; await m.reply_text('حالا پوستر را به‌صورت عکس بفرست. اگر پوستر نداری، - بفرست.')
    elif state=='media_poster':
      if m.photo: poster=m.photo[-1].file_id
      elif txt=='-': poster=None
      else: await m.reply_text('لطفاً پوستر را به‌صورت عکس بفرست یا برای رد کردن - بفرست.'); return
      await repo.add_media(pool,data['kind'],data['title'],data['year'],data['genre'],data['description'],poster); await done('✅ معرفی همراه با پوستر ثبت شد.' if poster else '✅ معرفی بدون پوستر ثبت شد.')
    elif state=='media_edit_poster':
      if m.photo: poster=m.photo[-1].file_id
      elif txt=='-': poster=None
      else: await m.reply_text('لطفاً عکس پوستر را بفرست یا برای حذف - بفرست.'); return
      await repo.update_media(pool,data['media_id'],'poster',poster); await done('✅ پوستر به‌روزرسانی شد.' if poster else '✅ پوستر حذف شد.')
    elif state=='media_edit_value':
      field=data['field']; value=None if txt=='-' else txt
      if field=='year' and value is not None:
        try: value=int(value)
        except: await m.reply_text('سال باید عدد یا - باشد.'); return
      await repo.update_media(pool,data['media_id'],field,value); await done('✅ اطلاعات فیلم/سریال ویرایش شد.')
async def post_init(app): app.bot_data['pool']=await init_db(DATABASE_URL); log.info('Database initialized; bot is starting.')
async def post_shutdown(app): await close_db(app.bot_data.get('pool'))
def main():
    if not TOKEN: raise RuntimeError('متغیر TOKEN تنظیم نشده است.')
    if not DATABASE_URL: raise RuntimeError('متغیر DATABASE_URL تنظیم نشده است.')
    app=Application.builder().token(TOKEN).post_init(post_init).post_shutdown(post_shutdown).build()
    app.add_handler(CommandHandler('start',start)); app.add_handler(CommandHandler('courses',courses_command)); app.add_handler(CallbackQueryHandler(callback_handler)); app.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND,admin_message_handler)); app.run_polling(allowed_updates=Update.ALL_TYPES)
if __name__=='__main__': main()
