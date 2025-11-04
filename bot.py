# -*- coding: utf-8 -*-
import json
import logging
import random
import time
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters
import asyncio
import os

# --------------------------
# 1. إعدادات البوت والمسؤول
# --------------------------

# يجب استبدال هذه القيم بقيمك الفعلية
BOT_TOKEN = "8576866202:AAGvrmKksKj3w5zyGPyXvlFFkJoM-GbVOY0"
# المعرف الرقمي لحساب المشرف - يجب أن يكون رقمًا في علامات اقتباس، مثال: "123456789"
ADMIN_USER_ID = "1512616750"
# اسم مستخدم المشرف للدعم الفني
ADMIN_USERNAME = "omarahmed17"

# إعدادات النقاط والمبالغ
POINTS_PER_AD = 10
POINTS_PER_REFERRAL = 10
WITHDRAWAL_RATES = {
    50: 2500,
    100: 5000,
    150: 7500,
    200: 10000
}

# الثواني في 24 ساعة
COOLDOWN_SECONDS = 24 * 60 * 60

# إعداد التسجيل
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO
)
logger = logging.getLogger(__name__)

# --------------------------
# 2. وظائف حفظ وتحميل البيانات
# --------------------------

USER_DATA_FILE = 'user_data.json'
AD_LINKS_FILE = 'ad_links.json'
BANNED_USERS_FILE = 'banned_users.json' # ملف جديد لتخزين المستخدمين المحظورين

def load_data(file_name):
    """تحميل البيانات من ملف JSON."""
    if os.path.exists(file_name):
        with open(file_name, 'r', encoding='utf-8') as f:
            try:
                # إذا كان الملف فارغاً أو خطأ في التنسيق، يتم إرجاع قيمة افتراضية
                return json.load(f)
            except json.JSONDecodeError:
                return {} if file_name == USER_DATA_FILE else []
    return {} if file_name == USER_DATA_FILE else []

def save_data(data, file_name):
    """حفظ البيانات إلى ملف JSON."""
    with open(file_name, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

user_data = load_data(USER_DATA_FILE)
ad_links = load_data(AD_LINKS_FILE)
banned_users = load_data(BANNED_USERS_FILE) # تحميل قائمة المحظورين

def get_user(user_id):
    """الحصول على بيانات المستخدم، أو إنشاء إدخال جديد إذا لم يكن موجوداً."""
    user_id = str(user_id)
    if user_id not in user_data:
        # 'ads_viewed' الآن قاموس: {'link_url': timestamp_float}
        user_data[user_id] = {'points': 0, 'referred_by': None, 'ads_viewed': {}, 'referrals': 0}
        save_data(user_data, USER_DATA_FILE)
    # التأكد من أن ads_viewed هو قاموس في حال كان الهيكل القديم لا يزال موجوداً
    if not isinstance(user_data[user_id].get('ads_viewed'), dict):
        user_data[user_id]['ads_viewed'] = {}
        save_data(user_data, USER_DATA_FILE)
        
    return user_data[user_id]

def update_user(user_id, key, value):
    """تحديث حقل معين لبيانات المستخدم وحفظها."""
    user_id = str(user_id)
    user_data[user_id][key] = value
    save_data(user_data, USER_DATA_FILE)

# --------------------------
# 3. وظائف الحظر (Ban Logic)
# --------------------------

def ban_user_id(user_id_str):
    """حظر المستخدم وإضافته إلى القائمة."""
    if user_id_str not in banned_users:
        banned_users.append(user_id_str)
        save_data(banned_users, BANNED_USERS_FILE)
        return True
    return False

def unban_user_id(user_id_str):
    """إزالة حظر المستخدم من القائمة."""
    if user_id_str in banned_users:
        banned_users.remove(user_id_str)
        save_data(banned_users, BANNED_USERS_FILE)
        return True
    return False

def is_user_banned(user_id):
    """التحقق مما إذا كان المستخدم محظوراً."""
    return str(user_id) in banned_users

# --------------------------
# 4. لوحات المفاتيح (Keyboards)
# --------------------------

def get_reply_keyboard():
    """إنشاء لوحة المفاتيح الدائمة التي تظهر أسفل الشاشة (بجانب حقل النص)."""
    keyboard = [
        [KeyboardButton("🔗 مشاهدة إعلان ⭐"), KeyboardButton("💰 سحب الأرباح")],
        [KeyboardButton("💌 رابط الدعوة"), KeyboardButton("🧑‍💻 الدعم الفني")],
        [KeyboardButton("🏠 القائمة الرئيسية")], # زر القائمة الرئيسية الدائم
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)

def main_menu_inline_keyboard(user_id):
    """قائمة الأزرار الرئيسية المضمنة (تظهر في الرسالة)."""
    keyboard = [
        [InlineKeyboardButton("🔗 مشاهدة إعلان ⭐", callback_data='view_ads_inline'),
         InlineKeyboardButton("💰 سحب الأرباح", callback_data='withdraw_start_inline')],
        [InlineKeyboardButton("💌 رابط الدعوة", callback_data='referral_link_inline'),
         InlineKeyboardButton("🧑‍💻 الدعم الفني", callback_data='support_link_inline')],
        [InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data='main_menu')]
    ]
    return InlineKeyboardMarkup(keyboard)

def withdrawal_methods_keyboard():
    """إنشاء لوحة مفاتيح طرق السحب."""
    keyboard = [
        [InlineKeyboardButton("🍊 أورانج كاش", callback_data='method_Orange_Cash')],
        [InlineKeyboardButton("🔴 فودافون كاش", callback_data='method_Vodafone_Cash')],
        [InlineKeyboardButton("🟢 اتصالات كاش", callback_data='method_Etisalat_Cash')],
        [InlineKeyboardButton("🏦 إنستاباي", callback_data='method_InstaPay')],
        [InlineKeyboardButton("💳 تيلدا", callback_data='method_Telda')],
        [InlineKeyboardButton("🏠 الرجوع للقائمة الرئيسية", callback_data='main_menu')], # زر القائمة الرئيسية
    ]
    return InlineKeyboardMarkup(keyboard)

def withdrawal_amounts_keyboard(method):
    """إنشاء لوحة مفاتيح مبالغ السحب لطريقة معينة."""
    keyboard = []
    sorted_amounts = sorted(WITHDRAWAL_RATES.keys())
    
    for amount in sorted_amounts:
        points = WITHDRAWAL_RATES[amount]
        keyboard.append([InlineKeyboardButton(f"سحب {amount} جنيه مقابل {points} نقطة", callback_data=f'amount_{amount}_{points}')])
    
    keyboard.append([InlineKeyboardButton("🔙 العودة لاختيار الطريقة", callback_data='withdraw_start_inline')])
    keyboard.append([InlineKeyboardButton("🏠 الرجوع للقائمة الرئيسية", callback_data='main_menu')]) # زر القائمة الرئيسية
    return InlineKeyboardMarkup(keyboard)

def confirm_withdrawal_keyboard(amount, points):
    """إنشاء لوحة مفاتيح تأكيد السحب."""
    keyboard = [
        [InlineKeyboardButton("✅ تأكيد السحب", callback_data=f'confirm_{amount}_{points}')],
        [InlineKeyboardButton("❌ إلغاء", callback_data='withdraw_start_inline')],
        [InlineKeyboardButton("🏠 الرجوع للقائمة الرئيسية", callback_data='main_menu')] # زر القائمة الرئيسية
    ]
    return InlineKeyboardMarkup(keyboard)

def back_to_main_menu_keyboard():
    """زر الرجوع للقائمة الرئيسية (Inline)."""
    return InlineKeyboardMarkup([[InlineKeyboardButton("🏠 الرجوع للقائمة الرئيسية", callback_data='main_menu')]])


# --------------------------
# 5. وظائف الأوامر الرئيسية
# --------------------------

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """معالجة الأمر /start، وإدارة نظام الدعوات."""
    user_id = update.effective_user.id
    username = update.effective_user.username
    first_name = update.effective_user.first_name

    # 🚨 التحقق من الحظر قبل أي تفاعل
    if is_user_banned(user_id):
        await update.message.reply_text("🚫 لقد تم حظرك من استخدام هذا البوت.", reply_markup=ReplyKeyboardRemove())
        return
    
    # 🚨 إرسال إشعار للمشرف عند دخول مستخدم جديد
    if str(user_id) not in user_data:
        try:
            admin_id_to_send = context.bot_data['admin_id_int']
            await context.bot.send_message(
                chat_id=admin_id_to_send,
                text=f"🥳 مستخدم جديد انضم للبوت! 🔔\n👤 الاسم: {first_name}\n🆔 المعرف: {user_id}\n@{username if username else 'لا يوجد يوزر'}"
            )
        except Exception as e:
            logger.error(f"Failed to notify admin about new user: {e}")

    # معالجة رابط الدعوة (نفس منطق الكود السابق)
    referrer_id = None
    if context.args and context.args[0].isdigit():
        referrer_id = context.args[0]
        referrer_id_str = str(referrer_id)

        user = get_user(user_id)
        if referrer_id_str != str(user_id) and user['referred_by'] is None and referrer_id_str in user_data:
            update_user(user_id, 'referred_by', referrer_id_str)
            
            # منح نقاط للمدعو والداعي
            update_user(user_id, 'points', user['points'] + POINTS_PER_REFERRAL)
            referrer = get_user(referrer_id)
            update_user(referrer_id, 'points', referrer['points'] + POINTS_PER_REFERRAL)
            update_user(referrer_id, 'referrals', referrer['referrals'] + 1)
            
            try:
                await context.bot.send_message(
                    chat_id=referrer_id,
                    text=f"🎉 تهانينا! انضم شخص جديد ({first_name}) عبر رابط دعوتك وحصلت على {POINTS_PER_REFERRAL} نقاط! ⭐"
                )
            except Exception as e:
                logger.error(f"Failed to notify referrer: {e}")
            
    # 1. إرسال الرسالة الأولى لضمان ظهور الـ Reply Keyboard الدائم.
    await update.message.reply_text(
        "👋 أهلاً بك! يتم الآن إعداد قائمة الأوامر الدائمة في الأسفل.",
        reply_markup=get_reply_keyboard() # يتم إرسالها هنا لتكون دائمة
    )

    # 2. استدعاء main_menu لإرسال رسالة الترحيب الفعلية مع الـ Inline Keyboard
    await main_menu(update, context)

async def main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """إرسال رسالة القائمة الرئيسية وتحديثها (في حال كانت استجابة لـ CallbackQuery أو رسالة عادية)."""
    user_id = update.effective_user.id

    # 🚨 التحقق من الحظر
    if is_user_banned(user_id):
        await update.message.reply_text("🚫 لقد تم حظرك من استخدام هذا البوت.", reply_markup=ReplyKeyboardRemove())
        return

    user = get_user(user_id)
    first_name = update.effective_user.first_name
    
    text = (
        f"أهلاً بك يا {first_name} في القائمة الرئيسية! 🏠\n\n"
        f"رصيدك الحالي: {user['points']} نقطة. ⭐\n"
        f"كل 5000 نقطة تساوي 100 جنيه مصري.\n\n"
        f"اختر الإجراء الذي تريد القيام به من الأزرار في هذه الرسالة، أو من الأزرار الدائمة في الأسفل."
    )
    
    if update.callback_query:
        query = update.callback_query
        await query.answer()
        await query.edit_message_text(
            text=text,
            reply_markup=main_menu_inline_keyboard(user_id)
        )
    else:
        await update.message.reply_text(
            text=text,
            reply_markup=main_menu_inline_keyboard(user_id)
        )

# --------------------------
# 6. وظائف مشاهدة الإعلانات
# --------------------------

async def view_ads_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """عرض الإعلان التالي للمستخدم."""
    user_id = update.effective_user.id
    user_id_str = str(user_id)
    is_callback = bool(update.callback_query)
    
    # 🚨 التحقق من الحظر
    if is_user_banned(user_id):
        return

    if is_callback:
        query = update.callback_query
        await query.answer()
        
    if not ad_links:
        response_func = query.edit_message_text if is_callback else update.message.reply_text
        await response_func(
            "عذراً، لا توجد إعلانات متاحة حالياً. 😔 حاول مجدداً في وقت لاحق.",
            reply_markup=back_to_main_menu_keyboard()
        )
        return

    # 🚨 منطق التحقق من 24 ساعة
    user = get_user(user_id_str)
    current_timestamp = time.time()
    
    # تحديد الروابط المتاحة (التي لم تشاهد خلال الـ 24 ساعة الماضية)
    available_links = []
    for link in ad_links:
        last_view_time = user['ads_viewed'].get(link, 0)
        if (current_timestamp - last_view_time) > COOLDOWN_SECONDS:
            available_links.append(link)

    if not available_links:
        response_func = query.edit_message_text if is_callback else update.message.reply_text
        await response_func(
            "🤩 أحسنت! لقد شاهدت جميع الإعلانات المتاحة. ✅\n\n"
            "الرجاء المحاولة مرة أخرى بعد 24 ساعة لتظهر إعلانات جديدة.",
            reply_markup=back_to_main_menu_keyboard()
        )
        return

    current_ad_url = random.choice(available_links)
    
    context.user_data['current_ad_url'] = current_ad_url
    context.user_data['ad_points'] = POINTS_PER_AD
    
    keyboard = [[InlineKeyboardButton(f"🔗 اضغط هنا للانتقال للإعلان", url=current_ad_url)],
                [InlineKeyboardButton("✅ أكملت الإعلان ", callback_data='ad_completed')],
                [InlineKeyboardButton("🏠 الرجوع للقائمة الرئيسية", callback_data='main_menu')]] # زر القائمة الرئيسية
    
    text = (
        f"🌟 إعلان جديد! 🎁\n\n"
        f"الرجاء تخطي هذا الرابط بالكامل.\n\n"
        f" ملحوظة هامة: يرجى عدم الضغط على زر 'أكملت الإعلان' إلا بعد تخطي جميع الروابط للحفاظ على استمرارية البوت وحتى لا يتم حظرك نهائيا من البوت.\n\n"
        f"عند الانتهاء، اضغط على الزر أدناه للحصول على {POINTS_PER_AD} نقاط."
    )
    
    response_func = query.edit_message_text if is_callback else update.message.reply_text
    await response_func(
        text=text,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def ad_completed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """معالجة ضغط زر "أكملت الإعلان"."""
    query = update.callback_query
    user_id = str(query.from_user.id)
    await query.answer()

    # 🚨 التحقق من الحظر
    if is_user_banned(user_id):
        return
    
    current_ad_url = context.user_data.pop('current_ad_url', None)
    points_earned = context.user_data.pop('ad_points', None)
    
    if not current_ad_url or not points_earned:
        await query.edit_message_text(
            "❌ عذراً، انتهت صلاحية الإعلان أو حدث خطأ. يرجى العودة للقائمة الرئيسية.",
            reply_markup=back_to_main_menu_keyboard()
        )
        return

    # منح النقاط وتحديث وقت المشاهدة
    user = get_user(user_id)
    
    # تحديث النقاط
    update_user(user_id, 'points', user['points'] + points_earned)
    
    # تحديث وقت المشاهدة لهذا الرابط
    user['ads_viewed'][current_ad_url] = time.time()
    update_user(user_id, 'ads_viewed', user['ads_viewed'])

    await query.edit_message_text(
        f"🥳 أحسنت! تم إضافة {points_earned} نقاط إلى رصيدك. رصيدك الحالي: {user['points'] + points_earned} نقطة. ⭐\n"
        f"لن يظهر هذا الإعلان مرة أخرى قبل 24 ساعة.",
        reply_markup=back_to_main_menu_keyboard()
    )


# --------------------------
# 7. وظائف سحب الأرباح (Withdrawal)
# --------------------------

async def withdraw_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """عرض طرق السحب. (يتم استدعاؤها من Reply Keyboard)"""
    user_id = update.effective_user.id
    
    # 🚨 التحقق من الحظر
    if is_user_banned(user_id):
        return

    # حذف أي حالة سابقة للمستخدم
    context.user_data.pop('withdrawal_method', None)
    context.user_data.pop('withdrawal_amount', None)
    context.user_data.pop('withdrawal_points', None)
    
    user = get_user(user_id)
    
    text = (
        f"💰 نظام السحب - رصيدك الحالي: {user['points']} نقطة.\n\n"
        "يرجى اختيار طريقة السحب المفضلة لديك:"
    )
    
    # يتم استدعاء هذه الدالة فقط من Reply Keyboard، لذا نستخدم update.message.reply_text
    await update.message.reply_text(
        text=text,
        reply_markup=withdrawal_methods_keyboard()
    )

async def withdraw_start_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """عرض طرق السحب. (يتم استدعاؤها من Inline Keyboard)"""
    query = update.callback_query
    user_id = query.from_user.id
    await query.answer()

    # 🚨 التحقق من الحظر
    if is_user_banned(user_id):
        return

    # حذف أي حالة سابقة للمستخدم
    context.user_data.pop('withdrawal_method', None)
    context.user_data.pop('withdrawal_amount', None)
    context.user_data.pop('withdrawal_points', None)
    
    user = get_user(user_id)
    
    text = (
        f"💰 نظام السحب - رصيدك الحالي: {user['points']} نقطة.\n\n"
        "يرجى اختيار طريقة السحب المفضلة لديك:"
    )
    
    await query.edit_message_text(
        text=text,
        reply_markup=withdrawal_methods_keyboard()
    )


async def select_method(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """تخزين طريقة السحب وعرض المبالغ المتاحة."""
    query = update.callback_query
    await query.answer()
    
    # 🚨 التحقق من الحظر
    if is_user_banned(query.from_user.id):
        return

    method = query.data.split('_')[1] # مثال: 'method_Vodafone_Cash' -> 'Vodafone_Cash'
    context.user_data['withdrawal_method'] = method
    
    await query.edit_message_text(
        f"💳 طريقة السحب المختارة: {method.replace('_', ' ')}.\n\n"
        "يرجى اختيار المبلغ الذي تود سحبه:",
        reply_markup=withdrawal_amounts_keyboard(method)
    )

async def select_amount(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """تخزين المبلغ والنقاط المطلوبة وعرض رسالة التأكيد."""
    query = update.callback_query
    await query.answer()
    
    # 🚨 التحقق من الحظر
    if is_user_banned(query.from_user.id):
        return
    
    parts = query.data.split('_') # مثال: 'amount_100_5000'
    amount = int(parts[1])
    points_required = int(parts[2])
    
    user_id = query.from_user.id
    user = get_user(user_id)
    
    context.user_data['withdrawal_amount'] = amount
    context.user_data['withdrawal_points'] = points_required
    
    text = (
        f"💸 تأكيد طلب السحب ❓\n\n"
        f"هل أنت متأكد من سحب **{amount} جنيه** مقابل **{points_required} نقطة** من رصيدك؟\n\n"
        f"رصيدك الحالي: {user['points']} نقطة."
    )
    
    await query.edit_message_text(
        text=text,
        parse_mode='Markdown', # لضمان ظهور الخط العريض للجنيه والنقطة
        reply_markup=confirm_withdrawal_keyboard(amount, points_required)
    )

async def confirm_withdrawal(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """التحقق من الرصيد وفي حالة التأكد، طلب رقم المحفظة."""
    query = update.callback_query
    user_id = str(query.from_user.id)
    await query.answer()
    
    # 🚨 التحقق من الحظر
    if is_user_banned(user_id):
        return
    
    amount = context.user_data.get('withdrawal_amount')
    points_required = context.user_data.get('withdrawal_points')
    method = context.user_data.get('withdrawal_method')
    
    if not all([amount, points_required, method]):
        await query.edit_message_text(
            "حدث خطأ في استرجاع بيانات السحب. يرجى البدء مجدداً. 🔄",
            reply_markup=back_to_main_menu_keyboard()
        )
        return
        
    user = get_user(user_id)
    
    # 1. التحقق من النقاط
    if user['points'] < points_required:
        await query.edit_message_text(
            f"❌ فشل عملية السحب!\n\n"
            f"عدد نقاطك غير كافٍ لإجراء هذا السحب. أنت بحاجة إلى {points_required} نقطة ورصيدك هو {user['points']} نقطة. 😢",
            reply_markup=back_to_main_menu_keyboard()
        )
        # مسح الحالة المؤقتة
        context.user_data.pop('withdrawal_method', None)
        context.user_data.pop('withdrawal_amount', None)
        context.user_data.pop('withdrawal_points', None)
        return
    
    # 2. طلب رقم المحفظة
    context.user_data['awaiting_wallet_number'] = True
    
    await query.edit_message_text(
        f"✅ تم تأكيد طلبك لسحب **{amount} جنيه** عبر **{method.replace('_', ' ')}**.\n\n"
        f"الآن، يرجى **كتابة رقم المحفظة** أو حساب السحب الخاص بك في رسالة منفصلة لإتمام الطلب. 🔑",
        parse_mode='Markdown', # لضمان ظهور الخط العريض
        reply_markup=back_to_main_menu_keyboard() # نترك زر الرجوع لمنع المستخدم من التعليق
    )

async def handle_wallet_number(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """معالجة رقم المحفظة المرسل وإرسال إشعار للمشرف."""
    user_id = str(update.effective_user.id)
    wallet_number = update.message.text
    
    # 🚨 التحقق من الحظر
    if is_user_banned(user_id):
        return

    # تحقق من أن الرسالة ليست نتيجة لضغط زر القائمة الرئيسية
    if wallet_number == "🏠 القائمة الرئيسية":
        # هذه رسالة من زر الـ Reply Keyboard الدائم
        if context.user_data.get('awaiting_wallet_number'):
            # إذا كان ينتظر رقماً، نعتبرها إلغاء للعملية
            context.user_data['awaiting_wallet_number'] = False
            await update.message.reply_text("تم إلغاء طلب السحب. العودة إلى القائمة الرئيسية.", reply_markup=get_reply_keyboard())
            await main_menu(update, context)
            return

        # إذا لم يكن ينتظر رقماً، فقط نعود للقائمة الرئيسية (معالجتها في reply_button_handler)
        await main_menu(update, context)
        return

    
    if not context.user_data.get('awaiting_wallet_number'):
        # إذا لم يكن ينتظر رقماً، نعود للقائمة الرئيسية
        await main_menu(update, context)
        return

    # مسح حالة الانتظار
    context.user_data['awaiting_wallet_number'] = False
    
    # استرجاع بيانات السحب
    amount = context.user_data.pop('withdrawal_amount', None)
    points_required = context.user_data.pop('withdrawal_points', None)
    method = context.user_data.pop('withdrawal_method', None)
    
    user = get_user(user_id)
    if user['points'] < points_required:
        await update.message.reply_text(
            f"❌ عذراً، رصيدك تغير وأصبح أقل من المطلوب ({points_required} نقطة). السحب ملغى. 💔",
            reply_markup=back_to_main_menu_keyboard()
        )
        return

    # خصم النقاط
    update_user(user_id, 'points', user['points'] - points_required)

    # إرسال طلب السحب للمشرف
    admin_message = (
        f"🚨 **طلب سحب جديد!** 🚨\n\n"
        f"👤 **المستخدم:** {update.effective_user.first_name} (@{update.effective_user.username if update.effective_user.username else 'N/A'})\n"
        f"🆔 **معرف المستخدم:** `{user_id}`\n"
        f"💰 **المبلغ:** {amount} جنيه\n"
        f"⭐ **النقاط المخصومة:** {points_required} نقطة\n"
        f"💳 **طريقة السحب:** {method.replace('_', ' ')}\n"
        f"🔑 **رقم المحفظة:** `{wallet_number}`\n\n"
        f"**الرجاء معالجة الطلب في أقرب وقت.**"
    )

    admin_id_to_send = context.bot_data['admin_id_int']

    try:
        await context.bot.send_message(
            chat_id=admin_id_to_send,
            text=admin_message,
            parse_mode='Markdown'
        )
    except Exception as e:
        logger.error(f"Failed to send withdrawal request to admin: {e}")
        await update.message.reply_text("❌ عذراً، فشل إرسال الطلب إلى المسؤول. يرجى المحاولة لاحقاً. 😥", reply_markup=back_to_main_menu_keyboard())
        return

    await update.message.reply_text(
        f"✅ تم إرسال طلبك بنجاح! 🎉\n"
        f"سوف يتم معالجة طلبك وإرسال مبلغ {amount} جنيه إلى رقم محفظتك في أقرب وقت.\n"
        f"رصيدك الحالي المتبقي: {user['points'] - points_required} نقطة. ⭐",
        reply_markup=back_to_main_menu_keyboard()
    )


# --------------------------
# 8. وظائف رابط الدعوة و الدعم الفني (Referral & Support)
# --------------------------

# (وظائف referral_link, referral_link_callback, support_handler, support_handler_callback)
# لم يتم تعديلها باستثناء أنها لن تعمل إذا كان المستخدم محظوراً (بسبب فحص الحظر في button_handler و reply_button_handler)


async def referral_link(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """عرض رابط الدعوة الخاص بالمستخدم. (يتم استدعاؤها من Reply Keyboard)"""
    user_id = update.effective_user.id
    
    # 🚨 التحقق من الحظر
    if is_user_banned(user_id):
        return

    user = get_user(user_id)
    bot_info = await context.bot.get_me()
    referral_url = f"https://t.me/{bot_info.username}?start={user_id}"
    
    text = (
        f"💌 رابط الدعوة الخاص بك:\n"
        f"```{referral_url}```\n\n"
        f"**كيف يعمل؟**\n"
        f"كل شخص ينضم إلى البوت عبر هذا الرابط، ستحصل أنت وهو على **{POINTS_PER_REFERRAL} نقاط!** 🎉\n"
        f"عدد المدعوين حالياً: {user['referrals']} شخص."
    )
    
    await update.message.reply_text(
        text=text,
        parse_mode='Markdown',
        reply_markup=back_to_main_menu_keyboard()
    )

async def referral_link_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """عرض رابط الدعوة الخاص بالمستخدم. (يتم استدعاؤها من Inline Keyboard)"""
    query = update.callback_query
    user_id = query.from_user.id
    await query.answer()

    # 🚨 التحقق من الحظر
    if is_user_banned(user_id):
        return

    user = get_user(user_id)
    bot_info = await context.bot.get_me()
    referral_url = f"https://t.me/{bot_info.username}?start={user_id}"
    
    text = (
        f"💌 رابط الدعوة الخاص بك:\n"
        f"```{referral_url}```\n\n"
        f"**كيف يعمل؟**\n"
        f"كل شخص ينضم إلى البوت عبر هذا الرابط، ستحصل أنت وهو على **{POINTS_PER_REFERRAL} نقاط!** 🎉\n"
        f"عدد المدعوين حالياً: {user['referrals']} شخص."
    )
    
    await query.edit_message_text(
        text=text,
        parse_mode='Markdown',
        reply_markup=back_to_main_menu_keyboard()
    )


async def support_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """إرسال رابط الدعم الفني (يتم استدعاؤها من Reply Keyboard)"""
    
    # 🚨 التحقق من الحظر
    if is_user_banned(update.effective_user.id):
        return
    
    keyboard = [
        [InlineKeyboardButton("💬 تواصل مع الدعم الفني", url=f"https://t.me/{ADMIN_USERNAME.strip('@')}")],
        [InlineKeyboardButton("🏠 الرجوع للقائمة الرئيسية", callback_data='main_menu')]
    ]
    
    await update.message.reply_text(
        "نحن هنا للمساعدة! اضغط على الزر أدناه للتواصل مع المشرف.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def support_handler_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """إرسال رابط الدعم الفني (يتم استدعاؤها من Inline Keyboard)"""
    query = update.callback_query
    await query.answer()

    # 🚨 التحقق من الحظر
    if is_user_banned(query.from_user.id):
        return

    keyboard = [
        [InlineKeyboardButton("💬 تواصل مع الدعم الفني", url=f"https://t.me/{ADMIN_USERNAME.strip('@')}")],
        [InlineKeyboardButton("🏠 الرجوع للقائمة الرئيسية", callback_data='main_menu')]
    ]
    
    await query.edit_message_text(
        "نحن هنا للمساعدة! اضغط على الزر أدناه للتواصل مع المشرف.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# --------------------------
# 9. وظائف المشرف (Admin)
# --------------------------

def check_admin(user_id, context):
    """التحقق مما إذا كان المستخدم هو المشرف."""
    return user_id == context.bot_data['admin_id_int']

async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """عرض أوامر المشرف."""
    user_id = update.effective_user.id
    if not check_admin(user_id, context):
        return

    admin_keyboard = [
        [InlineKeyboardButton("➕ إضافة رابط إعلان", callback_data='admin_add_link')],
        [InlineKeyboardButton("➖ حذف رابط إعلان", callback_data='admin_delete_link')],
        [InlineKeyboardButton("⭐ تعديل نقاط المستخدم", callback_data='admin_manage_points')],
        [InlineKeyboardButton("📢 إرسال رسالة عامة", callback_data='admin_broadcast')],
        [InlineKeyboardButton("⚠️ إرسال تحذير لمستخدم", callback_data='admin_warn_user')], # 🆕 زر إرسال التحذير
        [InlineKeyboardButton("🚫 حظر / رفع حظر مستخدم", callback_data='admin_ban_user')], # 🆕 زر الحظر
        [InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data='main_menu')],
    ]

    await update.message.reply_text(
        "🛠 لوحة تحكم المشرف 🛠",
        reply_markup=InlineKeyboardMarkup(admin_keyboard)
    )

async def admin_callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """معالجة استجابات المشرف."""
    query = update.callback_query
    user_id = query.from_user.id
    await query.answer()

    if not check_admin(user_id, context):
        await query.edit_message_text("ليس لديك صلاحية الوصول لهذه الأوامر.")
        return

    action = query.data.split('_')[1]

    if action == 'add':
        context.user_data['admin_state'] = 'awaiting_link'
        await query.edit_message_text("يرجى إرسال رابط الإعلان الجديد (Link Just) في رسالة منفصلة. 🔗")
    
    elif action == 'delete':
        if not ad_links:
            await query.edit_message_text("لا توجد روابط إعلانات لحذفها.")
            return

        delete_keyboard = []
        for i, link in enumerate(ad_links):
            delete_keyboard.append([InlineKeyboardButton(f"❌ {link}", callback_data=f'admin_confirm_delete_{i}')])
        delete_keyboard.append([InlineKeyboardButton("🔙 إلغاء", callback_data='admin_menu')])
        delete_keyboard.append([InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data='main_menu')])

        await query.edit_message_text(
            "اختر الرابط الذي تريد حذفه:",
            reply_markup=InlineKeyboardMarkup(delete_keyboard)
        )

    elif action == 'confirm': # حذف رابط
        parts = query.data.split('_')
        if len(parts) >= 4 and parts[3].isdigit():
            index = int(parts[3])
            if 0 <= index < len(ad_links):
                deleted_link = ad_links.pop(index)
                save_data(ad_links, AD_LINKS_FILE)
                await query.edit_message_text(f"✅ تم حذف الرابط: {deleted_link}", reply_markup=back_to_main_menu_keyboard())
            else:
                await query.edit_message_text("خطأ في تحديد الرابط.", reply_markup=back_to_main_menu_keyboard())
        
    elif action == 'broadcast':
        context.user_data['admin_state'] = 'awaiting_broadcast'
        await query.edit_message_text("يرجى إرسال نص الرسالة العامة الآن. 📢", reply_markup=back_to_main_menu_keyboard())
    
    elif action == 'manage': # إدارة النقاط
        context.user_data['admin_state'] = 'awaiting_target_id_for_points'
        await query.edit_message_text("يرجى إرسال **المعرف الرقمي للمستخدم (User ID)** الذي تريد تعديل نقاطه. 🆔", reply_markup=back_to_main_menu_keyboard())

    # 🆕 إرسال تحذير
    elif action == 'warn':
        context.user_data['admin_state'] = 'awaiting_target_id_for_warn'
        await query.edit_message_text("يرجى إرسال **المعرف الرقمي للمستخدم (User ID)** الذي تريد تحذيره. 🆔", reply_markup=back_to_main_menu_keyboard())
        
    # 🆕 حظر / رفع حظر
    elif action == 'ban':
        context.user_data['admin_state'] = 'awaiting_target_id_for_ban'
        await query.edit_message_text("يرجى إرسال **المعرف الرقمي للمستخدم (User ID)** الذي تريد حظره أو رفع الحظر عنه. 🆔", reply_markup=back_to_main_menu_keyboard())


    elif action == 'menu':
        await admin_command(update, context) # العودة لقائمة المشرف


async def admin_execute_ban_unban(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """تنفيذ الحظر أو رفع الحظر بناءً على ضغطة الزر."""
    query = update.callback_query
    user_id = query.from_user.id
    await query.answer()

    if not check_admin(user_id, context):
        await query.edit_message_text("ليس لديك صلاحية الوصول لهذه الأوامر.")
        return

    # admin_execute_ban_123456789 or admin_execute_unban_123456789
    parts = query.data.split('_')
    action = parts[2] # 'ban' or 'unban'
    target_id = parts[3]

    if action == 'ban':
        if ban_user_id(target_id):
            message = f"✅ تم حظر المستخدم **{target_id}** بنجاح. لن يتمكن من استخدام البوت بعد الآن."
            # إرسال إشعار للمستخدم المحظور
            try:
                await context.bot.send_message(chat_id=target_id, text="🚫 تنبيه: تم حظرك من استخدام هذا البوت بواسطة الإدارة.")
            except Exception:
                pass
        else:
            message = f"⚠️ المستخدم **{target_id}** محظور بالفعل."
    
    elif action == 'unban':
        if unban_user_id(target_id):
            message = f"✅ تم رفع الحظر عن المستخدم **{target_id}** بنجاح. 🔓"
            # إرسال إشعار للمستخدم المرفوع عنه الحظر
            try:
                await context.bot.send_message(chat_id=target_id, text="✅ تنبيه: تم رفع الحظر عنك. يمكنك الآن استخدام البوت مرة أخرى.")
            except Exception:
                pass
        else:
            message = f"⚠️ المستخدم **{target_id}** ليس محظوراً أصلاً."

    await query.edit_message_text(
        message,
        parse_mode='Markdown',
        reply_markup=back_to_main_menu_keyboard()
    )


async def handle_admin_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """معالجة رسائل المشرف للإضافة والبث وتعديل النقاط والتحذير والحظر."""
    user_id = update.effective_user.id
    if not check_admin(user_id, context):
        return

    state = context.user_data.pop('admin_state', None)
    text = update.message.text
    
    if state == 'awaiting_link':
        ad_links.append(text)
        save_data(ad_links, AD_LINKS_FILE)
        await update.message.reply_text(f"✅ تم إضافة الرابط بنجاح! مجموع الروابط: {len(ad_links)}", reply_markup=back_to_main_menu_keyboard())
    
    elif state == 'awaiting_broadcast':
        success_count = 0
        failure_count = 0
        user_ids_to_broadcast = list(user_data.keys())
        admin_id_int = context.bot_data['admin_id_int']

        await update.message.reply_text(f"بدء إرسال رسالة البث إلى {len(user_ids_to_broadcast)} مستخدم... ⏳")
        
        for uid in user_ids_to_broadcast:
            try:
                if int(uid) != admin_id_int:
                    await context.bot.send_message(chat_id=uid, text=f"📢 رسالة هامة من الإدارة:\n\n{text}")
                    success_count += 1
                await asyncio.sleep(0.05)
            except Exception:
                failure_count += 1

        await update.message.reply_text(
            f"✅ تم الانتهاء من البث! 🎉\n"
            f"عدد الرسائل المرسلة بنجاح: {success_count}\n"
            f"عدد الرسائل الفاشلة: {failure_count}",
            reply_markup=back_to_main_menu_keyboard()
        )
    
    elif state == 'awaiting_target_id_for_points':
        target_id = text.strip()
        if target_id.isdigit() and target_id in user_data:
            context.user_data['admin_target_id'] = target_id
            target_user = get_user(target_id)
            context.user_data['admin_state'] = 'awaiting_points_change'
            await update.message.reply_text(
                f"✅ تم تحديد المستخدم. نقاطه الحالية: **{target_user['points']}** نقطة.\n\n"
                f"الآن، أرسل لي **النقاط المراد إضافتها أو خصمها**.\n"
                f"أمثلة:\n"
                f"➕ لإضافة 100 نقطة: `+100`\n"
                f"➖ لخصم 500 نقطة: `-500`",
                parse_mode='Markdown'
            )
        else:
            await update.message.reply_text("❌ معرف المستخدم غير صحيح أو غير موجود في البوت. حاول مجدداً أو اضغط /admin للعودة.")
            context.user_data['admin_state'] = 'awaiting_target_id_for_points'

    elif state == 'awaiting_points_change':
        target_id = context.user_data.pop('admin_target_id', None)
        
        if not target_id or not (text.startswith('+') or text.startswith('-')) or not text[1:].isdigit():
            await update.message.reply_text("❌ صيغة غير صحيحة. يجب أن تكون `+رقم` أو `-رقم`. حاول مجدداً.")
            context.user_data['admin_state'] = 'awaiting_target_id_for_points'
            return

        try:
            points_change = int(text)
            target_user = get_user(target_id)
            new_points = max(0, target_user['points'] + points_change) # النقاط لا يمكن أن تقل عن صفر
            
            update_user(target_id, 'points', new_points)
            
            # إرسال إشعار للمستخدم المستهدف
            try:
                await context.bot.send_message(
                    chat_id=target_id, 
                    text=f"🔔 تم تعديل رصيدك بواسطة المشرف:\n"
                         f"{'تم إضافة' if points_change > 0 else 'تم خصم'} {abs(points_change)} نقطة.\n"
                         f"رصيدك الجديد هو: {new_points} نقطة. ⭐"
                )
            except Exception:
                pass # لا مشكلة إذا لم نتمكن من إشعار المستخدم

            await update.message.reply_text(
                f"✅ تم التعديل بنجاح!\n"
                f"👤 المستخدم: `{target_id}`\n"
                f"⭐ التعديل: {text} نقطة\n"
                f"✨ الرصيد الجديد: {new_points} نقطة.",
                parse_mode='Markdown',
                reply_markup=back_to_main_menu_keyboard()
            )

        except ValueError:
            await update.message.reply_text("❌ يجب أن يكون التعديل رقماً صحيحاً مسبوقاً بـ + أو -.")
            context.user_data['admin_state'] = 'awaiting_target_id_for_points'
            
    # 🆕 معالجة انتظار معرف المستخدم للتحذير
    elif state == 'awaiting_target_id_for_warn':
        target_id = text.strip()
        if target_id.isdigit() and target_id in user_data:
            context.user_data['admin_target_id'] = target_id
            context.user_data['admin_state'] = 'awaiting_warning_message'
            await update.message.reply_text(
                f"✅ تم تحديد المستخدم `{target_id}`. يرجى الآن **كتابة رسالة التحذير** التي تريد إرسالها إليه.",
                parse_mode='Markdown',
                reply_markup=back_to_main_menu_keyboard()
            )
        else:
            await update.message.reply_text("❌ معرف المستخدم غير صحيح أو غير موجود. حاول مجدداً.", reply_markup=back_to_main_menu_keyboard())
            context.user_data['admin_state'] = 'awaiting_target_id_for_warn'

    # 🆕 معالجة رسالة التحذير
    elif state == 'awaiting_warning_message':
        target_id = context.user_data.pop('admin_target_id', None)
        warning_message = text

        if not target_id:
             await update.message.reply_text("❌ حدث خطأ في تحديد المستخدم المستهدف. يرجى البدء من جديد.", reply_markup=back_to_main_menu_keyboard())
             return

        try:
            await context.bot.send_message(
                chat_id=target_id,
                text=f"⚠️ **تحذير من الإدارة!** ⚠️\n\n{warning_message}",
                parse_mode='Markdown'
            )
            await update.message.reply_text(f"✅ تم إرسال رسالة التحذير بنجاح إلى المستخدم `{target_id}`.", parse_mode='Markdown', reply_markup=back_to_main_menu_keyboard())
        except Exception as e:
            await update.message.reply_text(f"❌ فشل إرسال الرسالة للمستخدم `{target_id}`. (قد يكون المستخدم قد حظر البوت).", parse_mode='Markdown', reply_markup=back_to_main_menu_keyboard())

    # 🆕 معالجة انتظار معرف المستخدم للحظر/رفع الحظر
    elif state == 'awaiting_target_id_for_ban':
        target_id = text.strip()
        if target_id.isdigit() and target_id in user_data:
            target_id_str = target_id
            is_banned = is_user_banned(target_id_str)

            ban_keyboard = [
                [InlineKeyboardButton(f"🚫 حظر المستخدم", callback_data=f'admin_execute_ban_{target_id_str}')] if not is_banned else
                 [InlineKeyboardButton(f"✅ رفع الحظر عن المستخدم", callback_data=f'admin_execute_unban_{target_id_str}')],
                [InlineKeyboardButton("🔙 العودة لقائمة المشرف", callback_data='admin_menu')]
            ]
            
            status_text = "محظور حالياً" if is_banned else "غير محظور حالياً"

            await update.message.reply_text(
                f"👤 حالة المستخدم `{target_id_str}`: **{status_text}**.\n\n"
                f"اختر الإجراء المطلوب:",
                parse_mode='Markdown',
                reply_markup=InlineKeyboardMarkup(ban_keyboard)
            )
        else:
            await update.message.reply_text("❌ معرف المستخدم غير صحيح أو غير موجود. حاول مجدداً.", reply_markup=back_to_main_menu_keyboard())
            context.user_data['admin_state'] = 'awaiting_target_id_for_ban'
            
    # إذا لم يكن هناك حالة انتظار إدارية، نرسل القائمة الرئيسية
    else:
        # هذه الرسالة قد تكون رسالة نصية عادية من المشرف لا ترتبط بأي حالة
        await main_menu(update, context)


# --------------------------
# 10. دالة المعالجة العامة (لأزرار Reply Keyboard)
# --------------------------

async def reply_button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """معالجة ضغطات أزرار Reply Keyboard وإعادة توجيهها."""
    user_id = update.effective_user.id
    # 🚨 التحقق من الحظر
    if is_user_banned(user_id):
        # المستخدم المحظور لا يجب أن يتفاعل
        return
        
    text = update.message.text
    
    if text.startswith("🔗 مشاهدة إعلان"):
        await view_ads_start(update, context)
    elif text == "💰 سحب الأرباح":
        await withdraw_start(update, context)
    elif text == "💌 رابط الدعوة":
        await referral_link(update, context)
    elif text == "🧑‍💻 الدعم الفني":
        await support_handler(update, context)
    elif text == "🏠 القائمة الرئيسية": # معالجة زر القائمة الرئيسية الدائم
        # سيتم معالجة حالة انتظار رقم المحفظة داخل handle_wallet_number
        if not context.user_data.get('awaiting_wallet_number'):
            await main_menu(update, context)
        else:
            await handle_wallet_number(update, context)
    else:
        # رسالة عادية لا علاقة لها بأي عملية (قد تكون رقم محفظة أو غيره)
        await handle_wallet_number(update, context)


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """معالجة جميع ضغطات الأزرار (Inline Keyboards)."""
    query = update.callback_query
    data = query.data
    
    # 🚨 التحقق من الحظر
    if is_user_banned(query.from_user.id):
        await query.answer("🚫 لقد تم حظرك من استخدام هذا البوت.")
        return
    
    if data == 'main_menu':
        await main_menu(update, context)
    elif data == 'ad_completed':
        await ad_completed(update, context)
    
    # 🚨 معالجة أزرار القائمة الرئيسية المضمنة (Inline Keyboard)
    elif data == 'view_ads_inline':
        await view_ads_start(update, context)
    elif data == 'withdraw_start_inline':
        await withdraw_start_callback(update, context)
    elif data == 'referral_link_inline':
        await referral_link_callback(update, context)
    elif data == 'support_link_inline':
        await support_handler_callback(update, context)
        
    elif data.startswith('method_'):
        await select_method(update, context)
    elif data.startswith('amount_'):
        await select_amount(update, context)
    elif data.startswith('confirm_'):
        await confirm_withdrawal(update, context)
    elif data.startswith('admin_'):
        if data.startswith('admin_execute_ban_') or data.startswith('admin_execute_unban_'): # 🆕 تنفيذ الحظر/رفع الحظر
            await admin_execute_ban_unban(update, context)
        else:
            await admin_callback_handler(update, context)
    


# --------------------------
# 11. تشغيل البوت
# --------------------------

def main() -> None:
    """إعداد وتشغيل البوت."""
    if BOT_TOKEN == "YOUR_BOT_TOKEN" or ADMIN_USER_ID == "YOUR_ADMIN_NUMERIC_ID":
        print("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
        print("!! يرجى تغيير قيمة BOT_TOKEN و ADMIN_USER_ID في بداية الملف !!")
        print("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
        return

    application = Application.builder().token(BOT_TOKEN).build()
    
    # 🚨 تحويل ADMIN_USER_ID إلى عدد صحيح مرة واحدة وتخزينه
    try:
        admin_id_int = int(ADMIN_USER_ID)
        application.bot_data['admin_id_int'] = admin_id_int
    except ValueError:
        print("!! خطأ: ADMIN_USER_ID يجب أن يكون رقماً صحيحاً. يرجى مراجعته. !!")
        return

    # الأوامر الرئيسية
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("admin", admin_command, filters=filters.User(admin_id_int)))
    
    # معالج لضغطات أزرار Reply Keyboard و رسائل المستخدم العادية (لرقم المحفظة أو أوامر المشرف)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.User(admin_id_int), reply_button_handler))
    
    # معالج لرسائل المشرف النصية (إضافة رابط، بث، تعديل نقاط، تحذير، حظر)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.User(admin_id_int), handle_admin_message))

    # معالج الأزرار (Callback Queries)
    application.add_handler(CallbackQueryHandler(button_handler))

    # تشغيل البوت (Polling)
    print("Bot is starting...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
