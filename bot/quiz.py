"""🧠 Guruhdagi quiz: admin /quiz 10 yozadi, bot savollarni birma-bir beradi va oxirida g'oliblarni mukofotlaydi."""
import asyncio
import json
import logging
import random
import time

from aiogram.exceptions import TelegramRetryAfter
from aiogram.methods import SendPoll

from . import db, game, msg, quiz_data
from .chats import CHATS
from .data import *  # noqa: F401,F403
from .progress import track

log = logging.getLogger(__name__)
esc, money = game.esc, game.money
SEC, PAUSE, INTRO = QUIZ_SEC, 3, 5
# yangi Bot API'da to'g'ri javob ro'yxat qilib beriladi, eski aiogram'da — bitta raqam
RIGHT = "correct_option_ids" if "correct_option_ids" in SendPoll.model_fields else "correct_option_id"
RUN: dict = {}          # ayni paytdagi quiz (bir vaqtda bitta)


async def own() -> list:
    return [tuple(json.loads(r["data"])) for r in await db.all("SELECT data FROM quiz_q")]


async def topics() -> dict:
    """kalit: (nomi, savollar, tanlanganmi)"""
    raw = await db.get_setting("quiz_topics")
    on = set(json.loads(raw)) if raw else None
    every = quiz_data.TOPICS | {"own": ("✍️ O'z savollarim", await own())}
    return {k: (t, qs, on is None or k in on) for k, (t, qs) in every.items() if qs}


async def prizes() -> list:
    """O'rinlar bo'yicha mukofot (¥)."""
    raw = await db.get_setting("quiz_prizes")
    return json.loads(raw) if raw else list(QUIZ_PRIZES)


def prizes_text(p) -> str:
    return "   ".join(f"{m} {money(x)}" for m, x in zip("🥇🥈🥉", p)) + (f"\n🎖 4–{len(p)}-o'rin: {money(p[-1])} dan" if len(p) > 4 else f"\n🎖 4-o'rin: {money(p[3])}" if len(p) == 4 else "")


async def pick(n) -> list:
    """Tanlangan mavzulardan teng aralash. Yaqinda so'ralmagan savollar birinchi navbatda."""
    pools = [qs for _, qs, on in (await topics()).values() if on]
    used = set(json.loads(await db.get_setting("quiz_used", "[]") or "[]"))
    chosen = []
    for again in (False, True):         # ikkinchi aylana — hammasi so'ralib bo'lgan bo'lsa
        left = [random.sample(x, len(x)) for x in ([q for q in qs if (q[0] in used) == again] for qs in pools) if x]
        if again and left and len(chosen) < n:
            used -= {q[0] for x in left for q in x}
        while left and len(chosen) < n:
            random.shuffle(left)
            chosen += [x.pop() for x in left][:n - len(chosen)]
            left = [x for x in left if x]
    random.shuffle(chosen)
    await db.set_setting("quiz_used", json.dumps(list(used | {q[0] for q in chosen}), ensure_ascii=False))
    return chosen


async def start(bot, chat_id, n) -> str:
    """Quizni fonda boshlaydi. Bo'sh matn — hammasi joyida, aks holda sababi."""
    if RUN:
        return "🧠 Quiz allaqachon ketyapti. To'xtatish: /quiz stop"
    if not any(on for _, _, on in (await topics()).values()):
        return "📚 Avval kamida bitta mavzuni tanlang: Admin panel → 🧠 Quiz → 📚 Mavzular"
    n, won = max(1, min(n, QUIZ_MAX)), await prizes()
    if RUN:
        return "🧠 Quiz allaqachon ketyapti."
    RUN.update(chat=chat_id, polls={}, score={}, names={}, stop=asyncio.Event(), asked=0, prizes=won)
    RUN["task"] = asyncio.create_task(_run(bot, chat_id, n))
    return ""


def stop() -> bool:
    if not RUN:
        return False
    RUN["stop"].set()
    return True


async def _wait(sec):
    try:
        await asyncio.wait_for(RUN["stop"].wait(), sec)
    except asyncio.TimeoutError:
        pass


async def _ask(bot, chat_id, i, n, q):
    order = list(q[1:])
    random.shuffle(order)
    for _ in range(3):
        try:
            m = await bot.send_poll(chat_id, f"🧠 {i}/{n}. {q[0]}"[:300], order, type="quiz", is_anonymous=False,
                                    **{RIGHT: [order.index(q[1])] if RIGHT.endswith("s") else order.index(q[1])}, open_period=SEC if SEC >= 5 else None)
            RUN["polls"][m.poll.id] = (order.index(q[1]), time.monotonic(), set())
            RUN["asked"] += 1
            return
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 0.5)
    raise RuntimeError("Telegram juda ko'p kutishni so'radi")


async def _run(bot, chat_id, n):
    try:
        await db.set_setting("quiz_chat", chat_id)
        qs = await pick(n)
        n = len(qs)
        ts = await topics()
        on = [t for t, _, x in ts.values() if x]
        about = "hamma mavzudan aralash" if len(on) == len(ts) else ", ".join(on)
        await bot.send_message(chat_id, f"🧠 <b>QUIZ BOSHLANADI!</b>\n\n❓ Savollar: {n} ta, har biriga {SEC} soniya\n📚 Mavzu: {about}\n\n"
                                        f"{prizes_text(RUN['prizes'])}\n\nTo'g'ri javoblar teng bo'lsa, tezroq javob bergan yutadi. "
                                        "Mukofot botda ro'yxatdan o'tgan o'yinchilarga beriladi. Tayyormisiz?")
        await _wait(INTRO)
        for i, q in enumerate(qs, 1):
            if RUN["stop"].is_set():
                break
            await _ask(bot, chat_id, i, n, q)
            await _wait(SEC + PAUSE)
        await _finish(bot, chat_id)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        log.exception("quiz")
        from .config import ADMIN_IDS
        for a in ADMIN_IDS:
            await msg.notify(bot, a, f"⚠️ Quiz to'xtab qoldi: {esc(e)}\nBotning guruhda so'rovnoma (poll) yuborish huquqi borligini tekshiring.")
        if RUN.get("score"):
            await _finish(bot, chat_id)
    finally:
        if not asyncio.current_task().cancelling():
            await db.set_setting("quiz_chat", "")
        RUN.clear()


async def answer(poll_id, user, option_ids):
    """Bir savolga bitta odamdan bitta javob hisoblanadi."""
    if not RUN or poll_id not in RUN["polls"] or user is None or user.is_bot or not option_ids:
        return
    right, sent, seen = RUN["polls"][poll_id]
    if user.id in seen:
        return
    seen.add(user.id)
    RUN["names"][user.id] = user.full_name
    if option_ids[0] == right:
        s = RUN["score"].setdefault(user.id, [0, 0.0])
        s[0] += 1
        s[1] += time.monotonic() - sent


@db.tagged("quiz")
async def _finish(bot, chat_id):
    asked, score, money_for = RUN["asked"], dict(RUN["score"]), RUN.get("prizes") or await prizes()
    RUN["score"].clear()            # mukofot ikki marta berilmasin
    people = len(RUN["names"])
    rank = sorted(score, key=lambda u: (-score[u][0], score[u][1]))
    lines, place, best = [], 0, None
    for u in rank:
        p = await game.get_player(u)
        if p and p["banned"]:
            continue
        best = best or u
        won, prize = "", 0
        if p:
            await track(u, "quiz", score[u][0])
        if p and place < len(money_for):
            prize = money_for[place]
            place += 1
        if p and prize:
            await db.run("UPDATE players SET yuan=yuan+? WHERE user_id=?", prize, u)
            won = f" → <b>+{money(prize)}</b>"
            await msg.notify(bot, u, f"🧠 Quizda {place}-o'rin! Mukofot: <b>+{money(prize)}</b>")
        if len(lines) < max(15, len(money_for)):
            mark = "🥇🥈🥉"[place - 1] if won and place <= 3 else ("•" if not p else f"{len(lines) + 1}.")
            who = f"<b>{esc(RUN['names'][u][:30])}</b>" + (f" ({esc(p['gang'])})" if p else " — botda ro'yxatdan o'tmagan")
            lines.append(f"{mark} {who} — {score[u][0]}/{asked}{won}")
    text = f"🏁 <b>QUIZ TUGADI!</b>\n\n❓ Savollar: {asked}   👥 Qatnashganlar: {people}\n\n"
    text += "🏆 <b>Eng ko'p to'g'ri javob berganlar</b>\n" + "\n".join(lines) if lines else "Bu safar hech kim to'g'ri javob topa olmadi. 😅"
    await msg.notify(bot, chat_id, text)
    if place:
        from . import news
        await news.record("news", f"🧠 Guruhdagi quizda <b>{esc(RUN['names'][best][:30])}</b> birinchi bo'ldi ({score[best][0]}/{asked}).")


async def startup(bot):
    """Bot quiz o'rtasida o'chib qolgan bo'lsa, guruh behuda kutib o'tirmasin."""
    chat = await db.get_setting("quiz_chat", "")
    if chat:
        await db.set_setting("quiz_chat", "")
        await msg.notify(bot, int(chat) if chat.lstrip("-").isdigit() else chat, "🧠 Bot qayta yondi va quiz to'xtab qoldi. Admin uni qaytadan boshlashi mumkin.")


def group_id():
    return CHATS["group"]["id"]
