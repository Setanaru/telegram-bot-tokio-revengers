"""📡 Real-time view game: o'yindagi har bir pul, oziq va odam harakatini kuzatadi, xato va hiylani topadi.

Manba — db.EVENTS: bazadagi triggerlar o'yinchi hisobi o'zgargan zahoti yozib boradi, shuning uchun
yangi qo'shilgan tugmadan chiqqan pul ham kuzatuvdan chetda qolmaydi."""
import logging
import statistics
import time
import traceback
from collections import defaultdict, deque

from aiogram.exceptions import (TelegramForbiddenError, TelegramNetworkError, TelegramRetryAfter,
                                TelegramServerError)

from . import db, game, girls, msg
from .config import ADMIN_IDS, BOT_TOKEN
from .data import *  # noqa: F401,F403
from .tune import most, peak
from .progress import day_key, local

log = logging.getLogger(__name__)
esc, money, now = game.esc, game.money, game.now
HOUR, DAY = 3600, 86400
KEEP_DAYS = 7             # soatlik yozuvlar shuncha kun saqlanadi
LOCK_H = 24               # xato topilgan bo'lim o'yinchiga shuncha soat yopiladi
AUDIT_SEC = 300
GROW_MIN, GROW_TIMES = 5000, 3       # «jadal o'sish»: kuniga kamida shuncha ¥ va eng faollar o'rtachasidan 3 barobar
CLICKS_10M = 450          # 10 daqiqada shuncha bosish — dastur
STREET_MAX = ENERGY_MAX + 24 * 60 // ENERGY_MIN

# bo'lim: (nomi, turi, kuniga necha marta mukofot bo'lishi mumkin, bir martada eng ko'p ¥, bir martada eng ko'p 🍙)
# turi: earn — ishlab topilgan, move — bir joydan boshqasiga o'tgan yoki sovg'a qilingan (o'sish hisobiga kirmaydi). Admin o'zgartira oladigan chegaralar funksiya bilan berilgan
GAINS = {
    "income":  ("💴 Hudud daromadi", "earn", None, None, None),
    "tax":     ("🤝 Ittifoq solig'i", "earn", None, None, None),
    "war":     ("⚔️ Urush o'ljasi", "earn", None, None, None),
    "inv":     ("🚨 Bosqin o'ljasi", "earn", None, None, None),
    "quest":   ("📋 Vazifalar", "earn", None, None, None),
    "lvl":     ("⬆️ Daraja mukofoti", "earn", None, LEVEL_REWARD_MAX, 0),
    "ref":     ("📨 Do'st taklifi", "earn", None, lambda: REF_REWARD[0], lambda: REF_REWARD[1]),
    "gift":    ("🎁 Kunlik sovg'a", "earn", 1, max(y for y, _ in LOGIN_GIFTS), max(f for _, f in LOGIN_GIFTS)),
    "mission": ("💼 Ishlar", "earn", lambda: peak("MISSION_DAILY") * len(MISSIONS) + MISSION_SLOTS[-1][1],
                max(m["yuan"][1] for m in MISSIONS.values()), max(m["food"] for m in MISSIONS.values())),
    "arena":   ("🥊 Arena", "earn", lambda: peak("ARENA_DAILY"), ARENA_WIN[0], 0),
    "work":    ("🔨 Kunlik ish", "earn", DAY // WORK_COOLDOWN, WORK_MAX, 0),
    "street":  ("🌃 Ko'cha sarguzashti", "earn", STREET_MAX, None, None),       # eng katta mukofot startup() da voqealardan olinadi
    "race":    ("🏁 Tungi poyga", "earn", lambda: peak("RACE_DAILY"), max(RACE_PRIZES), 0),
    "fest":    ("🏮 Festival", "earn", len(FESTIVALS), FEST_YUAN[1], FEST_FOOD[1]),
    "night":   ("🎬 Mavsum kechasi", "earn", None, max(CUP_PRIZES[0], TWIST_PRIZE), 0),
    "qamal":   ("🏴 Qamal", "earn", None, QAMAL_SIZE[1] * QAMAL_FRONTS * QAMAL_POT * QAMAL_FULL, 0),
    "twin":    ("🎴 Takror personaj yoki qiz", "earn", None, HERO_TWIN_YUAN, 0),
    "vipday":  ("👑 VIP kunlik sovg'a", "earn", 1, lambda: peak("VIP_DAILY_YUAN"), lambda: peak("VIP_DAILY_FOOD")),
    "quiz":    ("🧠 Quiz", "earn", None, QUIZ_PRIZE_MAX, 0),
    "week":    ("🏆 Hafta mukofoti", "earn", 1, max(WEEK_PRIZES), 0),
    "food":    ("🍙 Oziq bozori", "earn", None, None, None),
    "tribute": ("👑 Don darbarligi", "move", None, None, None),
    "market":  ("🏘 Ko'cha savdosi", "move", None, None, None),
    "loan":    ("💳 Kredit", "move", None, None, None),
    "dep":     ("📈 Omonat", "move", None, None, None),
    "promo":   ("🎟 Promokod", "move", None, None, None),
    "casino":  ("🎰 Kazino", "move", lambda: peak("CASINO_DAILY"), 5 * CASINO_STAKES[-1], 0),
    "giveaway": ("🎮 O'yinli sovg'a", "move", None, None, None),
    "pack":    ("💎 VIP pack", "move", None, None, None),
    "admin":   ("🛠 Admin", "move", None, None, None),
    "season":  ("♻️ Yangi mavsum", "move", None, None, None),
    "reg":     ("🆕 Ro'yxatdan o'tish", "move", None, None, None),
    "kisaki":  ("🐍 Kisaki yordami", "move", None, None, None),
    "watch":   ("📡 Kuzatuv tuzatishi", "move", None, None, None),
}
TITLES_OUT = {"recruit": "👥 Odam yollash", "bike": "🏍 Mototsikl", "bed": "🛏 Palata", "heal": "🏥 Davolash", "bail": "⛓ Garov",
              "build": "🏗 Ko'cha qurilishi", "train": "🏋️ Mashg'ulot", "spy": "🕵️ Razvedka", "rename": "✏️ Nom almashtirish",
              "hunger": "🍚 To'da ovqati", "bank": "🏦 Bank", "safe": "🔐 Safe", "attack": "🏍 Hujumga chiqish", "ally": "🤝 Ittifoq yaratish"}
# tugma boshi -> bo'lim
BUTTONS = {
    "collect": "income", "income": "income", "tay": "income", "qclaim": "quest", "quests": "quest", "gift": "gift",
    "ms": "mission", "miss": "mission", "arena": "arena", "arenago": "arena", "work": "work", "st": "street", "street": "street",
    "race": "race", "rc": "race", "fest": "fest", "vd": "vipday", "promo": "promo", "food": "food", "fs": "food", "fb": "food", "fq": "food", "uq": "recruit", "bq": "bike",
    "mk": "market", "mb": "market", "mv": "market", "ts": "market", "tp": "market", "bank": "bank", "bk": "bank", "cz": "casino",
    "buyu": "recruit", "shop_u": "recruit", "buyb": "bike", "shop_b": "bike", "bed": "bed", "heal": "heal", "bail": "bail",
    "tup": "build", "trp": "build", "bar": "build", "barr": "build", "tr": "train", "train": "train",
    "sp": "spy", "spg": "spy", "spl": "spy", "spv": "spy", "spr": "spy", "spf": "spy", "rn": "rename", "rename": "rename",
    "war": "attack", "go": "attack", "wt": "attack", "wg": "attack", "ac": "attack", "wf": "attack", "wsearch": "attack",
    "hx": "train", "sg": "train", "inv": "inv", "ib": "inv", "ibr": "inv",
}
STATES = {"Player:promo": "promo", "Player:bank": "bank", "Player:price": "market", "Player:spy": "spy", "Player:rename": "rename"}
LOCK_OF = {"loan": "bank", "dep": "bank", "safe": "bank", "tax": "income"}      # manba -> yopiladigan bo'lim
LOCKABLE = ["income", "quest", "gift", "mission", "arena", "street", "race", "fest", "vipday", "promo", "food", "market", "bank", "casino",
            "recruit", "bike", "bed", "heal", "bail", "build", "train", "spy", "attack", "inv", "work", "rename"]
FIELDS = ("yin", "yout", "fin", "fout", "xp", "goods", "n")
CHECKED = ("limit", "income", "goods")
GOODS_OK = {"recruit", "bike", "pack", "admin", "season", "reg", "kisaki"}      # odam yoki mototsikl shu yerlardan kelishi mumkin

DAYS: dict[tuple, list] = {}               # (uid, src) -> bugungi jami
PENDING: dict[tuple, list] = {}            # (uid, soat, src) -> bazaga hali yozilmagan
FEED: deque = deque(maxlen=60)             # jonli lenta
CLICKS: dict[int, deque] = {}
LOCKS: dict[tuple, int] = {}               # (uid yoki 0, bo'lim) -> qachongacha (0 — cheksiz)
MUTED: dict[tuple, float] = {}             # admin «xato emas» degan (uid, src) — bir kun tekshirilmaydi
ERRORS: deque = deque(maxlen=200)
_day = ""
_audit_at = 0.0
_goods_bad: set = set()


def title(src) -> str:
    return GAINS[src][0] if src in GAINS else TITLES_OUT.get(src, f"«{esc(src)}» tugmasi")


# ------------------------------------------------------------------ middleware uchun
def src_of(data=None, text=None, state=None) -> str:
    """Bosilgan tugma yoki yozilgan xabar qaysi bo'limga tegishli."""
    if data is not None:
        head = data.split(":")[0]
        if head.startswith("adm") or head in ("ap", "vok", "vno", "pmdel", "mottodel", "allydel", "rt", "st_ban"):
            return "admin"
        return BUTTONS.get(head, head)
    if (text or "").split("@")[0].split()[:1] == ["/promo"]:
        return "promo"
    if (state or "").startswith("Admin:"):
        return "admin"
    return STATES.get(state or "", "xabar")


def click(uid):
    CLICKS.setdefault(uid, deque(maxlen=600)).append(time.time())
    key = (uid, int(time.time()) // HOUR, "~click")
    PENDING.setdefault(key, [0] * 7)[6] += 1


def locked(uid, src) -> bool:
    src = LOCK_OF.get(src, src)
    for key in ((uid, src), (0, src)):
        until = LOCKS.get(key)
        if until is not None and (until == 0 or until > time.time()):
            return True
    return False


async def set_lock(uid, src, hours=0):
    src = LOCK_OF.get(src, src)
    until = now() + hours * HOUR if hours else 0
    LOCKS[uid, src] = until
    await db.run("INSERT OR REPLACE INTO locks(user_id, src, until) VALUES(?,?,?)", uid, src, until)


async def unlock(uid, src):
    src = LOCK_OF.get(src, src)
    LOCKS.pop((uid, src), None)
    await db.run("DELETE FROM locks WHERE user_id=? AND src=?", uid, src)


LIVE: dict = {}           # admin -> jonli sahifani yangilab turgan vazifa


def stop_live(uid):
    """Admin boshqa tugmani bossa, jonli sahifa o'zini yangilashni to'xtatadi."""
    task = LIVE.pop(uid, None)
    if task:
        task.cancel()


# ------------------------------------------------------------------ xatolar (loglardan)
class ErrorCatcher(logging.Handler):
    """Bot kodidagi xatolarni ushlaydi: qayerda, kimda va necha marta bo'lgani admin paneliga chiqadi."""
    QUIET = (TelegramNetworkError, TelegramRetryAfter, TelegramServerError, TelegramForbiddenError)

    def __init__(self):
        super().__init__(logging.ERROR)

    def emit(self, r):
        try:
            if r.exc_info and r.exc_info[1]:
                e = r.exc_info[1]
                if isinstance(e, self.QUIET) or "query is too old" in str(e):
                    return
                frames = traceback.extract_tb(e.__traceback__)
                ours = [f for f in frames if "/bot/" in f.filename.replace("\\", "/") and "site-packages" not in f.filename] or frames
                at = f"{ours[-1].filename.replace(chr(92), '/').rsplit('/', 1)[-1]}:{ours[-1].lineno}" if ours else r.name
                trace = "".join(traceback.format_exception(e))[-3000:]
                ERRORS.append((at, type(e).__name__, str(e)[:200], trace, db.WHO.get(), db.SRC.get()))
            elif "Conflict" in r.getMessage():
                ERRORS.append(("token", "Conflict", "Bot tokeni ikki joyda bir vaqtda ishlayapti (boshqa hosting yoki kompyuter).", "", 0, ""))
        except Exception:       # kuzatuvchi hech qachon o'yinni to'xtatmasin
            pass


_catcher = ErrorCatcher()


# ------------------------------------------------------------------ signallar
async def signal(kind, key, level, text, uid=0, src="", trace="", yuan=0, food=0, done=0, push=True):
    """Bir xil muammo bitta signal bo'ladi (soni oshadi). Yangi signal raqami yoki None."""
    ts = now()
    old = await db.one("SELECT * FROM signals WHERE key=? AND (done=0 OR last>?) ORDER BY id DESC LIMIT 1", key,
                       ts - (HOUR if kind == "err" else DAY))
    if old:
        await db.run("UPDATE signals SET n=n+1, last=?, text=?, yuan=" + ("MAX(yuan,?)" if kind in ("income", "goods") else "yuan+?")
                     + ", food=food+? WHERE id=?",
                     ts, text if kind not in ("limit", "fix") and not old["done"] else old["text"], yuan, food, old["id"])
        return None
    sid = await db.run("INSERT INTO signals(kind, key, level, user_id, src, text, trace, at, last, yuan, food, done) "
                       "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", kind, key, level, uid, src, text, trace, ts, ts, yuan, food, done)
    if push and await db.get_setting("rt_push", "1") == "1":
        from .ui import kb
        for a in ADMIN_IDS:
            await msg.notify(msg.BOT, a, f"📡 {level} {text}", kb([[("🔍 Ko'rish", f"rt:al:{sid}"), ("📡 Jonli kuzatuv", "rt")]]))
    return sid


async def gang(uid) -> str:
    return esc(await db.val("SELECT gang FROM players WHERE user_id=?", uid) or f"#{uid}")


@db.tagged("watch")
@db.whole
async def take_back(sid) -> tuple:
    """Signaldagi ortiqcha pul va oziqni qaytarib oladi (bori yetganicha). (yuan, oziq)"""
    s = await db.one("SELECT * FROM signals WHERE id=?", sid)
    y, f = s["yuan"] - s["took_yuan"], s["food"] - s["took_food"]
    got = {"yuan": 0, "food": 0}
    for name, need, cols in (("yuan", y, ("yuan", "safe")), ("food", f, ("food", "stock"))):
        for col in cols:
            p = await game.get_player(s["user_id"])
            k = min(need - got[name], int(p[col])) if p else 0
            if k > 0 and await db.change(f"UPDATE players SET {col}={col}-? WHERE user_id=? AND {col}>=?", k, s["user_id"], k):
                got[name] += k
    if got["yuan"] or got["food"]:
        await db.run("UPDATE signals SET took_yuan=took_yuan+?, took_food=took_food+? WHERE id=?", got["yuan"], got["food"], sid)
    return got["yuan"], got["food"]


@db.tagged("watch")
@db.whole
async def give_back(sid):
    """«Xato emas»: olingani qaytariladi, bo'lim ochiladi, bir kun shu bo'yicha tekshirilmaydi."""
    s = await db.one("SELECT * FROM signals WHERE id=?", sid)
    if await db.change("UPDATE signals SET done=1, last=?, took_yuan=0, took_food=0 WHERE id=? AND took_yuan=? AND took_food=?",
                       now(), sid, s["took_yuan"], s["took_food"]) and (s["took_yuan"] or s["took_food"]):
        await db.run("UPDATE players SET yuan=yuan+?, food=food+? WHERE user_id=?", s["took_yuan"], s["took_food"], s["user_id"])
    if s["src"] and s["kind"] in CHECKED:
        MUTED[s["user_id"], s["src"]] = time.time() + DAY
        await unlock(s["user_id"], s["src"])
    return s


async def refund_false(bot):
    """2026-12-29: bekor qilingan bosqindan qaytgan odamlar «tekin odam» deb noto'g'ri belgilangan edi. Olingan pul qaytadi, signal yopiladi."""
    async def fix(s):
        await give_back(s["id"])
        if s["took_yuan"]:
            await msg.notify(bot, s["user_id"], f"✅ Admin tekshirdi: hammasi joyida. Adashib olingan {money(s['took_yuan'])} qaytarildi. Uzr!")
    await db.each("noto'g'ri signal", await db.all("SELECT * FROM signals WHERE kind='goods' AND src='?' AND at BETWEEN 1798549200 AND 1798675200 AND (done=0 OR took_yuan>0)"), fix)


# ------------------------------------------------------------------ har harakatni tekshirish
def _excess(src, dy, df, n):
    """Shu mukofotning o'yin qoidasidan ortiq qismi: (sabab, yuan, oziq) yoki None."""
    spec = GAINS.get(src)
    if spec is None:
        return "bu joydan pul yoki oziq kelishi umuman mumkin emas", max(0, dy), max(0, df)
    cap, ymax, fmax = (x() if callable(x) else x for x in spec[2:])
    if cap is not None and n > cap + 1:         # +1 — yarim tunda boshlangan ish ertasiga tugashi mumkin
        return f"bir kunda {cap} martadan ko'p mukofot olindi", max(0, dy), max(0, df)
    over_y = max(0, dy - ymax) if ymax is not None else 0
    over_f = max(0, df - fmax) if fmax is not None else 0
    if over_y or over_f:
        return "bir martada beriladigan mukofotdan ko'p olindi", over_y, over_f
    if src == "food":           # narx: arzon olib qimmat sotib bo'lmasligi kerak
        if dy > 0 and df < 0 and dy > -df * FOOD_SELL_PRICE / FOOD_LOT + 1:
            return "oziq belgilangan narxdan qimmat sotildi", int(dy + df * FOOD_SELL_PRICE / FOOD_LOT), 0
        if df > 0 and -dy < df * FOOD_BUY_PRICE / FOOD_LOT - 1:
            return "oziq belgilangan narxdan arzon olindi", 0, int(df + dy * FOOD_LOT / FOOD_BUY_PRICE)
    return None


def drain():
    """Yig'ilgan harakatlarni hisoblagichlarga o'tkazadi. ({(uid, src): [sabab, yuan, oziq]}, savdolar)"""
    global _day
    bad, sales = {}, []
    while db.EVENTS:
        e = db.EVENTS.popleft()
        if e[0] == "sale":
            sales.append(e[2])
            continue
        if e[0] == "t":
            FEED.append((e[1], e[2], f"🏴 {esc(e[3])} ko'chasini oldi"))
            continue
        _, at, uid, dy, df, dx, goods, src = e
        day = day_key(at)
        if day != _day:
            _day = day
            DAYS.clear()
        # oziq kasr son: mayda qoldiq — harakat emas
        gain = dy > 0 or df >= 1
        for box in (DAYS.setdefault((uid, src), [0] * 7), PENDING.setdefault((uid, int(at) // HOUR, src), [0] * 7)):
            for i, v in enumerate((max(0, dy), max(0, -dy), max(0, df), max(0, -df), dx, goods, int(gain))):
                box[i] += v
        if gain and MUTED.get((uid, src), 0) < time.time():
            hit = _excess(src, dy, df, DAYS[uid, src][6])
            if hit:
                b = bad.setdefault((uid, src), [hit[0], 0, 0])
                b[1] += int(hit[1])
                b[2] += int(hit[2])
        if src != "hunger" and (dy or df >= 1 or goods):
            parts = ([f"{'+' if dy > 0 else '−'}{money(abs(dy))}"] if dy else []) + ([f"{'+' if df > 0 else '−'}{int(abs(df))} 🍙"] if abs(df) >= 1 else [])
            if parts or src != "recruit":
                FEED.append((at, uid, f"{' '.join(parts) or '+odam/moto'} · {title(src)}"))
    return bad, sales


async def flush():
    if PENDING:
        box = dict(PENDING)
        PENDING.clear()
        try:
            await db.many(f"INSERT INTO flow(user_id, hour, src, {', '.join(FIELDS)}) VALUES(?,?,?,?,?,?,?,?,?,?) "
                          "ON CONFLICT(user_id, hour, src) DO UPDATE SET " + ", ".join(f"{c}={c}+excluded.{c}" for c in FIELDS), [(*k, *[int(x) for x in v]) for k, v in box.items()])
        except BaseException:           # yozilmadi: hisob yo'qolmasin, keyingi safar yoziladi
            for k, v in box.items():
                PENDING[k] = [a + b for a, b in zip(v, PENDING.get(k, [0] * 7))]
            raise


@db.whole
async def handle_bad(bad):
    """Qoida buzilgan: ortiqchasi qaytariladi, bo'lim shu o'yinchiga yopiladi, admin xabar oladi."""
    auto = await db.get_setting("rt_auto", "1") == "1"
    for (uid, src), (why, y, f) in bad.items():
        who, known = await gang(uid), src in GAINS
        text = (f"<b>{'Xatodan foydalanish' if known else 'Notanish joydan pul'}</b>\n🏴 {who} — {title(src)}\nSabab: {why}.")
        extra = f"\nOrtiqcha: {money(y)}" + (f", {f} 🍙" if f else "")
        key = f"limit:{uid}:{src}"
        sid = await signal("limit", key, "🔴", text, uid, src, yuan=y, food=f, push=False)
        first = sid is not None
        sid = sid or await db.val("SELECT id FROM signals WHERE key=? AND done=0 ORDER BY id DESC LIMIT 1", key)
        if not sid:
            continue
        # notanish joy — balki yangi qo'shilgan bo'lim: uni faqat admin hal qiladi
        acted = auto and known and uid not in ADMIN_IDS
        if acted:
            ty, tf = await take_back(sid)
            if first:
                await set_lock(uid, src, LOCK_H)
                if LOCK_OF.get(src, src) in LOCKABLE:
                    text += f"\n\n✅ Avtomatik: ortiqchasi qaytarib olindi, bo'lim unga {LOCK_H} soatga yopildi."
                else:
                    text += "\n\n✅ Avtomatik: ortiqchasi qaytarib olindi."
            if ty or tf:
                await msg.notify(msg.BOT, uid, f"📡 {title(src)} bo'limida texnik xato topildi. Ortiqcha berilgan {money(ty)}"
                                               + (f" va {tf} 🍙" if tf else "") + " qaytarib olindi, admin tekshiryapti.\n"
                                               "Xato siz tomonda bo'lmasa, hammasi tiklanadi.")
        if first:
            await db.run("UPDATE signals SET text=? WHERE id=?", text, sid)
            if await db.get_setting("rt_push", "1") == "1":
                from .ui import kb
                for a in ADMIN_IDS:
                    await msg.notify(msg.BOT, a, f"📡 🔴 {text}{extra}", kb([[("🔍 Ko'rish va hal qilish", f"rt:al:{sid}")]]))


@db.whole
async def check_sales(sales):
    """Har savdodan keyin: narxi, o'sha ikki to'daning oldingi savdolari va har bir tomonning oxirgi kunlardagi odati."""
    for s in sales:
        a, b, k = s["seller"], s["buyer"], s["price"] / max(1, s["value"])
        past = await db.all("SELECT * FROM sales WHERE day>? AND id<=? ORDER BY id", day_key(time.time() - SALE_DAYS * DAY), s["sid"])
        pair = [r for r in past if {r["seller"], r["buyer"]} == {a, b}]
        why = [f"ko'cha qiymatidan {k:.1f} barobar qimmat sotildi" if k >= SALE_HIGH else "",
               "ko'cha suv tekiniga berildi" if k <= SALE_LOW else "",
               f"shu ikki to'da {SALE_DAYS} kunda {len(pair)} marta savdo qildi" if len(pair) >= SALE_PAIR else "",
               "ko'cha yaqindagina shu odamniki edi — sotib, qaytarib oldi"
               if any(r["territory_id"] == s["tid"] and r["seller"] == b for r in past) else ""]
        why = [w for w in why if w]
        if why:
            await signal("sale", f"sale:{min(a, b)}:{max(a, b)}:{day_key()}", "🟠",
                         f"<b>Shubhali savdo</b>\n🏴 {await gang(a)} → {await gang(b)}\n{esc(s['street'])}: {money(s['price'])} "
                         f"(qiymati ~{money(s['value'])})\nSabab: {'; '.join(why)}. Bitta odamning ikki akkaunti bo'lishi mumkin.",
                         a if k > 1 else b, "market")
        for uid in (a, b):
            await check_trader(uid, [r for r in past if uid in (r["seller"], r["buyer"])])


async def check_trader(uid, deals):
    """Bitta sardor bir necha akkaunt bilan kunma-kun savdo qilib pul yig'yaptimi."""
    gain = {r["id"]: (r["price"] - r["value"]) * (1 if r["seller"] == uid else -1) for r in deals}
    won = [r for r in deals if gain[r["id"]] >= r["value"] * .4]      # bozordagi odatiy savdolashuv hisobga olinmaydi
    days = len({r["day"] for r in deals})
    why = [f"{days} xil kunda savdo qildi" if days >= SALE_ACTIVE else "",
           f"{len(won)} ta savdodan foyda ko'rdi: qimmat sotgan yoki arzon olgan" if len(won) >= SALE_GAIN else ""]
    why = [w for w in why if w]
    if not why:
        return
    total = sum(gain.values())
    lines = []
    for r in deals[-14:]:
        sold = r["seller"] == uid
        lines.append(f"• {local(r['at']).strftime('%d.%m')} {'sotdi →' if sold else 'oldi ←'} {await gang(r['buyer'] if sold else r['seller'])}: "
                     f"{money(r['price'])} (qiymati ~{money(r['value'])})")
    await signal("sale", f"sale:t:{uid}:{day_key()}", "🔴" if len(won) >= SALE_GAIN else "🟠",
                 f"<b>Takroriy savdo</b>\n🏴 {await gang(uid)} — oxirgi {SALE_DAYS} kun\nSabab: {'; '.join(why)}.\n"
                 f"Qiymatga nisbatan jami: {'+' if total > 0 else ''}{money(total)}\n" + "\n".join(lines)
                 + "\nBir odam bir necha akkauntdan pul yig'ayotgan bo'lishi mumkin.", uid, "market")


async def check_errors():
    while ERRORS:
        at, name, text, trace, uid, src = ERRORS.popleft()
        if BOT_TOKEN:
            trace, text = trace.replace(BOT_TOKEN, "***"), text.replace(BOT_TOKEN, "***")
        where = f"\n👤 {await gang(uid)}" if uid else ""
        await signal("err", f"err:{at}:{name}", "🔴", f"<b>Botda xato</b>\n📍 <code>{esc(at)}</code> — {esc(name)}\n{esc(text)}{where}"
                     + (f"\nBo'lim: {title(src)}" if src and src not in ("?", "tick", "xabar") else ""), uid, src, trace)


# ------------------------------------------------------------------ davriy tekshiruv
# (nomi, tuzatish so'rovi)
REPAIRS = [
    ("pul manfiy bo'lib qolgan", "UPDATE players SET yuan=0 WHERE yuan<0"),
    ("safe manfiy bo'lib qolgan", "UPDATE players SET safe=0 WHERE safe<0"),
    ("oziq manfiy bo'lib qolgan", "UPDATE players SET food=0 WHERE food<0"),
    ("ombor manfiy bo'lib qolgan", "UPDATE players SET stock=0 WHERE stock<0"),
    ("mashg'ulot darajasi chegaradan oshgan",
     f"UPDATE players SET tr_atk=MIN(tr_atk,{max(TRAIN_COST)}), tr_def=MIN(tr_def,{max(TRAIN_COST)}) WHERE tr_atk>{max(TRAIN_COST)} OR tr_def>{max(TRAIN_COST)}"),
    ("palatalar chegaradan oshgan", f"UPDATE players SET beds={MAX_BEDS} WHERE beds>{MAX_BEDS}"),
    ("ko'cha darajasi chegaradan oshgan", f"UPDATE territories SET level={MAX_LEVEL} WHERE level>{MAX_LEVEL}"),
    ("ko'cha zarari noto'g'ri", "UPDATE territories SET damage=MIN(100, MAX(0, damage)) WHERE damage<0 OR damage>100"),
    ("qo'riqchi egasiz ko'chada qolib ketgan",
     "UPDATE members SET status='home', territory_id=NULL, until=NULL WHERE status='guard' AND NOT EXISTS "
     "(SELECT 1 FROM territories t WHERE t.id=members.territory_id AND t.owner_id IS NOT NULL)"),
    ("qo'riqchi begona ko'chada qolib ketgan",
     "UPDATE members SET status='home', territory_id=NULL, until=NULL WHERE status='guard' AND EXISTS "
     "(SELECT 1 FROM territories t JOIN players o ON o.user_id=t.owner_id JOIN players p ON p.user_id=members.owner_id "
     "WHERE t.id=members.territory_id AND o.user_id!=p.user_id AND COALESCE(o.commander_id, -1)!=COALESCE(p.commander_id, -2))"),
    ("bozorda egasi almashgan e'lon qolgan",
     "DELETE FROM market WHERE NOT EXISTS (SELECT 1 FROM territories t WHERE t.id=market.territory_id AND t.owner_id=market.seller)"),
]


@db.tagged("watch")
async def repair() -> list:
    """Bazadagi noto'g'ri holatlarni tuzatadi."""
    out = []
    for name, q in REPAIRS:
        n = await db.change(q)
        if n > 0:
            out.append(f"{name}: {n} ta")
            await signal("fix", f"fix:{name}:{day_key()}", "🔧", f"<b>Avtomatik tuzatildi</b>\n{name[0].upper() + name[1:]} — {n} ta.", done=1)
    for r in await db.all("SELECT owner_id u, COUNT(*) c FROM territories WHERE owner_id IS NOT NULL GROUP BY owner_id HAVING c>?", most("MAX_TERRITORIES")):
        await signal("streets", f"streets:{r['u']}", "🔴", f"<b>Hudud chegarasi buzilgan</b>\n🏴 {await gang(r['u'])}: {r['c']} ta ko'cha "
                     f"(chegara {MAX_TERRITORIES} ta).", r["u"])
    return out


async def state() -> dict:
    """Har o'yinchining hozirgi holati: {uid: {...}}"""
    units = "CASE m.type " + " ".join(f"WHEN '{k}' THEN {u['price']}" for k, u in UNITS.items()) + " END"
    bikes = "+".join(f"p.bikes_{k}*{b['price']}" for k, b in BIKES.items())
    out = {}
    for r in await db.all(
            f"SELECT p.user_id, p.gang, p.created, p.xp, p.yuan+p.safe money, {bikes} bikes, p.vip_until, COALESCE(m.n,0) people, "
            "COALESCE(m.v,0) units, CAST(COALESCE(m.pw,0) AS INTEGER) power, "
            "COALESCE((SELECT SUM(CASE kind WHEN 'dep' THEN amount ELSE -due END) FROM bank b WHERE b.user_id=p.user_id),0) bank "
            f"FROM players p LEFT JOIN (SELECT owner_id, COUNT(*) n, SUM({units}) v, SUM({game.POWER_SQL}) pw FROM members m GROUP BY owner_id) m "
            "ON m.owner_id=p.user_id WHERE p.banned=0 AND p.boss=0"):
        out[r["user_id"]] = r | {"streets": 0, "rate": 0, "worth": r["money"] + r["bikes"] + r["units"] + r["bank"]}
    crew = {}
    for g in await db.all("SELECT user_id, key, lvl FROM girls"):
        crew.setdefault(g["user_id"], {})[g["key"]] = g["lvl"]
    for t in await db.all("SELECT t.owner_id, t.level, t.tier, t.special, t.damage FROM territories t WHERE t.owner_id IS NOT NULL"):
        p = out.get(t["owner_id"])
        if p:
            p["streets"] += 1
            p["rate"] += int(game.rate(t | {"damage": 0}) * (1 + girls.total(crew.get(t["owner_id"], {}), "income") / 100))
            p["worth"] += game.territory_value(t)
    return out


async def snapshot():
    st, hour = await state(), now() // HOUR
    await db.many("INSERT INTO snap(user_id, hour, worth, money, people, power, xp, streets, rate) VALUES(?,?,?,?,?,?,?,?,?) "
                  "ON CONFLICT(user_id, hour) DO UPDATE SET worth=excluded.worth, money=excluded.money, people=excluded.people, "
                  "power=excluded.power, xp=excluded.xp, streets=excluded.streets, rate=MAX(rate, excluded.rate)",
                  [(u, hour, s["worth"], s["money"], s["people"], s["power"], s["xp"], s["streets"], s["rate"]) for u, s in st.items()])
    return st


async def growth(hours=24, st=None) -> list:
    """Kim qancha o'sgan: boylik (pul + odam + moto + ko'cha), sovg'a va packlar chiqarib tashlangan."""
    st, hour = st or await state(), now() // HOUR
    base = {r["user_id"]: r for r in await db.all(
        "SELECT s.* FROM snap s JOIN (SELECT user_id, MIN(hour) h FROM snap WHERE hour>=? AND hour<? GROUP BY user_id) x "
        "ON x.user_id=s.user_id AND x.h=s.hour", hour - hours, hour)}
    move = [k for k, v in GAINS.items() if v[1] == "move" and k not in ("market", "loan", "dep", "season")]
    gifts = defaultdict(int)
    for r in await db.all(f"SELECT user_id, hour, yin-yout+goods y FROM flow WHERE hour>? AND src IN ({','.join('?' * len(move))})", hour - hours, *move):
        if r["user_id"] in base and r["hour"] > base[r["user_id"]]["hour"]:     # surat o'z soatidagi sovg'alarni o'z ichiga olgan
            gifts[r["user_id"]] += r["y"]
    rows = []
    for u, s in st.items():
        b = base.get(u)
        if b:
            rows.append({"user_id": u, "gang": s["gang"], "worth": s["worth"], "up": s["worth"] - b["worth"] - gifts[u],
                         "people": s["people"] - b["people"], "power": s["power"] - b["power"], "xp": s["xp"] - b["xp"],
                         "hours": hour - b["hour"]})
    rows.sort(key=lambda r: -r["up"])
    return rows


async def sources(uid, hours=24, col="yin") -> list:
    return await db.all(f"SELECT src, SUM({col}) y, SUM(n) n FROM flow WHERE user_id=? AND hour>=? AND src NOT LIKE '~%' "
                        f"GROUP BY src HAVING y>0 ORDER BY y DESC", uid, now() // HOUR - hours)


async def check_growth(st):
    rows = await growth(24, st)
    ups = [r["up"] for r in rows if r["up"] > 0]
    for i, r in enumerate(rows[:5]):
        rest = ups[:i] + ups[i + 1:]
        usual = statistics.mean(rest[:10]) if len(rest) >= 3 else None
        if usual is None or r["up"] < max(GROW_MIN, GROW_TIMES * usual):
            continue
        top = await sources(r["user_id"])
        total = sum(x["y"] for x in top) or 1
        await signal("grow", f"grow:{r['user_id']}:{day_key()}", "📈",
                     f"<b>Jadal ko'tarilish</b>\n🏴 {esc(r['gang'])}: {r['hours']} soatda +{money(r['up'])} boylik — "
                     f"boshqa faollardan {r['up'] / max(1, usual):.1f} barobar tez.\n\nPul qayerdan:\n"
                     + "\n".join(f"• {title(x['src'])}: {money(x['y'])} ({x['y'] * 100 // total}%)" for x in top[:4]), r["user_id"])


async def check_income(st):
    """Hududdan bir kunda chiqishi mumkin bo'lganidan ko'p pul olinganmi."""
    ts = now()
    rates = {r["user_id"]: r["r"] for r in await db.all("SELECT user_id, MAX(rate) r FROM snap WHERE hour>=? GROUP BY user_id", ts // HOUR - 48)}
    x2 = 2 if int(await db.get_setting("x2_until", 0) or 0) > ts - 2 * DAY else 1
    clock = local(ts)
    span = clock.hour + clock.minute / 60 + peak("VIP_CAP_HOURS")       # bugungi soatlar + kechadan yig'ilib turgani
    for (uid, src), v in list(DAYS.items()):
        if src != "income" or MUTED.get((uid, src), 0) > time.time():
            continue
        limit = max(rates.get(uid, 0), st.get(uid, {}).get("rate", 0)) * (1 + peak("VIP_INCOME_BONUS")) * x2 * span * 1.1 + 1000
        if v[0] > limit:
            await signal("income", f"income:{uid}:{day_key()}", "🟠",
                         f"<b>Daromad juda ko'p</b>\n🏴 {await gang(uid)}: bugun hududlardan {money(v[0])} yig'di, "
                         f"hududlari esa ko'pi bilan {money(limit)} bera oladi.", uid, src, yuan=int(v[0] - limit))


async def check_goods():
    """Jangchi va mototsikl to'langan puldan ko'p kelmaganmi (ikki tekshiruvda ham tasdiqlansa)."""
    global _goods_bad
    found = set()
    for (uid, src), v in list(DAYS.items()):
        if not v[5] or MUTED.get((uid, src), 0) > time.time():
            continue
        free = v[5] if src not in GOODS_OK else v[5] - v[1] if src in ("recruit", "bike") else 0
        if free > 0 and src in ("recruit", "bike"):         # support girl chegirmasi bilan olgan — tekin emas
            cut = await db.val("SELECT save FROM players WHERE user_id=?", uid) or 0
            free = int(v[5] * (100 - cut) / 100) - v[1]
        if free <= 0:
            continue
        found.add((uid, src))
        if (uid, src) in _goods_bad:
            await signal("goods", f"goods:{uid}:{src}:{day_key()}", "🔴",
                         f"<b>Tekin odam yoki mototsikl</b>\n🏴 {await gang(uid)} — {title(src)}\n"
                         f"To'lanmagan qismi: {money(free)}lik.", uid, src, yuan=int(free))
    _goods_bad = found


async def check_robots():
    ts = time.time()
    for uid, q in list(CLICKS.items()):
        if not q or q[-1] < ts - HOUR:
            CLICKS.pop(uid, None)
            continue
        if uid in ADMIN_IDS:
            continue
        last10 = sum(1 for t in q if t > ts - 600)
        gaps = [b - a for a, b in zip(list(q)[-61:], list(q)[-60:])]
        why = f"10 daqiqada {last10} marta bosdi" if last10 >= CLICKS_10M else ""
        if not why and len(gaps) == 60 and .3 < statistics.mean(gaps) < 120 and statistics.pstdev(gaps) < .05 * statistics.mean(gaps):
            why = f"60 marta ketma-ket bir xil oraliqda ({statistics.mean(gaps):.1f} soniya) bosdi"
        if why:
            await signal("robot", f"robot:{uid}:{day_key()}", "🟠", f"<b>Avto-bosuvchi dastur bo'lishi mumkin</b>\n🏴 {await gang(uid)} {why}.", uid)
    hour = int(ts) // HOUR
    for r in await db.all("SELECT user_id, COUNT(*) c FROM flow WHERE src='~click' AND hour>? GROUP BY user_id HAVING c>=23", hour - 24):
        if r["user_id"] not in ADMIN_IDS:
            await signal("night", f"night:{r['user_id']}:{day_key()}", "🟠", f"<b>Umuman uxlamayapti</b>\n🏴 {await gang(r['user_id'])} oxirgi 24 soatning "
                         f"{r['c']} soatida o'ynagan. Dastur yoki akkauntni bir necha kishi o'ynayotgan bo'lishi mumkin.", r["user_id"])


async def audit() -> list:
    """To'liq tekshiruv: bazani tuzatish, surat olish, o'sish, daromad, tekin odam va dasturlar."""
    fixed = await repair()
    st = await snapshot()
    await check_growth(st)
    await check_income(st)
    await check_goods()
    await check_robots()
    return fixed


async def pulse():
    """Yengil qism: yangi harakatlarni o'qib, qoidabuzarlikni darrov to'xtatadi."""
    bad, sales = drain()
    await flush()
    await handle_bad(bad)
    await check_sales(sales)
    await check_errors()


async def tick(bot):
    global _audit_at
    await pulse()
    ts = time.time()
    if not 0 <= ts - _audit_at < AUDIT_SEC:
        _audit_at = ts
        await audit()
        old = int(ts) // HOUR - KEEP_DAYS * 24
        if await db.get_setting("rt_clean") != day_key():
            await db.set_setting("rt_clean", day_key())
            for table in ("flow", "snap"):
                await db.run(f"DELETE FROM {table} WHERE hour<?", old)
            await db.run("DELETE FROM signals WHERE last<? AND done=1", int(ts) - 30 * DAY)
            await db.run("DELETE FROM sales WHERE at<?", int(ts) - 30 * DAY)
            await db.run("DELETE FROM locks WHERE until>0 AND until<?", int(ts))
            for k in [k for k, v in LOCKS.items() if 0 < v < ts]:
                LOCKS.pop(k, None)


@db.whole
async def startup(bot=None):
    """Bot qayta yonganda bugungi hisob, qulflar va «xato emas» belgilari tiklanadi."""
    global _day, _audit_at
    for box in (DAYS, PENDING, FEED, CLICKS, LOCKS, MUTED, ERRORS, _goods_bad):
        box.clear()
    _audit_at = 0.0
    from .handlers.street import SCENES
    prizes = [o[2] for _, opts in SCENES for o in opts]
    GAINS["street"] = (*GAINS["street"][:3], max(p[0] for p in prizes), max(p[1] for p in prizes))
    # bekor qilingan «multi akkaunt» bo'limidan bazada qolganlari tozalanadi
    await db.run("DELETE FROM signals WHERE kind='multi'")
    for table in ("sess", "ties", "links"):
        await db.run(f"DROP TABLE IF EXISTS {table}")
    # eski versiya kasr oziq qoldig'i sabab halol o'yinchini ayblab, bo'limni yopib qo'ygan bo'lishi mumkin
    false = "SELECT {} FROM signals WHERE kind='limit' AND done=0 AND yuan=0 AND food=0 AND took_yuan=0 AND took_food=0 AND text LIKE '%bir martada beriladigan%'"
    await db.run(f"DELETE FROM locks WHERE user_id>0 AND until>0 AND (user_id, src) IN ({false.format('user_id, src')})")
    await db.run(f"DELETE FROM signals WHERE id IN ({false.format('id')})")
    _day, ts = day_key(), now()
    midnight = ts - (ts + TZ_OFFSET) % DAY
    since = max(midnight, int(await db.get_setting("rt_from", 0) or 0))
    for r in await db.all("SELECT * FROM flow WHERE hour>=? AND src NOT LIKE '~%'", -(-since // HOUR)):
        box = DAYS.setdefault((r["user_id"], r["src"]), [0] * 7)
        for i, c in enumerate(FIELDS):
            box[i] += r[c]
    for r in await db.all("SELECT * FROM locks WHERE until=0 OR until>?", ts):
        LOCKS[r["user_id"], r["src"]] = r["until"]
    for r in await db.all("SELECT user_id, src, last FROM signals WHERE done=1 AND kind IN ('limit','income','goods') AND last>?", ts - DAY):
        MUTED[r["user_id"], r["src"]] = r["last"] + DAY
    root = logging.getLogger()
    if _catcher not in root.handlers:
        root.addHandler(_catcher)


@db.whole
async def new_season():
    """Mavsum yangilanganda kunlik cheklovlar ham noldan boshlanadi."""
    drain()
    DAYS.clear()
    await flush()
    await db.set_setting("rt_from", now())
    await db.run("DELETE FROM snap")
