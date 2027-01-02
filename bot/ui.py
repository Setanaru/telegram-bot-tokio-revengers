import asyncio
import logging
from contextlib import suppress
from contextvars import ContextVar

from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError, TelegramRetryAfter, TelegramServerError
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto, WebAppInfo

from . import db
from .config import ADMIN_IDS
from .msg import parts, size

log = logging.getLogger(__name__)
BACK, ADM = ("⬅️ Bosh menyu", "menu"), ("🛠 Admin panel", "adm")
WAR, EARN, TRADE, TOP = ("⬅️ Urush", "war"), ("⬅️ Pul topish", "earn"), ("⬅️ Savdo", "trade"), ("⬅️ Reyting", "top")
# bosh menyudagi bo'lim ichida turgan sahifalar: «orqaga» o'sha bo'limga qaytaradi (kalit — tugma ma'lumotining boshi)
PARENT = {"terr": WAR, "qm": ("⬅️ Ittifoq", "ally"), "sp": WAR, "train": WAR, "hx": WAR, "sg": ("⬅️ Personajlar", "hx"), "don": WAR, "quests": EARN, "gift": EARN, "miss": EARN, "income": EARN, "street": EARN, "arena": EARN, "cz": EARN,
          "shop": TRADE, "bank": TRADE, "mk": TRADE, "season": TOP}
# admin paneldagi bo'limlar (handlers/admin.py SECTIONS): ulardagi sahifalarda «Admin panel» tugmasi bo'limning o'ziga qaytaradi
for _up, _pages in ((("⬅️ Voqealar", "adm_g:ev"), "adm_sched adm_x2 adm_cz adm_inv adm_ic adm_iu adm_raid adm_qm adm_kis adm_uch adm_ssn adm_tb adm_tw adm_fest adm_donx"),
                    (("⬅️ O'yinchi", "adm_g:pl"), "adm_find adm_gw:tw adm_gw:old adm_list adm_ref adm_give adm_pool adm_pt adm_bl adm_bn st_ban adm_al ap"), (("⬅️ To'lovlar", "adm_g:pay"), "adm_orders adm_ordh adm_vip adm_ds"),
                    (("⬅️ E'lonlar", "adm_g:ad"), "adm_bc adm_ml adm_news adm_newsok adm_quiz adm_quizq adm_promo adm_pr adm_gw adm_gift"), (("⬅️ Kuzatuv", "adm_g:mon"), "rt adm_stats adm_book adm_fc adm_log adm_backup"),
                    (("⬅️ Sozlama", "adm_g:set"), "adm_tn adm_subs adm_hp adm_prem adm_badge adm_st adm_sa adm_season")):
    PARENT |= dict.fromkeys(_pages.split(), _up)
SHORT = {"⬅️ Bosh menyu": "⬅️ Menyu", "🛠 Admin panel": "🛠 Admin", "📡 Jonli kuzatuv": "📡 Kuzatuv", "🦸 Personajlar": "🦸 Personaj"}      # uchta yonma-yon tursa
WAIT_MAX = 5        # Telegram shuncha soniyagacha kuttirsa, sahifa o'zi kutib chiqadi


class Reg(StatesGroup):
    name = State()
    gang = State()


class Ally(StatesGroup):
    name = State()
    photo = State()
    motto = State()


class VipReceipt(StatesGroup):
    photo = State()


class WarSearch(StatesGroup):
    query = State()


class Admin(StatesGroup):
    broadcast = State()
    find = State()
    amount = State()
    mail_btn = State()
    promo = State()
    gift = State()
    gw_name = State()
    gw_sum = State()
    season = State()
    chat = State()
    emoji = State()
    inv_units = State()
    inv_owner = State()
    badge = State()
    quiz = State()
    quiz_prize = State()
    news = State()
    discount = State()
    hero_pic = State()
    staff = State()
    staff_ban = State()
    ban_why = State()
    tune = State()
    agenda = State()


class Player(StatesGroup):
    promo = State()
    rename = State()
    ally_msg = State()
    price = State()
    decree = State()
    media = State()
    motto = State()
    face = State()
    spy = State()
    bank = State()
    qty = State()


def bar(n, goal, width=8) -> str:
    k = min(width, int(width * n / goal)) if goal else width
    return "▰" * k + "▱" * (width - k)


# tugma rangi: yashil — olish, sotib olish, rozilik; qizil — hujum, rad etish, o'chirish va qaytarib bo'lmaydigan ish
GREEN = ("collect", "qclaim:", "t1get", "vd", "arenago", "st:go", "rc:start", "hx:free", "hx:pro", "sg:roll", "heal", "ai:", "la:", "vok:", "mb:", "vr:", "bk:lok",
         "check_sub", "adm_sub:", "adm_iy:", "cf:ok", "adm_fc:ok", "adm_fc:allok")
DANGER = ("ta:", "tay:", "lx", "pf:", "ak:", "adm_bdy:", "adm_premclear2", "adm_donx", "adm_ifree:yes", "adm_ic:yes", "adm_ic:go", "adm_war:0")


def tone(text, data):
    """Tugma rangi (None — oddiy). Tanlangan narsani bildiradigan ✅ belgisi rang bermaydi."""
    if data == "noop":
        return None
    if text.startswith(("❌", "🗑", "🚀 HUJUM", "🚀 Yuborish", "⚔️ OZOD", "⚔️ Hujum")) or data.startswith(DANGER) or data.endswith((":reset2", "!")):       # «!» — muhim admin ishiga «Ha» (sure.py)
        return "danger"
    if data.startswith(GREEN) or ":ok:" in data or text.startswith("🛡 Qo'riqchi yuborish") or data.startswith("ho:") and text.startswith("✅"):
        return "success"
    return None


# Telegram tugmasidagi harflarning eni (Roboto Medium, 15 dp). Ro'yxatda yo'q harf — 8.5, emoji — 15
_LETTERS = {c: w for w, letters in ((2.5, "'"), (3.5, " ,;|’‘"), (4, "!.:I[]ijl·"), (5, "\"()-`t•"), (5.5, "fr"), (6, "/*"), (7.5, "?svxyz"), (8, "Lacek¥×>"),
                                    (9, "#STYZ"), (9.5, "&BKPRVX–"), (10, "ACDGU"), (10.5, "HNOQ"), (11.5, "%w—"), (13, "MWm@")) for c in letters}
ROOM = {1: 320, 2: 150, 3: 93, 4: 68, 5: 52}      # tor telefonda bir qatorda 1, 2, 3... ta tugma tursa, har birining yozuviga qoladigan joy


def wide(text) -> float:
    """Tugma yozuvi ekranda qancha joy egallaydi."""
    return sum(_LETTERS.get(c) or (0 if c in "\ufe0f\u200d" else 15 if ord(c) > 0x2100 and c != "−" else 8.5) for c in text)


def cut(text, n=2) -> str:
    """Uzun nomni (to'da, o'yinchi) n ta tugma yonma-yon sig'adigan qilib qisqartiradi. To'liq nomi xabar matnida turadi."""
    if wide(text) <= ROOM[n]:
        return text
    while wide(text + "…") > ROOM[n]:
        text = text[:-1].rstrip()
    return text + "…"


def fits(row) -> bool:
    """Shu tugmalar bir qatorda tursa, birortasining yozuvi kesilib qolmaydimi."""
    return len(row) == 1 or all(wide(SHORT.get(b[0], b[0]) if len(row) > 2 else b[0]) + (18 if b[2:] and b[2] else 0) <= ROOM[len(row)] for b in row)


def grid(buttons, most=3):
    """Tugmalarni qatorlarga joylaydi: yozuvi kesilmasa 3 tadan, uzunroqlari 2 tadan, juda uzuni yolg'iz. Tartibi o'zgarmaydi."""
    best = [(0, 0, [])]         # best[k] — oxirgi k ta tugmaning eng kam qatorli joylashuvi: (qatorlar, notekislik, o'zi)
    for i in range(len(buttons) - 1, -1, -1):
        ways = []
        for n in range(min(most, len(buttons) - i), 0, -1):
            row = list(buttons[i:i + n])
            if fits(row):
                q, bad, rest = best[len(buttons) - i - n]
                ways.append((q + 1, bad + (most - n) ** 2, [row] + rest))
        best.append(min(ways, key=lambda w: w[:2]))
    return best[-1][2]


def kb(rows):
    out = []
    risky = any(b[1].startswith(DANGER) or b[1].endswith("!") for row in rows for b in row)       # xavfli savolda faqat «Ha» qizil, «Yo'q» emas
    for row in rows:
        r = []
        for text, data, *icon in row:           # uchinchisi — tugmadagi premium emoji id si (ixtiyoriy)
            if len(row) > 2:
                text = SHORT.get(text, text)
            if data.startswith(("http://", "https://")):
                r.append(InlineKeyboardButton(text=text, url=data))
            elif data.startswith("app:"):           # mini ilova (faqat shaxsiy chatda)
                r.append(InlineKeyboardButton(text=text, web_app=WebAppInfo(url=data[4:]), style="success"))
            else:
                r.append(InlineKeyboardButton(text=text, callback_data=data, style=None if risky and text.startswith(("❌ Yo'q", "❌ Bekor")) else tone(text, data), icon_custom_emoji_id=icon[0] if icon else None))
        if r:
            out.append(r)
    return InlineKeyboardMarkup(inline_keyboard=out)


async def patient(call):
    """Telegram «biroz kuting» desa yoki internet bir lahza uzilsa, kutib yana bir marta urinadi."""
    try:
        return await call()
    except TelegramRetryAfter as e:
        if e.retry_after > WAIT_MAX:
            raise
        await asyncio.sleep(e.retry_after)
    except (TelegramNetworkError, TelegramServerError):
        await asyncio.sleep(1)
    return await call()


def homeward(data, rows, uid=0, old=False):
    """old — eski rejimdagi o'yinchi: bo'limlari yo'q, «Bosh menyu» o'z joyida qoladi.
    Bo'lim ichidagi sahifada «Bosh menyu» (adminda «Admin panel») o'rniga bo'limning o'ziga qaytish tugmasi turadi."""
    up = PARENT.get(data) or PARENT.get((data or "").split(":")[0])
    if not up or any(b[1] == up[1] for r in rows for b in r):
        return rows
    root = BACK
    if up[1].startswith("adm_g"):
        if uid not in ADMIN_IDS:        # yordamchi adminda bo'limlar yo'q: o'z paneliga qaytadi
            return rows
        root = ADM
        rows = [[(b[0], up[1]) if b[1] == "adm" and b[0].startswith("❌") else b for b in r] for r in rows]       # bekor qilinsa ham shu bo'lim
    elif old:
        return rows
    return [[up if b == root else b for b in r] for r in rows]


async def show(cb: CallbackQuery, text: str, rows):
    """Xabarni joyida yangilaydi (inline menyu)."""
    old = await db.val("SELECT menu_old FROM players WHERE user_id=?", cb.from_user.id)
    rows, m = homeward(cb.data, rows, cb.from_user.id, old), cb.message
    if getattr(getattr(m, "chat", None), "type", "private") != "private":       # mini ilova tugmasi faqat shaxsiy chatda ishlaydi
        rows = [[b for b in row if not str(b[1]).startswith("app:")] for row in rows]
    (text, *rest), markup = parts(text), kb(rows)
    if rest:            # juda uzun sahifaning sig'gani ko'rinadi
        text += "\n…"
    new = lambda: m.answer(text, reply_markup=markup)
    # eski (48 soatdan oshgan) xabarning o'zi emas, faqat raqami keladi — shuning uchun raqami bo'yicha yangilaymiz
    edit = lambda: cb.bot.edit_message_text(text, chat_id=m.chat.id, message_id=m.message_id, reply_markup=markup)
    try:
        if any(getattr(m, k, None) for k in ("photo", "video", "animation")):
            # rasmli profildan matnli sahifaga: rasmni matnga aylantirib bo'lmaydi, shuning uchun yangilaymiz
            with suppress(Exception):
                await m.delete()
            await patient(new)
        else:
            try:
                await patient(edit)
            except TelegramBadRequest as e:
                if "not modified" not in str(e):
                    await patient(new)
    except TelegramRetryAfter as e:
        await alert(cb, f"⏳ Telegram biroz kuttiryapti. {e.retry_after} soniyadan keyin /menu ni bosing.")
        return
    with suppress(Exception):
        await cb.answer()


async def show_photo(cb: CallbackQuery, photo: str, text: str, rows, swap=False):
    """Sahifani rasm bilan ko'rsatadi. Rasm yo'q, matn sig'masa yoki Telegram qabul qilmasa — oddiy matnli sahifa.
    swap — xabarda boshqa rasm turgan bo'lishi mumkin: yozuvi bilan birga rasmi ham almashtiriladi."""
    if not photo or size(text) > 1024:
        await show(cb, text, rows)
        return
    async def fresh():
        await cb.message.answer_photo(photo, caption=text, reply_markup=kb(rows))
        with suppress(Exception):
            await cb.message.delete()
    try:
        if getattr(cb.message, "photo", None):          # rasm allaqachon turibdi: faqat yozuvi yangilanadi
            try:
                if swap:
                    await cb.message.edit_media(InputMediaPhoto(media=photo, caption=text), reply_markup=kb(rows))
                else:
                    await cb.message.edit_caption(caption=text, reply_markup=kb(rows))
            except TelegramBadRequest as e:
                if "not modified" not in str(e):
                    if not swap:
                        raise
                    await fresh()
        else:
            await fresh()
    except Exception as e:
        log.warning("rasmli sahifa chiqmadi: %s", e)
        await show(cb, text, rows)
        return
    with suppress(Exception):
        await cb.answer()


HEARD = ContextVar("heard", default=None)       # bosh admin ruxsati bilan keyin bajarilayotgan ish: tugma eskirgan, oynacha yozuvi shu ro'yxatga tushadi (sure.py)


async def alert(cb: CallbackQuery, text: str):
    if HEARD.get() is not None:
        HEARD.get().append(text)
        return
    with suppress(Exception):
        await cb.answer(text, show_alert=True)


async def toast(cb: CallbackQuery, text: str = ""):
    """Ekran tepasida bir zum ko'rinadigan yozuv. Tugma eskirgan yoki internet uzilgan bo'lsa ham boshlangan ish davom etadi."""
    if text and HEARD.get() is not None:
        HEARD.get().append(text)
        return
    with suppress(Exception):
        await cb.answer(text or None)
