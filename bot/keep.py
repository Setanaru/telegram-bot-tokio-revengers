"""Tugallanmagan ishlar: javob kutilayotgan savol (chek, narx, ism...), boshlangan poyga, ko'cha voqeasi. Bot qayta yonsa ham davom etadi."""
import json

from aiogram.fsm.state import State
from aiogram.fsm.storage.base import BaseStorage

from . import db


async def get(uid, kind):
    data = await db.val("SELECT data FROM keep WHERE user_id=? AND kind=?", uid, kind)
    return json.loads(data) if data else None


async def put(uid, kind, data):
    """data=None — ish tugadi, yozuv o'chiriladi."""
    if data is None:
        await db.run("DELETE FROM keep WHERE user_id=? AND kind=?", uid, kind)
    else:
        await db.run("INSERT OR REPLACE INTO keep(user_id, kind, data) VALUES(?,?,?)", uid, kind, json.dumps(data, ensure_ascii=False))


class Storage(BaseStorage):
    """aiogram holatlari bazada turadi. Bosish bekor bo'lsa (xato), holat ham joyiga qaytadi: odam shu yerdan qayta urinadi.
    Bot faqat shaxsiy chatda savol beradi, guruhda holat yo'q."""

    async def set_state(self, key, state=None):
        if key.chat_id == key.user_id and state != await self.get_state(key):
            await put(key.user_id, "state", state.state if isinstance(state, State) else state)

    async def get_state(self, key):
        return await get(key.user_id, "state") if key.chat_id == key.user_id else None

    async def set_data(self, key, data):
        if key.chat_id == key.user_id and (data or await self.get_data(key)):
            await put(key.user_id, "form", dict(data) or None)

    async def get_data(self, key):
        return (await get(key.user_id, "form") if key.chat_id == key.user_id else None) or {}

    async def close(self):
        pass
