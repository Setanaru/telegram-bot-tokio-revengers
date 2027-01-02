"""🧠 Guruhdagi quiz: admin /quiz 10 yozadi, bot savollarni birma-bir beradi va oxirida g'oliblarni mukofotlaydi."""
import asyncio
import json
import logging
import random
import time
from contextlib import suppress

from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from aiogram.methods import SendPoll

from . import db, game, msg, quiz_data, tune
from .chats import CHATS
from .data import *  # noqa: F401,F403
from .progress import track

log = logging.getLogger(__name__)
esc, money = game.esc, game.money
SEC, PAUSE, INTRO = QUIZ_SEC, 3, 5
SWEEP = 0.4            # quizda yozilgan xabarlar shuncha soniyada to'planib, birga o'chiriladi
# yangi Bot API'da to'g'ri javob ro'yxat qilib beriladi, eski aiogram'da — bitta raqam
RIGHT = "correct_option_ids" if "correct_option_ids" in SendPoll.model_fields else "correct_option_id"
# guruhda jim turish: quiz ketayotganda bularga tegilmaydi (kirdi-chiqdi xabarlari va kanaldan o'zi kelgan postlar)
SERVICE = ("new_chat_members", "left_chat_member", "pinned_message", "is_automatic_forward")
RUN: dict = {}          # ayni paytdagi quiz (bir vaqtda bitta)


async def own() -> list:
    return [tuple(json.loads(r["data"])) for r in await db.all("SELECT data FROM quiz_q")]


async def topics() -> dict:
    """kalit: (nomi, savollar, tanlanganmi)"""
    raw = await db.get_setting("quiz_topics")
    on = set(json.loads(raw)) if raw else None
    tune.fresh()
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


async def start(bot, chat_id, n, won=None) -> str:
    """Quizni fonda boshlaydi. won — o'rinlar bo'yicha mukofot (berilmasa, odatdagisi). Bo'sh matn — hammasi joyida, aks holda sababi."""
    if RUN:
        return "🧠 Quiz allaqachon ketyapti. To'xtatish: /quiz stop"
    if not any(on for _, _, on in (await topics()).values()):
        return "📚 Avval kamida bitta mavzuni tanlang: Admin panel → 🧠 Quiz → 📚 Mavzular"
    n, won = max(1, min(n, QUIZ_MAX)), won or await prizes()
    if RUN:
        return "🧠 Quiz allaqachon ketyapti."
    RUN.update(chat=chat_id, polls={}, score={}, names={}, act=0, stop=asyncio.Event(), asked=0, prizes=won, mute=False, trash=[])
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


async def _mute(bot, chat_id):
    """Quiz davomida guruh jim turadi: hammaning, adminlarning ham xabari o'chadi. Buning uchun botda o'chirish huquqi bo'lishi kerak."""
    can = True
    with suppress(Exception):
        m = await bot.get_chat_member(chat_id, bot.id)
        can = getattr(m, "can_delete_messages", None) is not False and m.status in ("administrator", "creator")
    RUN["mute"] = can
    if not can:
        await tell_admins(bot, "🤫 Quizda guruhdagi xabarlarni o'chira olmayapman. Guruh sozlamalarida botni admin qilib, «Xabarlarni o'chirish» huquqini bering.")


async def tell_admins(bot, text):
    from .config import ADMIN_IDS
    for a in ADMIN_IDS:
        await msg.notify(bot, a, text)


def silent(m) -> bool:
    """Shu xabar yozilgan guruhda hozir quiz ketyaptimi (demak, xabar o'chirilishi kerakmi)."""
    if not RUN or not RUN.get("mute") or any(getattr(m, k, None) for k in SERVICE):
        return False
    return same(m.chat, RUN["chat"])


def same(chat, ref) -> bool:
    """ref (raqam yoki @nom) shu chatmi."""
    ref = str(ref)
    return ref == str(chat.id) or ref.startswith("@") and ref[1:].lower() == (chat.username or "").lower()


def hush(bot, m):
    """Xabarni o'chirish navbatiga qo'yadi: ko'p yozilsa ham Telegram chekloviga tushmaslik uchun to'plab o'chiriladi."""
    RUN["trash"].append(m.message_id)
    if len(RUN["trash"]) == 1:
        RUN["sweep"] = asyncio.create_task(_sweep(bot, m.chat.id, RUN["trash"]))


async def _sweep(bot, chat_id, trash):
    while trash:
        await asyncio.sleep(SWEEP)
        ids = trash[:100]
        try:
            await bot.delete_messages(chat_id, ids)
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 0.5)
            continue
        except (TelegramBadRequest, TelegramForbiddenError) as e:          # huquq yo'q: guruh jim turmaydi, odatdagidek ishlayveradi
            log.warning("quiz: xabarlar o'chmadi: %s", e)
            if RUN.get("trash") is trash and RUN["mute"]:
                RUN["mute"] = False
                await tell_admins(bot, f"🤫 Quizda guruhdagi xabarlarni o'chira olmadim: {esc(e)}\nBotga «Xabarlarni o'chirish» huquqini bering.")
            trash.clear()
            return
        except Exception as e:          # tarmoq uzildi: shu to'plam qoladi, keyingilari o'chaveradi
            log.warning("quiz: xabarlar o'chmadi: %s", e)
        del trash[:len(ids)]


async def _ask(bot, chat_id, i, n, q):
    order = list(q[1:])
    random.shuffle(order)
    right = order.index(q[1])
    # shuffle_options: javoblar tartibi har bir odamda boshqacha, «1-chisi» deb aytib bo'lmaydi. Eski aiogram'da ham Telegram'ga shunday ketadi
    m = await msg.insist(lambda: bot(SendPoll(
        chat_id=chat_id, question=f"🧠 {i}/{n}. {q[0]}"[:300], options=order, type="quiz", is_anonymous=False, shuffle_options=True,
        **{RIGHT: [right] if RIGHT.endswith("s") else right}, open_period=SEC if SEC >= 5 else None)))
    opts = getattr(m.poll, "options", None) or []
    key = getattr(opts[right], "persistent_id", None) if len(opts) == len(order) and opts[right].text == q[1] else None
    RUN["polls"][m.poll.id] = (right, time.monotonic(), set(), key)
    RUN["asked"] += 1


async def _save():
    """Hisob har savoldan keyin bazaga yoziladi: bot o'chib qolsa ham mukofotlar yo'qolmaydi (startup)."""
    await db.set_setting("quiz_run", json.dumps({k: RUN[k] for k in ("chat", "asked", "score", "names", "prizes", "act")}, ensure_ascii=False))


async def _run(bot, chat_id, n):
    try:
        await _save()
        qs = await pick(n)
        n = len(qs)
        ts = await topics()
        on = [t for t, _, x in ts.values() if x]
        about = "hamma mavzudan aralash" if len(on) == len(ts) else ", ".join(on)
        await _mute(bot, chat_id)
        intro = (f"🧠 <b>QUIZ BOSHLANADI!</b>\n\n❓ Savollar: {n} ta, har biriga {SEC} soniya\n📚 Mavzu: {about}\n\n"
                 f"{prizes_text(RUN['prizes'])}\n\nTo'g'ri javoblar teng bo'lsa, tezroq javob bergan yutadi. "
                 "Mukofot botda ro'yxatdan o'tgan o'yinchilarga beriladi.\n\n🔀 Javoblar tartibi har kimda boshqacha."
                 + ("\n🤫 Quiz tugaguncha guruhda yozilgan xabarlar o'chiriladi." if RUN["mute"] else "") + "\n\nTayyormisiz?")
        await msg.insist(lambda: bot.send_message(chat_id, intro))
        await _wait(INTRO)
        for i, q in enumerate(qs, 1):
            if RUN["stop"].is_set():
                break
            await _ask(bot, chat_id, i, n, q)
            await _wait(SEC + PAUSE)
            await _save()
        await _finish(bot, chat_id)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        log.exception("quiz")
        await tell_admins(bot, f"⚠️ Quiz to'xtab qoldi: {esc(e)}\nBotning guruhda so'rovnoma (poll) yuborish huquqi borligini tekshiring.")
        await (_finish(bot, chat_id) if RUN.get("score") else db.set_setting("quiz_run", ""))
    finally:
        RUN.clear()


async def answer(poll_id, user, option_ids, keys=()):
    """Bir savolga bitta odamdan bitta javob hisoblanadi. keys — variantlarning o'zgarmas belgilari: tartib aralashsa ham adashmaydi."""
    if not RUN or poll_id not in RUN["polls"] or user is None or user.is_bot or not option_ids:
        return
    right, sent, seen, key = RUN["polls"][poll_id]
    if user.id in seen:
        return
    seen.add(user.id)
    RUN["names"][user.id] = user.full_name
    if keys[0] == key if key and keys else option_ids[0] == right:
        s = RUN["score"].setdefault(user.id, [0, 0.0])
        s[0] += 1
        s[1] += time.monotonic() - sent


def spent(s) -> str:
    """To'g'ri javoblariga ketgan vaqt: hammasi va o'rtacha bittasiga. s — [to'g'ri javoblar soni, soniya]."""
    m, sec = divmod(round(s[1], 1), 60)
    return f"⏱ {f'{m:.0f} daq ' if m else ''}{sec:.1f} s" + (f" (o'rtacha {s[1] / s[0]:.1f} s)" if s[0] > 1 else "")


@db.tagged("quiz")
@db.whole
async def _finish(bot, chat_id):
    asked, score, money_for = RUN["asked"], dict(RUN["score"]), RUN.get("prizes") or await prizes()
    await db.after(RUN["score"].clear)            # mukofot ikki marta berilmasin
    await db.set_setting("quiz_run", "")
    people = len(RUN["names"])
    rank = sorted(score, key=lambda u: (-score[u][0], score[u][1]))
    lines, place, best, paid = [], 0, None, []
    for u in rank:
        p = await game.get_player(u)
        if p and (p["banned"] or p["boss"]):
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
            paid.append((u, prize))
            won = f" → <b>+{money(prize)}</b>"
            await msg.notify(bot, u, f"🧠 Quizda {place}-o'rin! Mukofot: <b>+{money(prize)}</b>\n✅ {score[u][0]}/{asked}   {spent(score[u])}")
        if len(lines) < max(15, len(money_for)):
            mark = "🥇🥈🥉"[place - 1] if won and place <= 3 else ("•" if not p else f"{len(lines) + 1}.")
            who = f"<b>{esc(RUN['names'][u][:30])}</b>" + (f" ({esc(p['gang'])})" if p else " — botda ro'yxatdan o'tmagan")
            lines.append(f"{mark} {who} — {score[u][0]}/{asked}{won}\n     {spent(score[u])}")
    if RUN.get("act") and paid:       # quizni yordamchi boshlagan: bosh admin hisobotda mukofotni qaytarib olishi mumkin (acts.py)
        await db.run("UPDATE staff_acts SET info=? WHERE id=?", json.dumps(paid), RUN["act"])
    text = f"🏁 <b>QUIZ TUGADI!</b>\n\n❓ Savollar: {asked}   👥 Qatnashganlar: {people}\n\n"
    text += "🏆 <b>Eng ko'p to'g'ri javob berganlar</b>\n" + "\n".join(lines) + "\n\n⏱ — to'g'ri javoblariga jami ketgan vaqt. Ball teng bo'lsa, vaqti kami yuqorida turadi." if lines else "Bu safar hech kim to'g'ri javob topa olmadi. 😅"
    await msg.notify(bot, chat_id, text)
    if place:
        from . import news
        await news.record("news", f"🧠 Guruhdagi quizda <b>{esc(RUN['names'][best][:30])}</b> birinchi bo'ldi ({score[best][0]}/{asked}).")


async def startup(bot):
    """Bot quiz o'rtasida o'chib qolgan bo'lsa, shu yergacha bo'lgan ball bilan yakunlanadi."""
    s = json.loads(await db.get_setting("quiz_run") or "null")
    if not s:
        return
    RUN.update(s, score={int(k): v for k, v in s["score"].items()}, names={int(k): v for k, v in s["names"].items()})
    try:
        await msg.notify(bot, s["chat"], "🧠 Bot qayta yondi, quiz shu yerda to'xtadi." + (" Shu yergacha bo'lgan javoblar bo'yicha yakunlaymiz." if s["score"] else " Admin uni qaytadan boshlashi mumkin."))
        await (_finish(bot, s["chat"]) if s["score"] else db.set_setting("quiz_run", ""))
    finally:
        RUN.clear()


def group_id():
    return CHATS["group"]["id"]
