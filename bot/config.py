import os
import re

from dotenv import load_dotenv

load_dotenv()


def _chat(value: str) -> str:
    """@nom, nom, t.me/nom yoki -100... — hammasini tushunadi."""
    v = value.strip().strip("\"'")
    v = re.sub(r"^(https?://)?t\.me/", "", v).strip("/")
    return v if not v or v.startswith("@") or re.fullmatch(r"-?\d+", v) else "@" + v


def _url(chat: str, url: str) -> str:
    url = url.strip()
    if url:
        return url if url.startswith(("http://", "https://")) else "https://" + url.lstrip("/")
    if chat.startswith("@"):
        return "https://t.me/" + chat[1:]
    return ""


def _num(name: str, default: int, least: int = 0) -> int:
    """Son yozilmagan yoki xato yozilgan bo'lsa ham bot yonadi: «10 daqiqa» — 10, «o'n» — odatdagisi."""
    n = re.search(r"\d+", os.getenv(name, ""))
    return max(least, int(n[0])) if n else default


BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip().strip("\"'")
CHANNEL_ID = _chat(os.getenv("CHANNEL_ID", ""))          # @kanal_nomi yoki -100...
GROUP_ID = _chat(os.getenv("GROUP_ID", ""))              # @guruh_nomi yoki -100...
CHANNEL_URL = _url(CHANNEL_ID, os.getenv("CHANNEL_URL", ""))
GROUP_URL = _url(GROUP_ID, os.getenv("GROUP_URL", ""))
BOT_LINK = "@TokiofightRPGbot"      # kanaldagi har bir post ostida turadi
GIFT_URL = _url("", os.getenv("GIFT_URL", "")) or "https://setanaru.github.io/telegram-bot-tokio-revengers/"      # sovg'a o'yini sahifasi (docs/index.html)
ADMIN_IDS = {int(x) for x in re.findall(r"\d+", os.getenv("ADMIN_IDS", ""))}
DB_PATH = os.getenv("DB_PATH", "").strip() or "tokyo.db"
ATTACK_TRAVEL_MINUTES = _num("ATTACK_TRAVEL_MINUTES", 10)
PAY_CARD = os.getenv("PAY_CARD", "").strip()              # VIP to'lovlari uchun karta raqami
PAY_CARD_OWNER = os.getenv("PAY_CARD_OWNER", "").strip()  # karta egasining ismi

# 🤖 Admin uchun AI yordamchi (ixtiyoriy). Kalit: https://aistudio.google.com/apikey — bepul.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-2.5-flash-lite"
AI_CHECK_MIN = _num("AI_CHECK_MIN", 30, 1)               # fon tekshiruvi har necha daqiqada
AI_DAILY_LIMIT = _num("AI_DAILY_LIMIT", 100)             # kuniga necha so'rov (bepul limitdan oshmaslik uchun)
