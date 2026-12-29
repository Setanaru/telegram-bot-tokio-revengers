"""🔵 Bosilgan inline tugma bir lahza ko'k bo'ladi, sahifa yangilangach yana o'z holiga qaytadi.

Ko'k rang handler bilan bir vaqtda yuboriladi, sahifaning o'z tahriri esa uni kutadi: eski tugmalar yangi sahifa ustiga chiqib qolmaydi.
Bu faqat bezak: yuklama oshsa, Telegram cheklasa yoki tugmalar eskirgan bo'lsa, jimgina o'tkazib yuboriladi."""
import asyncio
import logging
import re
import time
from collections import OrderedDict, deque
from contextlib import suppress

from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.exceptions import TelegramNetworkError, TelegramRetryAfter
from aiogram.methods import DeleteMessage, EditMessageCaption, EditMessageMedia, EditMessageReplyMarkup, EditMessageText
from aiogram.types import InlineKeyboardMarkup

from . import db
from .ui import tone

log = logging.getLogger(__name__)
PER_SEC = 10            # butun botda soniyasiga ko'pi bilan shuncha effekt
USER_GAP = 0.4          # bitta odam ketma-ket tez bossa, har biriga emas
TIMEOUT = 3
KEEP = 3000
EDITS = (EditMessageText, EditMessageCaption, EditMessageMedia, EditMessageReplyMarkup)

enabled = True
_last: OrderedDict = OrderedDict()      # (chat, xabar) -> xabardagi oxirgi tugmalar
_busy: dict = {}                        # (chat, xabar) -> ko'k rang yuborilayotgan vazifa
_touched: dict = {}                     # effekt davomida sahifa yangilandimi
_times: deque = deque(maxlen=PER_SEC)
_user: dict = {}
_off_until = 0.0


async def load():
    global enabled
    enabled = await db.get_setting("btn_flash", "1") != "0"


async def toggle() -> bool:
    global enabled, _off_until
    enabled, _off_until = not enabled, 0.0
    await db.set_setting("btn_flash", "1" if enabled else "0")
    return enabled


def _sig(markup):
    """Tugmalar bir xilmi: emoji va belgilarsiz, chunki Telegram ularni biroz o'zgartirib qaytarishi mumkin."""
    return [[(re.sub(r"\W", "", b.text), b.callback_data) for b in row] for row in markup.inline_keyboard] if markup else []


def _clean(markup):
    return InlineKeyboardMarkup(inline_keyboard=[[b.model_copy(update={"style": tone(b.text, b.callback_data or "")}) if b.style == "primary" else b for b in row]
                                                 for row in markup.inline_keyboard])


def _blue(markup, data):
    """Bosilgan tugmasi ko'k nusxa (None — bunday tugma yo'q)."""
    rows, found = [], False
    for row in markup.inline_keyboard:
        out = []
        for b in row:
            if not found and b.callback_data == data:
                found, b = True, b.model_copy(update={"style": "primary"})
            out.append(b)
        rows.append(out)
    return InlineKeyboardMarkup(inline_keyboard=rows) if found else None


class FlashMiddleware(BaseRequestMiddleware):
    """Tahrirlarni kuzatadi: ko'k rang yetib bormaguncha sahifaning o'z tahririni ushlab turadi."""

    async def __call__(self, make_request, bot, method):
        if not isinstance(method, EDITS + (DeleteMessage,)):
            return await make_request(bot, method)
        key = (method.chat_id, method.message_id)
        task = _busy.get(key)
        if task and task is asyncio.current_task():         # ko'k rangning o'zi
            return await make_request(bot, method)
        if task:
            await asyncio.wait({task})
        res = await make_request(bot, method)
        if key in _touched:
            _touched[key] = True
        if isinstance(method, DeleteMessage):
            _last.pop(key, None)
        else:
            _last[key] = method.reply_markup
            _last.move_to_end(key)
            while len(_last) > KEEP:
                _last.popitem(last=False)
        return res


async def _paint(bot, key, markup):
    global _off_until
    try:
        await bot(EditMessageReplyMarkup(chat_id=key[0], message_id=key[1], reply_markup=markup), request_timeout=TIMEOUT)
        return True
    except TelegramRetryAfter as e:
        _off_until = time.monotonic() + e.retry_after + 60
    except (TelegramNetworkError, asyncio.TimeoutError):
        _off_until = time.monotonic() + 30
    except Exception as e:
        log.debug("tugma effekti chiqmadi: %s", e)
    return False


def _plan(cb):
    """(kalit, asl tugmalar, ko'k tugmalar) yoki None — hozir effektsiz."""
    msg, ts = cb.message, time.monotonic()
    markup = getattr(msg, "reply_markup", None)
    if not enabled or not markup or not cb.data or cb.data == "noop" or ts < _off_until:
        return None
    if len(_times) == PER_SEC and ts - _times[0] < 1 or ts - _user.get(cb.from_user.id, -9) < USER_GAP:
        return None
    key = (msg.chat.id, msg.message_id)
    if key in _busy or key in _touched:
        return None
    base = _clean(markup)
    if key in _last:
        if _sig(_last[key]) != _sig(base):      # sahifa allaqachon almashgan, bosish eskisidan
            return None
        base = _last[key]
    blue = _blue(base, cb.data)
    if not blue:
        return None
    if len(_user) > KEEP:
        _user.clear()
    _times.append(ts)
    _user[cb.from_user.id] = ts
    return key, base, blue


async def around(cb, bot, run):
    """Bosishni bajaradi, shu vaqtda tugmani ko'k qilib turadi."""
    plan = _plan(cb)
    if not plan:
        return await run()
    key, base, blue = plan
    _touched[key] = False
    task = _busy[key] = asyncio.create_task(_paint(bot, key, blue))
    try:
        return await run()
    finally:
        with suppress(Exception):
            await asyncio.wait({task})
        _busy.pop(key, None)
        # sahifa o'zgarmagan bo'lsa (masalan, faqat ogohlantirish chiqqan), rangini o'zimiz qaytaramiz
        if not _touched.pop(key, True) and task.result() and not await _paint(bot, key, base):
            _user[cb.from_user.id] = time.monotonic() + 1
            asyncio.get_running_loop().call_later(2, lambda: _later.add(asyncio.create_task(_again(bot, key, base))))


_later: set = set()


async def _again(bot, key, base):
    """Qaytarish birinchi urinishda o'tmasa, yana bir marta (sahifa shu orada yangilanmagan bo'lsa)."""
    if key not in _busy and (key not in _last or _last[key] is base):
        await _paint(bot, key, base)
    _later.discard(asyncio.current_task())
