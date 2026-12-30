"""📱 Yordamchi adminlar ishlari: har bir ish yozib boriladi, bosh admin ularni mini ilovada (docs/hisobot.html) ko'radi va bekor qiladi.
Sahifa faqat ko'rsatadi: bekor qilish bosilganda u bosh adminni /start sa<ish>-<u|t>-<kalit> havolasi bilan chatga qaytaradi, ishni bot bajaradi."""
import base64
import hashlib
import hmac
import json
import re
from urllib.parse import urlencode, urljoin

from . import db, game, invasion, msg, quiz, staff
from .config import ADMIN_IDS, BOT_LINK, BOT_TOKEN, GIFT_URL

now = game.now
KEEP = 60 * 86400           # hisobotda shuncha kun turadi
TAKE = 7 * 86400            # berilgan mukofotni shuncha vaqt ichida qaytarib olish mumkin
URL_MAX = 1700              # ro'yxatning havoladagi uzunligi: Telegram juda uzun havolani ochmaydi
KINDS = {       # ish: (belgisi, nomi). docs/hisobot.html dagi KINDS bilan bir xil bo'lishi kerak
    "quiz": ("🧠", "Quiz boshladi"), "stop": ("⏹", "Quizni to'xtatdi"), "topic": ("📚", "Quiz mavzusini o'zgartirdi"), "promo": ("🎟", "Promokod ochdi"),
    "ban": ("🚫", "Blokladi"), "free": ("✅", "Blokdan chiqardi"), "inv": ("🚨", "Bosqin boshladi"), "now": ("⚔️", "Jangni erta boshladi"),
    "off": ("❌", "Bosqinni bekor qildi"), "old": ("📄", "Oldingi ish")}
UNDO, BACK, PAGE = 1, 2, 4          # nima qilsa bo'ladi: bekor qilish/to'xtatish, mukofotni qaytarib olish, botdagi sahifada ko'rib bekor qilish


async def load():
    """Hisobot qo'shilguncha bo'lgan ishlar bir marta admin jurnalidan ko'chiriladi: ularni ko'rish mumkin, bekor qilish esa yo'q."""
    if await db.get_setting("acts_old"):
        return
    await db.set_setting("acts_old", 1)
    for r in await db.all("SELECT * FROM admin_log ORDER BY id"):
        if r["admin_id"] not in ADMIN_IDS:
            await db.run("INSERT INTO staff_acts(uid, kind, name, created) VALUES(?,'old',?,?)", r["admin_id"], r["text"] or "", r["created"] or 0)


async def did(bot, uid, kind, name="", ref="", text="", rows=()) -> int:
    """Yordamchi ish qildi: hisobotga yoziladi, text bo'lsa bosh adminga xabar ham boradi. Bosh adminning o'z ishi yozilmaydi (0)."""
    if uid in ADMIN_IDS:
        return 0
    aid = await db.run("INSERT INTO staff_acts(uid, kind, ref, name, created) VALUES(?,?,?,?,?)", uid, kind, str(ref), str(name), now())
    if text:
        from .ui import kb
        rows = [*rows] + ([[("↩️ Bekor qilish", f"adm_sd:{aid}")]] if kind in ("ban", "free", "promo", "quiz") else [])
        await staff.tell_owners(bot, uid, text, kb(rows) if rows else None)
    return aid


async def topics_changed(uid, was, count):
    """Mavzular ketma-ket bosiladi: 10 daqiqa ichidagi hammasi bitta ish bo'lib yoziladi va birinchi bosishdan oldingi holatga qaytadi."""
    if uid in ADMIN_IDS:
        return
    a = await db.one("SELECT * FROM staff_acts ORDER BY id DESC LIMIT 1")
    if a and a["uid"] == uid and a["kind"] == "topic" and not a["undone"] and a["created"] > now() - 600:
        await db.run("UPDATE staff_acts SET name=? WHERE id=?", count, a["id"])
    else:
        await did(None, uid, "topic", count, was)


# ------------------------------------------------------------------ ishning hozirgi holati
async def promo_users(pr) -> list:
    return [r["user_id"] for r in await db.all("SELECT user_id FROM claims WHERE key=?", f"promo:{pr['code'].lower()}:{pr['created']}")]


async def state(a) -> tuple:
    """(nima qilsa bo'ladi, izohi)"""
    k, can, note, ref = a["kind"], 0, "", a["ref"]
    fresh, gone = a["created"] > now() - TAKE, a["undone"]
    if k in ("ban", "free") and ref.isdigit():
        p = await game.get_player(int(ref))
        if p and bool(p["banned"]) == (k == "ban"):
            can = UNDO * (not gone)
        elif not gone:
            note = "hozir bloklanmagan" if k == "ban" else "hozir yana bloklangan"
    elif k == "promo":
        pr = await db.one("SELECT * FROM promo WHERE code=?", ref)
        if not pr or pr["by_uid"] != a["uid"] or abs(pr["created"] - a["created"]) > 5:
            return 0, "kod o'chirilgan"
        n = len(await promo_users(pr))
        note = f"{pr['yuan']}¥ {pr['food']}🍙, {n} kishi oldi, {pr['uses_left']} ta qoldi"
        can = UNDO * (pr["uses_left"] > 0) | BACK * (n > 0 and fresh and gone < 2)
    elif k == "inv" and ref.isdigit():
        inv = await invasion.current()
        if inv and inv["id"] == int(ref):
            can, note = UNDO, "hozir ketyapti"
        elif await invasion.undoable(int(ref)):
            can, note = PAGE, "tugagan"
        elif not gone:
            note = "bekor qilingan" if await db.val("SELECT result FROM invasion WHERE id=?", int(ref)) == "off" else "tugagan"
    elif k == "quiz":
        won = json.loads(a["info"] or "[]")
        if quiz.RUN.get("act") == a["id"]:
            can, note = UNDO * (not quiz.RUN["stop"].is_set() if "stop" in quiz.RUN else 1), "hozir ketyapti"
        elif won:
            can, note = BACK * (fresh and gone < 2), f"{len(won)} kishiga {sum(y for _, y in won)}¥ berildi"
        elif not gone:
            note = "mukofot berilmagan"
    elif k == "topic":
        can = UNDO * (not gone)
    return (0 if gone == 3 else can), note


# ------------------------------------------------------------------ mini ilova
def token(uid) -> str:
    return base64.b32encode(hmac.new(BOT_TOKEN.encode(), f"staff:{uid}".encode(), hashlib.sha256).digest()).decode().lower()[:8]


def pack(x) -> str:
    return base64.urlsafe_b64encode(json.dumps(x, ensure_ascii=False, separators=(",", ":")).encode()).decode().rstrip("=")


async def app(me, uid=0, before=0) -> tuple:
    """(ilova havolasi, shu sahifaga sig'maganlarining boshlanish raqami yoki 0). uid — faqat shu yordamchi; before — shu raqamdan eskilari."""
    acts = await db.all("SELECT * FROM staff_acts WHERE (?=0 OR uid=?) AND (?=0 OR id<?) ORDER BY id DESC LIMIT 41", uid, uid, before, before)
    who, rows, data, after = [], [], "", 0
    for i, a in enumerate(acts):
        can, note = await state(a)
        if a["uid"] not in who:
            who.append(a["uid"])
        rows.append([a["id"], who.index(a["uid"]), a["kind"], a["created"] // 60, a["undone"], can, a["name"][:40 if a["kind"] == "old" else 20], note])
        names = []
        for u in who:
            p = await game.get_player(u)
            names.append((p["name"] if p else str(u))[:14])
        new = pack([now() // 60, names, rows])
        if i == 40 or len(new) > URL_MAX and data:
            after = acts[i - 1]["id"]
            break
        data = new
    try:
        name = (await msg.BOT.me()).username
    except Exception:
        name = BOT_LINK[1:]
    q = {"k": token(me), "b": name, "t": data} | ({"m": 1} if after else {})
    return "app:" + urljoin(GIFT_URL, "hisobot.html") + "?" + urlencode(q), after


# ------------------------------------------------------------------ bekor qilish
@db.whole
async def take_back(bot, prizes, why) -> tuple:
    """Berilgan mukofotni qaytarib oladi: {uid: (yuan, oziq)}. Sarflab bo'lingani olinmaydi, hech kim minusga tushmaydi. (kishi, yuan, oziq)"""
    n = y = f = 0
    with db.source("admin"):
        for u, (yuan, food) in prizes.items():
            p = await game.get_player(u)
            if not p:
                continue
            yuan, food = min(yuan, max(0, int(p["yuan"]))), min(food, max(0, int(p["food"])))
            if yuan or food:
                await db.run("UPDATE players SET yuan=yuan-?, food=food-? WHERE user_id=?", yuan, food, u)
                await msg.notify(bot, u, f"↩️ {why}\nQaytarib olindi: <b>" + " va ".join([game.money(yuan)] * bool(yuan) + [game.food_str(food)] * bool(food)) + "</b>")
                n, y, f = n + 1, y + yuan, f + food
    return n, y, f


async def undo(bot, me, aid, back=False) -> tuple:
    """Bosh admin yordamchining ishini bekor qiladi: (natija matni, qo'shimcha tugmalar)."""
    a = await db.one("SELECT * FROM staff_acts WHERE id=?", aid)
    if not a:
        return "Bunday ish topilmadi.", []
    can, _ = await state(a)
    k, esc = a["kind"], game.esc
    if can & PAGE and not back:
        return "🚨 Bu bosqin tugagan. Nimalar qaytishini avval ko'rib oling:", [[("↩️ Bosqin oqibatini qaytarish", f"adm_iu:{a['ref']}")]]
    if not can & (BACK if back else UNDO):
        return "Buni bekor qilib bo'lmaydi: allaqachon bekor qilingan, tugagan yoki muddati o'tgan.", []
    if not await db.change("UPDATE staff_acts SET undone=? WHERE id=? AND undone<2", 2 if back else 1, aid) and k in ("promo", "quiz", "topic"):
        return "Bu ish allaqachon bekor qilingan.", []
    more = []
    if k in ("ban", "free"):
        await db.run("UPDATE players SET banned=? WHERE user_id=?", int(k == "free"), int(a["ref"]))
        done = f"<b>{esc(a['name'])}</b> " + ("blokdan chiqarildi" if k == "ban" else "yana bloklandi")
        more = [[("👤 O'yinchi kartasi", f"ap:{a['ref']}:view")]]
    elif k == "promo":
        pr = await db.one("SELECT * FROM promo WHERE code=?", a["ref"])
        await db.run("UPDATE promo SET uses_left=0 WHERE code=?", pr["code"])
        done = f"<code>{esc(pr['code'])}</code> to'xtatildi, endi hech kim ishlata olmaydi"
        if back:
            n, y, f = await take_back(bot, {u: (pr["yuan"], pr["food"]) for u in await promo_users(pr)}, f"{esc(pr['code'])} promokodi bekor qilindi.")
            done += f". {n} kishidan {game.money(y)} va {game.food_str(f)} qaytarib olindi"
    elif k == "quiz" and back:
        n, y, _ = await take_back(bot, {int(u): (x, 0) for u, x in json.loads(a["info"])}, "Quiz natijasi bekor qilindi.")
        done = f"quiz mukofoti {n} kishidan qaytarib olindi: {game.money(y)}"
    elif k == "quiz":
        quiz.stop()
        done = "quiz to'xtatildi. Berilgan javoblar bo'yicha mukofot chiqadi, uni ham hisobotdan qaytarib olsa bo'ladi"
    elif k == "topic":
        await db.set_setting("quiz_topics", a["ref"])
        done = "quiz mavzulari avvalgi holatiga qaytdi"
    else:
        n = await invasion.cancel(bot)
        done = "bosqin bekor qilindi" + (f", chegaradan {n} kishi uyga qaytdi" if n else "")
    await db.run("INSERT INTO admin_log(admin_id, text, created) VALUES(?,?,?)", me, "Yordamchi ishi bekor qilindi: " + re.sub(r"<[^>]+>", "", done), now())
    return "✅ " + done[0].upper() + done[1:] + ".", more


LINK = re.compile(r"^sa(\d{1,9})-([ut])-([a-z2-7]{8})$", re.ASCII)


async def answer(bot, me, payload) -> tuple:
    """Ilovadagi «Bekor qilish» bosildi: (matn, tugmalar)."""
    m = LINK.match(payload)
    if me not in ADMIN_IDS or not m or not hmac.compare_digest(m[3], token(me)):
        return "Bu havola ishlamaydi.", []
    text, rows = await undo(bot, me, int(m[1]), m[2] == "t")
    return text, rows + [[("📱 Hisobotni ochish", (await app(me))[0])], [("👮 Yordamchilar", "adm_st"), ("🛠 Admin panel", "adm")]]
