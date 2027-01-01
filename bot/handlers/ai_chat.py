"""🤖 Admin AI bilan shaxsiy chat: /ai — rejim yoqiladi, /aiexit — chiqiladi. /ai savol — bir martalik."""
import html
from contextlib import suppress

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from .. import ai, db
from ..config import ADMIN_IDS

router = Router()
router.message.filter(F.from_user.id.in_(ADMIN_IDS), F.chat.type == "private")
MODE = "ai_mode:"


async def in_ai_mode(m: Message) -> bool:
    return await db.get_setting(MODE + str(m.from_user.id)) == "1"


async def send(m: Message, text: str) -> None:
    await m.answer(html.escape(text[:3900], quote=False))


async def answer(m: Message, question: str) -> None:
    with suppress(Exception):
        await m.bot.send_chat_action(m.chat.id, "typing")
    await send(m, await ai.chat(m.from_user.id, question))


@router.message(Command("ai"))
async def cmd_ai(m: Message, state: FSMContext):
    if not ai.enabled():
        await m.answer("🤖 AI ulanmagan. .env fayliga GEMINI_API_KEY yozing va botni qayta ishga tushiring.")
        return
    question = (m.text or "").split(maxsplit=1)[1:]
    if question:
        await answer(m, question[0])
        return
    await state.clear()             # boshqa bo'limda javob kutilayotgan bo'lsa, savollar o'sha yerga ketib qolmasin
    await db.set_setting(MODE + str(m.from_user.id), "1")
    await m.answer("🤖 <b>AI rejimi yoqildi.</b>\nBot holati, xatolar va tahlil bo'yicha savol bering. "
                   "Bot o'yinni o'zi o'zgartirmaydi, faqat tavsiya beradi.\nChiqish: /aiexit")


@router.message(Command("aiexit"))
async def cmd_exit(m: Message):
    await db.set_setting(MODE + str(m.from_user.id), "0")
    ai.reset(m.from_user.id)
    await m.answer("🤖 AI rejimi o'chirildi.")


@router.message(StateFilter(None), F.text, ~F.text.startswith("/"), in_ai_mode)
async def chat_text(m: Message):
    await answer(m, m.text)
