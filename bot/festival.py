"""🏮 Kunlik festivallar: kuniga 3 marta kanalda e'lon (guruhga chiqmaydi), tugma orqali kichik sovg'a."""
import random

from . import db
from .data import *  # noqa: F401,F403
from .progress import claim, day_key, local, reward, track

FUN = {
    "m": ["Yangi pishgan taiyaki yedingiz, sotuvchi buva sizga qo'shib ham berdi.", "Bozorda aravani itarishga yordam berdingiz — rahmat aytishdi.",
          "Tonggi do'mbira ovoziga jo'r bo'ldingiz, olomon qarsak chaldi.", "Lotereyadan kichik yutuq chiqdi!"],
    "d": ["Ramen yeyish musobaqasida 3-o'rinni oldingiz.", "Takoyaki pishirishda yordam berib, haqini oldingiz.",
          "Oshpaz bilan bahslashib yutdingiz — tushlik bepul!", "Ko'cha sehrgari yutug'ini siz bilan bo'lishdi."],
    "e": ["Qog'oz fonar uchirdingiz — osmon olov rangga kirdi.", "Mushakbozlikni eng zo'r joydan tomosha qildingiz.",
          "Oltin baliq tutish o'yinida sovrin yutdingiz.", "Taiko barabanini shunday chaldingizki, butun ko'cha raqsga tushdi."],
}


def current(ts=None):
    """Hozir ketayotgan festival kaliti yoki None."""
    h = local(ts).hour
    return next((k for k, (_, a, b) in FESTIVALS.items() if a <= h < b), None)


async def enabled() -> bool:
    return await db.get_setting("fest_on", "1") == "1"


async def active():
    return current() if await enabled() else None


def schedule() -> str:
    return "\n".join(f"{t}: {a}:00–{b}:00" for t, a, b in FESTIVALS.values())


async def joined(uid, slot) -> bool:
    return bool(await db.val("SELECT 1 FROM claims WHERE user_id=? AND key=?", uid, f"d:{day_key()}:fest:{slot}"))


@db.tagged("fest")
@db.whole
async def join(uid) -> str:
    slot = await active()
    if not slot:
        return "🏮 Hozir festival yo'q. Har kuni:\n\n" + schedule()
    title, _, end = FESTIVALS[slot]
    if not await claim(uid, f"d:{day_key()}:fest:{slot}"):
        return f"<b>{title}</b>\n\nSiz bu festivalda bo'ldingiz. Keyingisida ko'rishamiz!\n\n{schedule()}"
    y, f = random.randint(*FEST_YUAN), random.randint(*FEST_FOOD)
    await reward(uid, y, f, FEST_XP)
    await track(uid, "festival")
    return (f"<b>{title}</b>\n\n{random.choice(FUN[slot])}\n\n🎁 +{y} ¥, +{f} 🍙, +{FEST_XP} obro'\n"
            f"⏳ Festival {end}:00 gacha davom etadi — do'stlaringizni ham chaqiring!")


async def link(bot, payload) -> str:
    return f"https://t.me/{(await bot.me()).username}?start={payload}"


async def announce(bot, slot):
    from . import news
    from .ui import kb
    title, _, end = FESTIVALS[slot]
    text = (f"<b>{title.upper()} BOSHLANDI!</b>\n\n" + {
        "m": "Bozor ko'chasida pishiriq hidi, do'mbira ovozi... Kunni festival bilan boshlang!",
        "d": "Tushlik vaqti! Ko'chalarda ramen, takoyaki va kulgi. Bir kosa sizniki.",
        "e": "Tokio osmoni fonarlarga to'ldi. Bugun kechqurun hamma do'st, hamma ko'chada!"}[slot]
        + f"\n\n🎁 Qatnashganlarga yuan, oziq va obro'.\n⏳ {end}:00 gacha")
    await news.post(bot, text, kb([[("🏮 Qatnashish", await link(bot, "fest"))]]))


@db.whole
async def tick(bot):
    slot = await active()
    if slot and await db.get_setting("fest_told") != f"{day_key()}:{slot}":
        await db.set_setting("fest_told", f"{day_key()}:{slot}")
        await announce(bot, slot)
