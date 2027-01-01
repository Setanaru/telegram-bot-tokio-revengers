"""👮 Yordamchi adminlar: bosh admin (ADMIN_IDS) har biriga alohida vazifa beradi. Pul, to'lov, baza va sozlamalar faqat bosh adminda."""
import json

from aiogram.filters import BaseFilter

from . import db
from .config import ADMIN_IDS

ROLES = {       # kalit: (tugmadagi nomi, nima qila oladi)
    "quiz": ("🧠 Quiz", "rasmiy guruhda quiz boshlaydi, to'xtatadi va mavzusini tanlaydi"),
    "promo": ("🎟 Promokod", "promokod ochadi va kanalga e'lon qiladi (miqdori cheklangan)"),
    "ban": ("🚫 Bloklash", "o'yinchini bloklaydi, blokdan chiqaradi va bitta qurilmadagi akkauntlarni tekshiradi"),
    "inv": ("🚨 Bosqin", "bosqin tuzadi, boshlaydi va yo'ldagisini bekor qiladi"),
}
STAFF: dict[int, set] = {}


async def load():
    STAFF.clear()
    STAFF.update({int(u): set(r) & set(ROLES) for u, r in json.loads(await db.get_setting("staff") or "{}").items()})
    if not await db.get_setting("staff_promo"):       # promokod vazifasi qo'shilganda quiz yordamchilariga bir marta o'zi beriladi
        await db.set_setting("staff_promo", 1)
        for uid, roles in list(STAFF.items()):
            if "quiz" in roles:
                await put(uid, roles | {"promo"})


async def put(uid, roles):
    """Vazifalarini belgilaydi (bo'sh — yordamchilikdan olinadi)."""
    if roles:
        STAFF[uid] = set(roles)
    else:
        STAFF.pop(uid, None)
    await db.set_setting("staff", json.dumps({u: sorted(r) for u, r in STAFF.items()}))


def can(uid, role) -> bool:
    return uid in ADMIN_IDS or role in STAFF.get(uid, ())


def names(uid) -> str:
    return ", ".join(ROLES[r][0] for r in ROLES if r in STAFF.get(uid, ()))


async def tell_owners(bot, uid, text, markup=None):
    """Yordamchi ish qilsa, bosh adminga xabar boradi."""
    from . import game
    if uid in ADMIN_IDS:
        return
    p = await game.get_player(uid)
    for a in ADMIN_IDS:
        await game.notify(bot, a, f"👮 <b>{game.esc(p['name'] if p else uid)}</b> (yordamchi admin): {text}", *([markup] if markup else []))


class Can(BaseFilter):
    """Bosh admin yoki shu vazifa berilgan yordamchi."""

    def __init__(self, role):
        self.role = role

    async def __call__(self, event) -> bool:
        return bool(event.from_user) and can(event.from_user.id, self.role)


class IsHelper(BaseFilter):
    """Bosh admin bo'lmagan yordamchi."""

    async def __call__(self, event) -> bool:
        return bool(event.from_user) and event.from_user.id in STAFF and event.from_user.id not in ADMIN_IDS
