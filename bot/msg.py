"""Xabar yuborish: navbat, Telegram limitlari va ommaviy tarqatish."""
import asyncio
import html
import logging
import re

from aiogram.exceptions import TelegramNetworkError, TelegramRetryAfter, TelegramServerError

from . import db

log = logging.getLogger(__name__)
BOT = None          # ishga tushganda o'rnatiladi
LIMIT = 4000        # bitta xabar uzunligi (Telegramning chegarasi — 4096)
TRIES = 4           # xabarni yuborishga urinishlar
_queues: list[asyncio.Queue] = []       # oxirgisi — kanal va guruh uchun
_last_group = 0.0


def size(text) -> int:
    """Telegram sanaydigan uzunlik: teglar kirmaydi, ko'p emojilar ikkita belgi bo'lib hisoblanadi."""
    return len(html.unescape(re.sub(r"<[^>]+>", "", text)).encode("utf-16-le")) // 2


def parts(text) -> list[str]:
    """Bitta xabarga sig'maydigan matnni satrlari bo'yicha bo'laklarga ajratadi."""
    if size(text) <= LIMIT:
        return [text]
    out, n = [[]], 0
    for line in text.split("\n"):
        k = size(line) + 1
        if out[-1] and n + k > LIMIT:
            out.append([])
            n = 0
        out[-1].append(line)
        n += k
    return [x for x in ("\n".join(p).strip("\n") for p in out) if x]


async def _post(bot, uid, text, markup, quiet=False) -> bool:
    return await _try(bot, uid, lambda: bot.send_message(uid, text, reply_markup=markup, disable_notification=quiet or None))


async def _try(bot, uid, call) -> bool:
    """Bitta xabar. Telegram kuttirsa yoki internet uzilib qolsa, kutib qayta urinadi."""
    for i in range(1, TRIES + 1):
        try:
            await call()
            return True
        except TelegramRetryAfter as e:
            wait = e.retry_after + 0.5
        except (TelegramNetworkError, TelegramServerError):
            wait = 3 ** i           # 3, 9, 27 soniya
        except Exception as e:  # foydalanuvchi botni bloklagan bo'lishi mumkin
            log.info("notify %s failed: %s", uid, e)
            from . import chats
            for k in chats.KINDS:
                if str(uid) == str(chats.CHATS[k]["id"]):
                    await chats.report_post(bot, k, e)
            return False
        if i < TRIES:
            await asyncio.sleep(wait)
    log.warning("xabar yetib bormadi: Telegram %s marta javob bermadi", TRIES)
    return False


async def _send(bot, uid, text, markup, quiet=False):
    if callable(text):          # tayyor pochta: rasm, fayl, albom... (handlers/mail.py)
        await text(uid, lambda call: _try(bot, uid, call))
        return
    from . import chats
    *more, last = parts(text)
    if str(uid) == str(chats.CHATS["channel"]["id"]):
        last = chats.sign(last)
    for x in more:
        if not await _post(bot, uid, x, None, quiet):
            return
    await _post(bot, uid, last, markup, quiet)


async def _worker(q: asyncio.Queue, pause: float):
    while True:
        bot, uid, text, markup, quiet = await q.get()
        try:
            await _send(bot, uid, text, markup, quiet)
            await asyncio.sleep(pause)
        except Exception:
            log.exception("worker")
        finally:
            q.task_done()


def start_workers(n: int = 4):
    """Xabarlar fonda yuboriladi — 100 ta jang bir vaqtda tugasa ham o'yin to'xtab qolmaydi.
    Kanal va guruh alohida navbatda: u yerda Telegram kuttirsa, o'yinchilarning xabari kechikmaydi."""
    _queues.extend(asyncio.Queue() for _ in range(n + 1))
    # 4 ishchi × ~6/s ≈ Telegram'ning 30/s chegarasidan past
    return [asyncio.create_task(_worker(q, 0.15)) for q in _queues[:-1]] + [asyncio.create_task(_worker(_queues[-1], 1)), asyncio.create_task(_story_worker())]


async def notify(bot, uid, text, markup=None, quiet=False):
    """quiet — ovozsiz bildirishnoma."""
    if _queues:      # bitta odamga xabarlar tartibi saqlanadi
        n = len(_queues) - 1
        _queues[uid % n if n and isinstance(uid, int) and uid > 0 else -1].put_nowait((bot, uid, text, markup, quiet))
    else:
        await _send(bot, uid, text, markup, quiet)


async def info(bot, uid, text, markup=None):
    """Ikkinchi darajali xabar: o'yinchi sozlamada o'chirib qo'yishi mumkin."""
    if not await db.val("SELECT mute FROM players WHERE user_id=?", uid):
        await notify(bot, uid, text, markup)


async def group_post(bot, text, minor=False, kind="news", channel=True, markup=None, quiet=False):
    """Guruhga va kanalga xabar. Mayda xabar (minor) guruhda minutiga bittadan oshmaydi, kanalga esa
    kind bo'limida jamlanma bo'lib chiqadi (kind=None yoki "war" — oddiy janglar — faqat guruhda)."""
    from . import news
    from .chats import CHATS
    global _last_group
    if minor and kind and kind != "war":
        await news.record(kind, text)
    elif not minor and channel:
        await news.post(bot, text, markup, quiet)
    group = CHATS["group"]["id"]
    if not group:
        return
    t = asyncio.get_running_loop().time()
    if minor and t - _last_group < 60:
        return
    _last_group = t
    await notify(bot, group, text, markup, quiet)


# ------------------------------------------------------------------ jang hikoyalari
SEP = "\n\n➖➖➖➖➖➖➖➖\n\n"
_stories: list[str] = []


async def war_post(bot, story):
    """Jang hikoyasi guruhga to'liq chiqadi (birortasi ham tushib qolmaydi). Kanalga chiqmaydi."""
    from .chats import CHATS
    if CHATS["group"]["id"]:
        _stories.append(story)
        if not _queues:
            await flush_stories(bot)


async def flush_stories(bot):
    """Yig'ilgan hikoyalarni sig'ganicha bitta xabarda yuboradi (Telegram: guruhga minutiga 20 xabar)."""
    from .chats import CHATS
    if not _stories:
        return
    text = _stories.pop(0)
    while _stories and size(text + SEP + _stories[0]) <= LIMIT:
        text += SEP + _stories.pop(0)
    await notify(bot, CHATS["group"]["id"], text)


async def _story_worker():
    while True:
        await asyncio.sleep(4)
        try:
            await flush_stories(BOT)
        except Exception:
            log.exception("stories")


async def broadcast(bot, text, markup=None) -> int:
    users = await db.all("SELECT user_id FROM players WHERE banned=0")
    for u in users:
        await notify(bot, u["user_id"], text, markup)
        if not _queues:
            await asyncio.sleep(0.05)
    return len(users)
