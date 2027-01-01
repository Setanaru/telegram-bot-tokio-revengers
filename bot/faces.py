"""📸 Sardorning rasmi: o'yinchi yuborgan rasm mavsum komiksida uning yuzi bo'ladi. Chizish — comic.py, kitobga yig'ish — book.py, sahifalari — handlers/face.py."""
import html

from . import db, game, staff
from .config import ADMIN_IDS
from .msg import notify
from .progress import local
from .ui import kb

SIDE, LEAST = 800, 160          # komiksga bundan katta rasm kerak emas (fayl og'irlashadi), kichigi esa xira chiqadi
NOTE_H = 3                      # admin yangi rasmlar haqida shuncha soatda ko'pi bilan bir marta xabar oladi
NIGHT = (23, 8)                 # shu soatlar orasida so'rov ovozsiz boradi
esc = lambda s: html.escape(str(s), quote=False)

HOW = ("Bitta rasm yuboring: o'zingizniki yoki yoqtirgan anime qahramoningiz. Yuzi katta ko'ringani yaxshi chiqadi.\n\n"
       "⚠️ Kitobni guruh va kanaldagi hamma ko'radi. Odobsiz yoki birovning shaxsiy rasmini yubormang: admin o'chiradi.")
MINE = ("📸 Telegramdagi rasmim", "cf:me")


def quiet() -> bool:
    h = local().hour
    return h >= NIGHT[0] or h < NIGHT[1]


def pick(sizes):
    """Telegram bergan o'lchamlardan komiksga mosi. Rasm juda kichik bo'lsa — None."""
    ok = sorted((s for s in sizes or () if min(s.width, s.height) >= LEAST), key=lambda s: s.width * s.height)
    return next((s for s in reversed(ok) if max(s.width, s.height) <= SIDE), ok[0] if ok else None)


async def own(bot, uid) -> list:
    """O'yinchining Telegramdagi rasmi (o'lchamlari). Yo'q yoki yashirilgan bo'lsa — bo'sh."""
    got = await bot.get_user_profile_photos(uid, limit=1)
    return got.photos[0] if got.photos else []


@db.whole
async def put(bot, uid, photo) -> None:
    """Rasm darrov kitobga tushadi, admin esa keyin ko'rib chiqadi."""
    await db.run("UPDATE players SET face_id=?, face_at=?, face_ok=? WHERE user_id=?", photo.file_id, game.now(), int(uid in ADMIN_IDS), uid)
    n = (await count())["new"]
    if n and int(await db.get_setting("faces_note", 0) or 0) + NOTE_H * 3600 <= game.now():
        await db.set_setting("faces_note", game.now())
        for a in staff.crew("mod"):
            await notify(bot, a, f"📸 Sardorlar komiks uchun rasm yuboryapti. Ko'rib chiqilmagani: {n} ta.\n\nRasm darrov komiksga tushadi, odobsizi bo'lsa, o'chirib qo'ying.",
                         kb([[("📸 Rasmlarni ko'rish", "adm_fc")]]), quiet=quiet())


async def drop(uid, at=None) -> bool:
    """Rasmni olib tashlaydi. at — faqat shu vaqtda qo'yilgani (keyin almashtirilgan bo'lsa, tegilmaydi)."""
    return bool(await db.change("UPDATE players SET face_id='', face_at=0, face_ok=0 WHERE user_id=? AND face_id!='' AND (? IS NULL OR face_at=?)", uid, at, at))


async def count() -> dict:
    r = await db.one("SELECT COALESCE(SUM(face_id!=''),0) has, COALESCE(SUM(face_id='') ,0) no, COALESCE(SUM(face_id!='' AND face_ok=0),0) new FROM players WHERE banned=0")
    return dict(r)


# ------------------------------------------------------------------ so'rov
def welcome(gang) -> str:
    """Ro'yxatdan o'tishning oxirgi qadami."""
    return (f"📸 <b>Oxirgi qadam: komiks uchun rasmingiz</b>\n\nMavsum oxirida hamma janglar bitta komiks-kitob bo'lib chiqadi. U yerda <b>{esc(gang)}</b> sardori aynan siz yuborgan rasm bilan chiqadi!\n\n{HOW}")


def request(gang) -> str:
    """O'yinda borlarga boradigan so'rov."""
    return (f"📸 <b>Komiksga rasmingizni yuboring!</b>\n\nMavsum oxirida hamma janglar bitta komiks-kitob bo'lib chiqadi. Endi u yerda <b>{esc(gang)}</b> sardori chizilgan yuz bilan emas, "
            f"<b>siz yuborgan rasm</b> bilan chiqadi: janglarda, muqovada va Don taxtida.\n\n{HOW}\n\nKeyin almashtirish: 👤 Profil → 📖 Komiks.")


@db.whole
async def ask_all(bot) -> int:
    """Rasmi yo'q hamma o'yinchiga so'rov. Nechta odamga ketgani qaytadi."""
    rows = await db.all("SELECT user_id, gang FROM players WHERE banned=0 AND face_id=''")
    await db.set_setting("faces_asked", game.now())
    for p in rows:
        await notify(bot, p["user_id"], request(p["gang"]), kb([[MINE], [("🖼 Boshqa rasm", "cf")]]), quiet=quiet())
    return len(rows)


async def startup(bot) -> None:
    """Yangilanishdan keyin bir marta: o'yinda borlardan ham rasm so'raladi."""
    if not await db.get_setting("faces_asked"):
        await ask_all(bot)
