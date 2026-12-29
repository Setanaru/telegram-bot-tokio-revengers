"""Botni ishga tushiruvchi fayl. main.py va app.py bir xil: panel qaysi birini ishga tushirsa ham bot yonadi.
bot/ papkasi shu fayl yonida, ichidagi tuzilishi o'zgarmagan holda turishi kerak."""
import asyncio
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for need in ("bot/main.py", "bot/game.py", "bot/invasion.py", "bot/season.py", "bot/festival.py", "bot/handlers/spy.py", "bot/handlers/street.py"):
    if not os.path.exists(os.path.join(HERE, need)):
        sys.exit(f"❌ {need} topilmadi. Zipdagi bot/ papkasini butunligicha main.py yoniga ({HERE}) qo'ying.")

env, sample = os.path.join(HERE, ".env"), os.path.join(HERE, ".env.example")
if not os.path.exists(env) and not os.getenv("BOT_TOKEN") and os.path.exists(sample):
    shutil.copy(sample, env)          # to'ldirish uchun tayyor .env

try:
    from bot.main import main
except ModuleNotFoundError as e:
    if (e.name or "").split(".")[0] == "bot":
        raise
    sys.exit(f"❌ '{e.name}' kutubxonasi o'rnatilmagan. Serverda bajaring: pip install -r requirements.txt")

if __name__ == "__main__":
    asyncio.run(main())
