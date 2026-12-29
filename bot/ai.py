"""🤖 Admin uchun AI yordamchi (Gemini, bepul API). Faqat adminga javob beradi va o'yinni o'zgartirmaydi.

Modelga yuboriladigan narsa tozalanadi: token, email, karta, ID, o'yinchi xabarlari va ismlari KIRMAYDI.
Yuboriladi: umumiy statistika, oxirgi xatolar (qisqartirilgan) va tekshiruv signallarining turi/soni.
GEMINI_API_KEY bo'lmasa modul o'chiq turadi."""
import asyncio
import logging
import os
import re
import time
from collections import deque

import aiohttp

from . import db
from .config import ADMIN_IDS, BOT_TOKEN, DB_PATH, GEMINI_API_KEY, GEMINI_MODEL, AI_CHECK_MIN, AI_DAILY_LIMIT

log = logging.getLogger(__name__)
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
SYSTEM = (
    "Sen Tokyo Revengers Telegram o'yinining admin yordamchisisan. Faqat sana berilgan statistika va loglarga tayanib, "
    "o'zbek tilida qisqa, aniq javob ber. Hech narsani o'zing o'zgartirma: faqat tavsiya ber. "
    "O'yinchilarning shaxsini taxmin qilma, ismlarini so'rama. Ma'lumot yetmasa, shuni ayt."
)
CHECK_PROMPT = (
    "Quyida botning yangi xatolari va holati. Agar jiddiy muammo yoki xavf bo'lsa, admin uchun 3-5 qisqa punktda yoz "
    "(nima bo'ldi, nima qilish kerak). Agar hammasi normal bo'lsa, faqat «OK» deb javob ber."
)
SECRET_RE = [
    re.compile(r"\d{6,}:[A-Za-z0-9_-]{30,}"),        # bot token
    re.compile(r"AIza[0-9A-Za-z_-]{20,}"),           # Google API kalit
    re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+"),       # email
    re.compile(r"-100\d{6,}"),                        # chat ID
    re.compile(r"\b\d{12,19}\b"),                     # karta raqami
    re.compile(r"\b\d{5,}\b"),                        # foydalanuvchi ID va shunga o'xshash
]
_errors: deque = deque(maxlen=120)     # oxirgi WARNING+ satrlari (tozalangan)
_total = 0                             # jami WARNING+ satrlar soni
_seen = 0                              # tekshiruvda ko'rilgan oxirgi satr raqami
_history: dict[int, deque] = {}        # admin -> oxirgi suhbat (xotirada)


def enabled() -> bool:
    return bool(GEMINI_API_KEY)


def sanitize(text: str) -> str:
    for secret in (BOT_TOKEN, GEMINI_API_KEY):
        if secret and len(secret) > 6:
            text = text.replace(secret, "[KALIT]")
    for rx in SECRET_RE:
        text = rx.sub("[YASHIRILDI]", text)
    return text


class ErrorBuffer(logging.Handler):
    """Root logger'ga ulanadi: WARNING va undan yuqori xabarlarni eslab qoladi."""

    def emit(self, record):
        try:
            line = f"{record.levelname} {record.name}: {record.getMessage()}"
            if record.exc_info and record.exc_info[0]:
                line += f" [{record.exc_info[0].__name__}]"
            global _total
            _total += 1
            _errors.append(sanitize(line)[:300])
        except Exception:
            pass


def install() -> None:
    logging.getLogger().addHandler(ErrorBuffer(level=logging.WARNING))


async def snapshot() -> str:
    ts = int(time.time())
    q = lambda sql, *a: db.val(sql, *a)
    lines = [
        f"O'yinchilar: {await q('SELECT COUNT(*) FROM players')} (bannedlari {await q('SELECT COUNT(*) FROM players WHERE banned=1')})",
        f"Oxirgi 15 daqiqada faol: {await q('SELECT COUNT(*) FROM players WHERE last_seen>?', ts - 900)}",
        f"Hududlar (egasi bor): {await q('SELECT COUNT(*) FROM territories WHERE owner_id IS NOT NULL')}, "
        f"egasiz ochiq: {await q('SELECT COUNT(*) FROM territories WHERE owner_id IS NULL AND open=1 AND special=0')}",
        f"Faol hujumlar: {await q('SELECT COUNT(*) FROM attacks WHERE done=0')}, faol bezori hujumlari: {await q('SELECT COUNT(*) FROM raids WHERE done=0')}",
        f"Bozordagi e'lonlar: {await q('SELECT COUNT(*) FROM market')}",
        f"Urush yoqilgan: {await db.get_setting('war', '0')}",
        f"Baza hajmi: {round(os.path.getsize(DB_PATH) / 1048576, 2) if os.path.exists(DB_PATH) else 0} MB",
    ]
    sig = await db.all("SELECT kind, COUNT(*) c FROM signals WHERE done=0 GROUP BY kind")
    lines.append("Tekshiruv signallari (turi bo'yicha, ochiq): " + (", ".join(f"{r['kind']}={r['c']}" for r in sig) or "yo'q"))
    return "\n".join(lines)


def _budget_key() -> str:
    return "ai_calls:" + time.strftime("%Y-%m-%d")


async def budget_left() -> int:
    return AI_DAILY_LIMIT - int(await db.get_setting(_budget_key(), "0") or 0)


async def ask(user_text: str, history: list | None = None) -> str:
    """Gemini'ga so'rov. Xatolik bo'lsa, tushunarli matn qaytaradi (hech qachon istisno tashlamaydi)."""
    if not enabled():
        return "🤖 AI ulanmagan. .env fayliga GEMINI_API_KEY ni yozing."
    if await budget_left() <= 0:
        return f"🤖 Bugungi AI limiti tugadi ({AI_DAILY_LIMIT} ta so'rov). Ertaga yana ishlaydi."
    await db.set_setting(_budget_key(), int(await db.get_setting(_budget_key(), "0") or 0) + 1)
    contents = list(history or []) + [{"role": "user", "parts": [{"text": sanitize(user_text)}]}]
    body = {"systemInstruction": {"parts": [{"text": SYSTEM}]}, "contents": contents,
            "generationConfig": {"maxOutputTokens": 900, "temperature": 0.3}}
    await db.release()          # AI javobini kutguncha o'yin to'xtab turmaydi
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as s:
            async with s.post(URL.format(model=GEMINI_MODEL), json=body, headers={"x-goog-api-key": GEMINI_API_KEY}) as r:
                data = await r.json(content_type=None)
                if r.status != 200:
                    log.warning("Gemini xatosi: HTTP %s", r.status)
                    return f"⚠️ AI javob bermadi (HTTP {r.status}). Kalit yoki limitni tekshiring."
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        log.warning("Gemini so'rovi bajarilmadi: %s", type(e).__name__)
        return "⚠️ AI bilan bog'lanib bo'lmadi. Keyinroq urinib ko'ring."


async def chat(admin_id: int, question: str) -> str:
    """Admin bilan suhbat: har javobga joriy statistika va xatolar qo'shiladi."""
    ctx = f"[Holat]\n{await snapshot()}\n\n[So'nggi xatolar]\n" + ("\n".join(_errors) or "yo'q")
    hist = _history.setdefault(admin_id, deque(maxlen=8))
    answer = await ask(f"{ctx}\n\n[Admin savoli]\n{question}", list(hist))
    if not answer.startswith("⚠️") and enabled():
        hist.append({"role": "user", "parts": [{"text": sanitize(question)}]})
        hist.append({"role": "model", "parts": [{"text": answer[:1500]}]})
    return answer


def reset(admin_id: int) -> None:
    _history.pop(admin_id, None)


async def check(bot) -> None:
    """Fon tekshiruvi: yangi xatolar bo'lsa, faqat ular haqida adminga qisqa xulosa."""
    global _seen
    from . import msg
    new = _total - _seen
    _seen = _total
    if new <= 0 or not enabled():
        return
    fresh = list(_errors)[-min(new, 40):]
    answer = await ask(f"{CHECK_PROMPT}\n\n[Holat]\n{await snapshot()}\n\n[Yangi xatolar]\n" + "\n".join(fresh))
    if answer.startswith("⚠️") or answer.strip(" .!").upper().startswith("OK"):
        return
    for a in ADMIN_IDS:
        await msg.notify(bot, a, "🤖 <b>AI tekshiruvi</b>\n\n" + _esc(answer[:3000]))


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


async def loop(bot) -> None:
    """Bot ishlayotganda har AI_CHECK_MIN daqiqada tekshiradi. Kalit yo'q bo'lsa — hech narsa qilmaydi."""
    if not enabled():
        return
    await asyncio.sleep(120)
    while True:
        try:
            await check(bot)
        except Exception:
            log.exception("ai check")
        await asyncio.sleep(AI_CHECK_MIN * 60)
