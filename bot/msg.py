"""Xabar yuborish: navbat, Telegram limitlari va ommaviy tarqatish."""
import asyncio
import html
import json
import logging
import re
import time
from contextlib import contextmanager, suppress
from contextvars import ContextVar

from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramNetworkError, TelegramRetryAfter, TelegramServerError
from aiogram.types import InlineKeyboardMarkup

from . import db

log = logging.getLogger(__name__)
BOT = None          # ishga tushganda o'rnatiladi
LIMIT = 4000        # bitta xabar uzunligi (Telegramning chegarasi — 4096)
TRIES = 4           # xabarni yuborishga urinishlar
NET_TRIES = 22      # internet uzilgan bo'lsa: qaytguncha 10 daqiqacha kutiladi
SHAKY = TelegramRetryAfter, TelegramNetworkError, TelegramServerError       # o'tkinchi xatolar: birozdan keyin o'zi tuzaladi
STALE_SEC = 3 * 3600        # bot shundan uzoq o'chib yotgan bo'lsa, ketmay qolgan xabarlar eskirgan hisoblanadi
_queues: list[asyncio.Queue] = []       # oxirgisi — kanal va guruh uchun
_done: list[int] = []       # yetib borgan, lekin hali outbox jadvalidan o'chirilmagan xabarlar
_last_group = 0.0

# ------------------------------------------------------------------ bosqin xabarlari: bekor qilinsa, hammasi o'chiriladi
ABOUT: ContextVar = ContextVar("about", default=0)      # hozir qaysi bosqin haqida yozilyapti (0 — bosqinga aloqasi yo'q)
KEEP_SEC = 47 * 3600        # Telegram bot xabarini 48 soatgacha o'chirishga ruxsat beradi
SENT: list = []             # hali bazaga yozilmagan: (bosqin, chat, xabar raqami, vaqti)
GONE: set = set()           # bekor qilingan bosqinlar: navbatda qolgan xabarlari ham ketmaydi


@contextmanager
def about(iid):
    """Shu blok ichida yuborilgan xabarlar shu bosqinga tegishli deb eslab qolinadi."""
    token = ABOUT.set(iid)
    try:
        yield
    finally:
        ABOUT.reset(token)


async def sent(bot, chat, m):
    """Yuborilgan xabarni bosqinga bog'lab qo'yadi. Yuborilayotganda bosqin bekor bo'lgan bo'lsa, darrov o'chiradi."""
    iid, mid = ABOUT.get(), getattr(m, "message_id", 0)
    if iid in GONE and mid:
        with suppress(Exception):
            await bot.delete_message(chat, mid)
    elif iid and mid:
        SENT.append((iid, str(chat), mid, int(time.time())))


async def store():
    """Yig'ilgan xabar raqamlarini bazaga yozadi (bot qayta yonsa ham o'chirib bo'lsin)."""
    if not SENT:
        return
    async with db.hold():
        rows = SENT[:]
        await db.many("INSERT INTO inv_msgs(inv_id, chat, mid, at) VALUES(?,?,?,?)", rows)
        await db.after(SENT.__delitem__, slice(len(rows)))


async def erase(bot, iid):
    """Bosqin haqidagi hamma xabarni guruh, kanal va shaxsiy chatlardan o'chiradi."""
    await db.after(GONE.add, iid)
    await db.run("DELETE FROM outbox WHERE inv_id=?", iid)
    await store()

    async def job(chat, attempt):
        rows = await db.all("SELECT mid FROM inv_msgs WHERE inv_id=? AND chat=? AND at>? ORDER BY mid", iid, str(chat), int(time.time()) - KEEP_SEC)
        for i in range(0, len(rows), 100):
            ids = [r["mid"] for r in rows[i:i + 100]]

            async def call():
                try:
                    await bot.delete_messages(chat, ids)
                except (TelegramBadRequest, TelegramForbiddenError) as e:
                    log.info("bosqin xabarlari o'chmadi (%s): %s", chat, e)
            await attempt(call)
        await db.run("DELETE FROM inv_msgs WHERE inv_id=? AND chat=?", iid, str(chat))
    for r in await db.all("SELECT DISTINCT chat FROM inv_msgs WHERE inv_id=?", iid):
        await notify(bot, int(r["chat"]) if r["chat"].lstrip("-").isdigit() else r["chat"], job)


class SaveMiddleware(BaseRequestMiddleware):
    """Telegramga so'rov ketishidan oldin shu ishning yozuvlari saqlanadi: javob kelguncha bazani band qilib turmaydi."""

    async def __call__(self, make_request, bot, method):
        await db.release()
        return await make_request(bot, method)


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
    async def call():
        await sent(bot, uid, await bot.send_message(uid, text, reply_markup=markup, disable_notification=quiet or None))
    return await _try(bot, uid, call)


async def insist(call, tries=0):
    """So'rovga Telegram javobini qaytaradi. Telegram kuttirsa yoki internet uzilib qolsa, kutib qayta urinadi (tries — ko'pi bilan necha marta).
    Boshqa xato, masalan, odam botni bloklagani o'z holicha chiqadi."""
    i = 0
    while True:
        i, most = i + 1, TRIES
        try:
            return await call()
        except TelegramRetryAfter as e:
            err, wait = e, e.retry_after + 0.5
        except TelegramNetworkError as e:
            err, wait, most = e, min(3 ** i, 30), NET_TRIES
        except TelegramServerError as e:
            err, wait = e, 3 ** i           # 3, 9, 27 soniya
        if i >= (tries or most):
            raise err
        await asyncio.sleep(wait)


async def _try(bot, uid, call) -> bool:
    """Bitta xabar: yetib bordimi."""
    try:
        await insist(call)
        return True
    except SHAKY as e:
        log.warning("xabar yetib bormadi: Telegram javob bermadi (%s)", e)
    except Exception as e:  # foydalanuvchi botni bloklagan bo'lishi mumkin
        log.info("notify %s failed: %s", uid, e)
        from . import chats
        for k in chats.KINDS:
            if str(uid) == str(chats.CHATS[k]["id"]):
                await chats.report_post(bot, k, e)
    return False


async def _send(bot, uid, text, markup, quiet=False, file="", fade=None):
    if ABOUT.get() in GONE:     # navbatda turganda bosqin bekor bo'ldi
        return
    if callable(text):          # tayyor pochta: rasm, fayl, albom... (handlers/mail.py)
        await text(uid, lambda call: _try(bot, uid, call))
        return
    from . import chats, kisaki
    *more, last = parts(text)
    if str(uid) == str(chats.CHATS["channel"]["id"]):
        last = chats.sign(last)
    if file:
        send = bot.send_photo if file.startswith("photo:") else bot.send_document
        await _try(bot, uid, lambda: send(uid, file.removeprefix("photo:"), caption=last, reply_markup=markup))
        return
    if fade:
        async def secret():
            m = await bot.send_message(uid, last, reply_markup=markup, protect_content=True)
            if fade[0]:
                await kisaki.fade(uid, m.message_id, *fade)
        await _try(bot, uid, secret)
        return
    for x in more:
        if not await _post(bot, uid, x, None, quiet):
            return
    await _post(bot, uid, last, markup, quiet)


async def _worker(q: asyncio.Queue, pause: float):
    while True:
        oid, iid, job = await q.get()
        try:
            with about(iid):
                await _send(*job)
            _done.append(oid)
            await asyncio.sleep(pause)
        except Exception:
            log.exception("worker")
            _done.append(oid)
        finally:
            q.task_done()


def start_workers(n: int = 4):
    """Xabarlar fonda yuboriladi — 100 ta jang bir vaqtda tugasa ham o'yin to'xtab qolmaydi.
    Kanal va guruh alohida navbatda: u yerda Telegram kuttirsa, o'yinchilarning xabari kechikmaydi."""
    _queues.extend(asyncio.Queue() for _ in range(n + 1))
    # 4 ishchi × ~6/s ≈ Telegram'ning 30/s chegarasidan past
    return [asyncio.create_task(_worker(q, 0.15)) for q in _queues[:-1]] + [asyncio.create_task(_worker(_queues[-1], 1)), asyncio.create_task(_story_worker())]


async def notify(bot, uid, text, markup=None, quiet=False, file="", fade=None):
    """Xabarni navbatga qo'yadi. Navbat bazada (outbox) ham turadi: xabar o'zi aytayotgan ish bilan birga saqlanadi, bot o'chib qolsa, keyingi
    yonganda ketadi. Yaxlit amal ichida (db.hold) yozilgani amal saqlangandan keyingina yo'lga chiqadi.
    quiet — ovozsiz; file — fayl (file_id, rasm bo'lsa oldida «photo:»), text uning izohi; fade=(soniya, taklifmi) — maxfiy: uzatib bo'lmaydi va o'zi o'chadi (0 — qoladi)."""
    iid, oid = ABOUT.get(), 0
    if not callable(text):
        more = {"mk": markup.model_dump(exclude_none=True) if markup else None, "quiet": quiet, "file": file, "fade": fade}
        oid = await db.run("INSERT INTO outbox(chat, text, more, inv_id, at) VALUES(?,?,?,?,?)", str(uid), text,
                           json.dumps({k: v for k, v in more.items() if v}, ensure_ascii=False), iid, int(time.time()))
    await db.after(_put, oid, iid, (bot, uid, text, markup, quiet, file, fade))


async def _put(oid, iid, job):
    if _queues:      # bitta odamga xabarlar tartibi saqlanadi
        n, uid = len(_queues) - 1, job[1]
        _queues[uid % n if n and isinstance(uid, int) and uid > 0 else -1].put_nowait((oid, iid, job))
        return
    with about(iid):
        await _send(*job)
    _done.append(oid)
    await settle()


async def settle():
    """Yetib borgan xabarlarni navbat jadvalidan o'chiradi."""
    if not _done:
        return
    async with db.hold():
        ids = _done[:]
        await db.run("DELETE FROM outbox WHERE id IN (SELECT value FROM json_each(?))", json.dumps(ids))
        await db.after(_done.__delitem__, slice(len(ids)))


async def resume(bot):
    """Bot o'chib qolganda navbatda qolgan xabarlar yo'liga davom etadi."""
    await db.run("DELETE FROM outbox WHERE at<? AND more NOT LIKE '%\"vok:%'", int(time.time()) - STALE_SEC)      # to'lov cheki eskirmaydi
    for r in await db.all("SELECT * FROM outbox WHERE chat!='' ORDER BY id"):
        d, chat = json.loads(r["more"]), r["chat"]
        mk = InlineKeyboardMarkup.model_validate(d["mk"]) if d.get("mk") else None
        await _put(r["id"], r["inv_id"], (bot, int(chat) if chat.lstrip("-").isdigit() else chat, r["text"], mk, d.get("quiet", False), d.get("file", ""), d.get("fade")))


async def drain(sec):
    """Bot o'chayotganda: navbatdagi xabarlarga ko'pi bilan sec soniya beriladi, ulgurmagani bazada qoladi."""
    with suppress(asyncio.TimeoutError):
        await asyncio.wait_for(asyncio.gather(*(q.join() for q in _queues)), sec)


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


async def war_post(bot, story):
    """Jang hikoyasi guruhga to'liq chiqadi (birortasi ham tushib qolmaydi). Kanalga chiqmaydi."""
    from .chats import CHATS
    if CHATS["group"]["id"]:
        await db.run("INSERT INTO outbox(chat, text, more, inv_id, at) VALUES('',?,'{}',0,?)", story, int(time.time()))
        if not _queues:
            await db.after(flush_stories, bot)


async def flush_stories(bot):
    """Yig'ilgan hikoyalarni sig'ganicha bitta xabarda yuboradi (Telegram: guruhga minutiga 20 xabar)."""
    from .chats import CHATS
    if not await db.val("SELECT 1 FROM outbox WHERE chat='' LIMIT 1"):
        return
    async with db.hold():
        rows = await db.all("SELECT id, text FROM outbox WHERE chat='' ORDER BY id LIMIT 40")
        if not rows:
            return
        n, text = 1, rows[0]["text"]
        while n < len(rows) and size(text + SEP + rows[n]["text"]) <= LIMIT:
            text += SEP + rows[n]["text"]
            n += 1
        await db.run("DELETE FROM outbox WHERE chat='' AND id<=?", rows[n - 1]["id"])
        if CHATS["group"]["id"]:
            await notify(bot, CHATS["group"]["id"], text)


async def _story_worker():
    while True:
        await asyncio.sleep(4)
        try:
            await settle()
            await flush_stories(BOT)
        except Exception:
            log.exception("stories")


@db.whole
async def broadcast(bot, text, markup=None, file="") -> int:
    users = await db.all("SELECT user_id FROM players WHERE banned=0")
    for u in users:
        await notify(bot, u["user_id"], text, markup, file=file)
    return len(users)
