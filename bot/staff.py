"""👮 Yordamchi adminlar: bosh admin (ADMIN_IDS) har biriga alohida vazifa beradi. Vazifa — bosa oladigan tugmalari (keys) va yozib yuboradigan
bosqichlari (typed). Bu yerda yozilmagan har qanday admin tugmasi faqat bosh adminda ishlaydi: baza, mavsum, sozlama, Kisaki, qoidalar, yordamchilar."""
import json
import re
from typing import NamedTuple

from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, InlineKeyboardMarkup

from . import db
from .config import ADMIN_IDS


class Role(NamedTuple):
    group: str              # GROUPS dagi guruhi
    name: str               # tugmadagi nomi
    about: str              # nima qila oladi
    page: str               # o'z panelidan ochiladigan sahifa (bo'sh — alohida sahifasi yo'q)
    keys: str               # bosa oladigan tugmalari
    typed: tuple = ()       # ui.Admin bosqichlari


GROUPS = {"ev": "⚔️ Voqealar", "ad": "📢 E'lonlar", "tr": "🧹 Tartib", "pl": "👥 O'yinchilar", "mo": "📊 Pul va hisobot"}
ROLES = {
    "war": Role("ev", "⚔️ Urush", "urushni boshlaydi, to'xtatadi va jadvalini tuzadi", "adm_sched", r"adm_war:\d+|adm_sched(:.*)?"),
    "inv": Role("ev", "🚨 Bosqin", "bosqin tuzadi, boshlaydi va yo'ldagisini bekor qiladi", "adm_inv", r"adm_inv(:(now|off)\??)?|adm_ic(:.*)?", ("inv_units",)),
    "raid": Role("ev", "🥷 Bezorilar", "mayda bezorilar va ittifoqlarga qamal yuboradi, qaytarib oladi", "adm_raid", r"adm_raid(:.*)?|adm_raidx|adm_qm(:.*)?"),
    "uch": Role("ev", "🚶 Uchlik", "uchlikni shaharga chiqaradi va qaytaradi", "adm_uch", r"adm_uch(:.*)?"),
    "night": Role("ev", "🎬 Kechalar", "mavsum taqvimini tuzadi; kecha, kulfat va urush burilishlarini boshlaydi yoki to'xtatadi", "adm_ssn", r"adm_ssn(:.*)?|adm_tb(:.*)?|adm_tw(:.*)?"),
    "x2": Role("ev", "💥 x2 daromad", "2–24 soatlik x2 daromadni yoqadi va to'xtatadi", "adm_x2", r"adm_x2(:\d+)?"),
    "fest": Role("ev", "🏮 Festival", "festivallarni yoqadi, o'chiradi va qayta e'lon qiladi", "adm_fest", r"adm_fest(:.*)?"),
    "cz": Role("ev", "🎰 Kazino", "kazinoni ochadi, yopadi va hisobotini ko'radi", "adm_cz", r"adm_cz(:sw)?"),
    "quiz": Role("ad", "🧠 Quiz", "rasmiy guruhda quiz boshlaydi, to'xtatadi va mavzusini tanlaydi", "adm_quiz", r"adm_quiz|adm_quizgo:\d+|adm_quizt(:\w+)?"),
    "ask": Role("ad", "✍️ Savollar", "quizga o'z savolini qo'shadi va o'chiradi", "adm_quizq", r"adm_quizadd|adm_quizq(:\d+)?|adm_quizdel:\d+(:\d+)?", ("quiz",)),
    "promo": Role("ad", "🎟 Promokod", "promokod ochadi va kanalga e'lon qiladi (miqdori cheklangan)", "adm_promo", r"adm_promo|adm_pr(:.*)?", ("promo",)),
    "news": Role("ad", "📰 Kanal posti", "rasmiy kanalga post chiqaradi", "adm_news", r"adm_news(go|w|ok)?", ("news",)),
    "mail": Role("ad", "📢 Xabar", "hamma o'yinchiga shaxsiy xabar yuboradi", "adm_bc", r"adm_bc|adm_ml:.*", ("broadcast", "mail_btn")),
    "sale": Role("ad", "🏷 Chegirma", "VIP packlarga chegirma e'lon qiladi va to'xtatadi", "adm_ds", r"adm_ds(:.*)?", ("discount",)),
    "gw": Role("ad", "🎮 O'yinli sovg'a", "mini o'yinli sovg'a tayyorlaydi, yuboradi va tugatadi", "adm_gw", r"adm_gw(:(name|sum|ask|go|force|stop2?|h:\d+|c:\w+))?", ("gw_name", "gw_sum")),
    "ban": Role("tr", "🚫 Bloklash", "o'yinchini bloklaydi, blokdan chiqaradi va bitta qurilmadagi akkauntlarni tekshiradi", "st_ban",
                r"st_ban(:.*)?|adm_bl(:.*)?|adm_bn:.*|adm_gw:(tw|old|d|k|ok|un|x)(:.*)?", ("staff_ban", "ban_why")),
    "mod": Role("tr", "🧹 Tartib", "odobsiz rasm, video, shior va ittifoq nomini o'chiradi", "adm_fc", r"pmdel:\d+|mottodel:\d+|allydel:\w+:\d+|adm_fc(:(all:|ok:|allok|x:).*)?|adm_al(:\d+|:v:\d+)?"),
    "view": Role("pl", "👁 Kartalar", "o'yinchilarni qidiradi va kartasini ko'radi (o'zgartira olmaydi)", "adm_find", r"adm_find|adm_list:\d+(:\w)?|adm_ref:.*|ap:\d+:(view|land|log)", ("find",)),
    "gift": Role("pl", "🎁 Sovg'a berish", "o'yinchiga yuan, oziq va odam beradi (kunlik chegarasi bor, o'ziga bera olmaydi)", "adm_find",
                 r"adm_find|ap:\d+:(view|land|money|un|m-[yf]-\d+|un-\w+-\d+)", ("find",)),
    "land": Role("pl", "🏙 Ko'chalar", "egasiz ko'chalarni ochadi, yopadi va hududsizlarga ko'cha beradi", "adm_pool", r"adm_pool(:.*)?|adm_pt:.*|adm_home"),
    "pay": Role("mo", "💳 To'lovlar", "chekni ko'radi, to'lovni tasdiqlaydi yoki rad etadi", "adm_ordh", r"adm_orders|adm_ordh(:.*)?|vok:\d+|vno:\d+"),
    "stats": Role("mo", "📊 Statistika", "bot statistikasini ko'radi (tushum ko'rsatilmaydi)", "adm_stats", r"adm_stats(:[pge])?"),
    "live": Role("mo", "📡 Real-time", "o'yinda hozir nima bo'layotganini va signallarni ko'radi", "rt", r"rt|rt:(g|a|h|al|p):\d+|rt:e"),
}
SETS = {"ev": ("⚔️ Voqealar", ("war", "inv", "raid", "uch", "night", "x2", "fest", "cz")), "ad": ("📢 Reklama", ("quiz", "ask", "promo", "news", "mail")),
        "tr": ("🧹 Tartib", ("ban", "mod", "view")), "all": ("🌟 Hammasi", tuple(ROLES))}         # bir bosishda beriladigan to'plamlar
PLAIN = {"ask", "view", "stats", "live"}         # faqat ko'rish yoki savol yozish: ruxsat so'rashga hojat yo'q
SELF, ASKS = 1, 2           # vazifani o'zi bajaradi; bosh admindan ruxsat so'rab bajaradi
ADMIN_DATA = re.compile(r"(adm($|[_:!])|ap:|vok:|vno:|pmdel:|mottodel:|allydel:|rt($|[:!])|st_ban($|[:!]))")        # admin tugmalari
_KEYS = {k: re.compile(r.keys) for k, r in ROLES.items()}
STAFF: dict[int, dict] = {}         # yordamchi -> {vazifa: SELF yoki ASKS}


async def load():
    STAFF.clear()
    for uid, have in json.loads(await db.get_setting("staff") or "{}").items():
        have = have if isinstance(have, dict) else dict.fromkeys(have, SELF)            # oldin ro'yxat edi: hammasini o'zi bajarardi
        STAFF[int(uid)] = {r: have[r] for r in ROLES if r in have}
    if not await db.get_setting("staff_promo"):       # promokod vazifasi qo'shilganda quiz yordamchilariga bir marta o'zi beriladi
        await db.set_setting("staff_promo", 1)
        for uid, have in list(STAFF.items()):
            if "quiz" in have:
                await put(uid, {"promo": SELF} | have)


async def put(uid, have):
    """Vazifalarini belgilaydi (bo'sh — yordamchilikdan olinadi). have: {vazifa: SELF/ASKS} yoki vazifalar ro'yxati."""
    have = have if isinstance(have, dict) else dict.fromkeys(have, SELF)
    if have:
        STAFF[uid] = {r: have[r] for r in ROLES if r in have}
    else:
        STAFF.pop(uid, None)
    await db.set_setting("staff", json.dumps(STAFF))


def can(uid, role) -> bool:
    return uid in ADMIN_IDS or role in STAFF.get(uid, ())


def mode(uid, data):
    """Shu tugmani bosa oladimi: SELF, ASKS yoki None. Bir nechta vazifasiga kirsa, erkinrog'i olinadi."""
    if uid in ADMIN_IDS:
        return SELF
    data = data.rstrip("!")
    have = STAFF.get(uid)
    return SELF if have and data == "adm" else min((m for r, m in (have or {}).items() if _KEYS[r].fullmatch(data)), default=None)


def crew(role) -> list:
    """Bosh adminlar va shu vazifadagi yordamchilar: shu ishga tegishli xabar ularga boradi."""
    return [*ADMIN_IDS, *(u for u, have in STAFF.items() if role in have and u not in ADMIN_IDS)]


def names(uid) -> str:
    return ", ".join(r.name + (" 🙋" if STAFF[uid][k] == ASKS else "") for k, r in ROLES.items() if k in STAFF.get(uid, ()))


async def tell_owners(bot, uid, text, markup=None):
    """Yordamchi ish qilsa, bosh adminga xabar boradi."""
    from . import game
    if uid in ADMIN_IDS:
        return
    p = await game.get_player(uid)
    for a in ADMIN_IDS:
        await game.notify(bot, a, f"👮 <b>{game.esc(p['name'] if p else uid)}</b> (yordamchi admin): {text}", *([markup] if markup else []))


# ------------------------------------------------------------------ tekshiruvlar
class Can(BaseFilter):
    """Bosh admin yoki shu vazifa berilgan yordamchi."""

    def __init__(self, role):
        self.role = role

    async def __call__(self, event) -> bool:
        return bool(event.from_user) and can(event.from_user.id, self.role)


class Allowed(BaseFilter):
    """Admin bo'limlarining eshigi: bosh adminga hammasi ochiq, yordamchiga faqat vazifasidagi tugmalar va yozma bosqichlar. Buyruqlar faqat bosh adminda."""

    async def __call__(self, event, raw_state=None) -> bool:
        if not event.from_user:
            return False
        uid = event.from_user.id
        if uid in ADMIN_IDS:
            return True
        if isinstance(event, CallbackQuery):
            return mode(uid, event.data or "") is not None
        return not (getattr(event, "text", None) or "").startswith("/") and any(raw_state == f"Admin:{x}" for r in STAFF.get(uid, ()) for x in ROLES[r].typed)


class IsHelper(BaseFilter):
    """Bosh admin bo'lmagan yordamchi."""

    async def __call__(self, event) -> bool:
        return bool(event.from_user) and event.from_user.id in STAFF and event.from_user.id not in ADMIN_IDS


def trim(uid, markup):
    """Yordamchiga faqat o'zi bosa oladigan admin tugmalari ko'rinadi."""
    if uid not in STAFF or uid in ADMIN_IDS or not isinstance(markup, InlineKeyboardMarkup):
        return markup
    rows = []
    for row in markup.inline_keyboard:
        left = [b for b in row if not b.callback_data or not ADMIN_DATA.match(b.callback_data) or mode(uid, b.callback_data)]
        if len(left) == len(row) or any(b.callback_data != "noop" for b in left):
            rows.append(left)
    return InlineKeyboardMarkup(inline_keyboard=rows)


class TrimMiddleware(BaseRequestMiddleware):
    async def __call__(self, make_request, bot, method):
        uid, markup = getattr(method, "chat_id", None), getattr(method, "reply_markup", None)
        if markup and uid in STAFF and (new := trim(uid, markup)) != markup:
            method = method.model_copy(update={"reply_markup": new})
        return await make_request(bot, method)
