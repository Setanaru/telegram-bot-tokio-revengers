"""🎰 Kazino: o'yinchi yuan tikadi, natijani bot tasodifiy chiqaradi va hisoblab qo'yadi. Mini ilova (docs/kazino.html) tayyor natijani faqat ko'rsatadi:
sahifani buzib kirgan odam ham hech narsa yutolmaydi.
Tikish ilovadan boshlanadi: u o'yinchini /start cz<o'yin, tanlov, pul><kod>-<kalit>-<telefon>-<ko'rinish>-<modeli> havolasi bilan chatga qaytaradi.
Ilovadagi demo o'yin bot bilan bog'lanmaydi: pul yechilmaydi va yutuq berilmaydi. Uning qoidalari sahifadagi RULES da, shu yerdagi bilan bir xil bo'lishi kerak (test solishtiradi). Har bir o'yinda tikilgan pulning o'rtacha 75–85% i qaytadi (test tekshiradi); CHANCE o'yinchiga ko'rsatiladi, shuning uchun haqiqiy ehtimolga teng bo'lishi shart."""
import base64
import hashlib
import hmac
import re
import secrets
from urllib.parse import urlencode, urljoin

from . import db, device, game, msg
from .config import BOT_LINK, BOT_TOKEN, GIFT_URL
from .data import *  # noqa: F401,F403
from .progress import day_key

now, money = game.now, game.money
RND = secrets.SystemRandom()
RED = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
SLOT = ("👑", "🐉", "🏍", "🔥", "🍙", "🎭")
# nechta uchlik chiqishi (100 dan) va yutuq: 👑👑👑, 🐉🐉🐉, 🏍🏍🏍, 🔥🔥🔥, qolgani yutqazadi
SLOT_ODDS = ((4, 5), (4, 4), (5, 3), (12, 2), (75, 0))
RUL_ZERO, COIN_EDGE = 18, 16      # 100 tadan nechtasida 0 tushadi / tanga qirrasi bilan turib qoladi
MINE_BOMBS, MINE_CELLS = 6, 25
RACERS = ("🔴 Qizil", "🔵 Ko'k", "🟢 Yashil", "🟡 Sariq", "🟣 Binafsha", "🟠 Olovrang")
# o'yin: (belgisi, nomi, qoidasi, tanlovlar: kalit -> (tugmadagi nomi, necha barobar))
GAMES = {
    "slot": ("🎰", "Uch belgi", "Faqat uchta bir xil belgi yutadi, ikkitasi hisob emas.\n👑👑👑 ×5, 🐉🐉🐉 ×4, 🏍🏍🏍 ×3, 🔥🔥🔥 ×2", {"0": ("🎰 Aylantirish", 5)}),
    "rul": ("🎡", "Ruletka", "G'ildirakda 0 dan 36 gacha son bor. Sharcha qayerda to'xtashini toping. 0 chiqsa, hamma yutqazadi, u 100 tadan 18 marta tushadi.",
            {"r": ("🔴 Qizil", 1.95), "b": ("⚫️ Qora", 1.95), "1": ("1–12", 2.9), "2": ("13–24", 2.9), "3": ("25–36", 2.9)}),
    "coin": ("🪙", "Tanga", "Tanga qaysi tomoni bilan tushadi? Ba'zan (100 tadan 16 marta) qirrasi bilan turib qoladi, unda yutqazasiz.", {"0": ("🐉 Ajdar", 1.9), "1": ("🏯 Qasr", 1.9)}),
    "dice": ("🎲", "Ikki zar", "Ikkita zar tashlanadi. Yig'indisi qancha bo'ladi? Ikkala zar bir xil tushsa, yutqazasiz.", {"s": ("2–6 kichik", 2.3), "7": ("6, 7 yoki 8", 2.15), "b": ("8–12 katta", 2.3)}),
    "rocket": ("🚀", "Raketa", "Raketa ko'tarilgani sari yutuq oshadi. Tanlagan balandligingizga yetguncha portlamasa, yutasiz.",
               {"15": ("×1.5 gacha", 1.5), "20": ("×2 gacha", 2), "30": ("×3 gacha", 3), "50": ("×5 gacha", 5)}),
    "mine": ("💣", "Mina", f"{MINE_CELLS} ta katakda {MINE_BOMBS} ta bomba yashiringan. Nechta katakni bombasiz ochasiz?",
             {"1": ("1 ta katak", 1.1), "3": ("3 ta katak", 1.9), "5": ("5 ta katak", 3.6), "6": ("6 ta katak", 5)}),
    "race": ("🏍", "Tungi poyga", f"{len(RACERS)} ta mototsiklchi poygada. Kim birinchi keladi?", {str(i): (n, 4.75) for i, n in enumerate(RACERS)}),
    "card": ("♠️", "Katta karta", "Sizga ham, raqibga ham bittadan karta tushadi. Kartangiz raqibnikidan kamida 2 pog'ona katta bo'lsa, yutasiz (masalan, 9 ga qarshi J).", {"0": ("♠️ Karta olish", 2)}),
}


def draw(key, pick) -> tuple:
    """Bitta o'yin natijasi: (necha barobar yutdi, sahifa ko'rsatadigan holat)."""
    x = GAMES[key][3][pick][1]
    if key == "slot":
        n, k = RND.randrange(100), 0
        while n >= SLOT_ODDS[k][0]:
            n, k = n - SLOT_ODDS[k][0], k + 1
        s = [k] * 3
        while k == 4 and len(set(s)) == 1:
            s = [RND.randrange(len(SLOT)) for _ in range(3)]
        return SLOT_ODDS[k][1], ".".join(map(str, s))
    if key == "rul":
        n = 0 if RND.randrange(100) < RUL_ZERO else RND.randint(1, 36)
        ok = n and (n in RED if pick == "r" else n not in RED if pick == "b" else (n - 1) // 12 + 1 == int(pick))
        return x if ok else 0, str(n)
    if key == "dice":
        a, b = RND.randint(1, 6), RND.randint(1, 6)
        return x if a != b and {"s": a + b < 7, "7": 6 <= a + b <= 8, "b": a + b > 7}[pick] else 0, f"{a}.{b}"
    if key == "rocket":         # x barobargacha yetish ehtimoli — 80/x foiz
        top = min(3000, 800000 // RND.randint(1, 10000))
        return x if top >= x * 100 else 0, str(max(100, top))
    if key == "mine":           # nechanchi ochilgan katak bomba (0 — hech qaysi)
        cells = [1] * MINE_BOMBS + [0] * (MINE_CELLS - MINE_BOMBS)
        got = RND.sample(cells, int(pick))
        return 0 if 1 in got else x, str(got.index(1) + 1 if 1 in got else 0)
    if key == "card":
        me, he = RND.sample(range(52), 2)
        return (x if me // 4 - he // 4 >= 2 else 0), f"{me}.{he}"
    n = RND.randrange(len(GAMES[key][3]))       # tanga va poyga
    if key == "coin" and RND.randrange(100) < COIN_EDGE:
        n = 2
    return x if n == int(pick) else 0, str(n)


CHANCE = {"rul": {"r": .41, "b": .41, "1": .2733, "2": .2733, "3": .2733}, "coin": {"0": .42, "1": .42}, "dice": {"s": 12 / 36, "7": 14 / 36, "b": 12 / 36},
          "rocket": {"15": .8 / 1.5, "20": .8 / 2, "30": .8 / 3, "50": .8 / 5}, "mine": {"1": .76, "3": .4213, "5": .2189, "6": .1532}, "race": dict.fromkeys("012345", 1 / 6),
          "slot": {"0": .25}, "card": {"0": .3982}}


async def enabled() -> bool:
    return await db.get_setting("casino", "1") == "1"


async def used(uid) -> int:
    return await db.val("SELECT COUNT(*) FROM casino WHERE user_id=? AND day=?", uid, day_key())


async def free_yuan(p) -> int:
    """Tiksa bo'ladigan pul: packdan kelgan (haqiqiy pulga olingan) yuan tikilmaydi, u o'yinning boshqa hamma joyida ishlayveradi."""
    return max(0, int(p["yuan"] - min(p["paid_yuan"], p["yuan"])))


def token(uid) -> str:
    """O'yinchining ilovadagi kaliti: birovning nomidan tikish havolasini yasab bo'lmaydi."""
    return base64.b32encode(hmac.new(BOT_TOKEN.encode(), f"casino:{uid}".encode(), hashlib.sha256).digest()).decode().lower()[:8]


BET = re.compile(r"^cz(\d)(\d)(\d)([a-z0-9]{4})-([a-z2-7]{8})-([a-z0-9]{12}|0)-([ai][a-z0-9]{9})(?:-(\w{1,50}))?$", re.ASCII)


@db.tagged("casino")
@db.whole
async def bet(bot, uid, payload) -> tuple:
    """Ilovadan kelgan tikish: pulni yechadi, natijani chiqaradi, yutuqni qo'shadi. (yozuv, xato matni)"""
    m = BET.match(payload)
    if not m or not hmac.compare_digest(m[5], token(uid)):
        return None, "Bu havola eskirgan. Kazinoni menyudan qaytadan oching."
    await device.seen(bot, uid, m[6], m[7], m[8], "Kazinoda")
    if not await enabled():
        return None, "🎰 Kazino hozir yopiq."
    keys = list(GAMES)
    key = keys[int(m[1])] if int(m[1]) < len(keys) else ""
    picks = list(GAMES[key][3]) if key else []
    if int(m[2]) >= len(picks) or int(m[3]) >= len(CASINO_STAKES):
        return None, "Bu havola eskirgan. Kazinoni menyudan qaytadan oching."
    pick, stake = picks[int(m[2])], CASINO_STAKES[int(m[3])]
    if old := await db.one("SELECT * FROM casino WHERE user_id=? AND code=? AND at>?", uid, m[4], now() - 2 * 86400):
        return old, ""          # START ikki marta bosildi: yangi pul yechilmaydi, o'sha o'yin qaytadi
    done = await used(uid)
    if done >= CASINO_DAILY:
        return None, f"🎟 Bugungi {CASINO_DAILY} ta o'yin tugadi, 00:00 dan keyin yangilanadi.\n\n🕹 Demo rejimda esa xohlagancha o'ynash mumkin."
    p = await game.get_player(uid)
    if stake > await free_yuan(p):
        return None, ("💴 Pulingiz yetmaydi: " + money(p["yuan"]) if stake > p["yuan"] else "💎 Packdan kelgan yuan kazinoda tikilmaydi. Tiksa bo'ladigani: " + money(await free_yuan(p)))
    if not await db.change("UPDATE players SET yuan=yuan-? WHERE user_id=? AND yuan>=?", stake, uid, stake):
        return None, "💴 Pulingiz yetmaydi."
    mult, data = draw(key, pick)
    win = int(round(stake * mult))
    rid = await db.run("INSERT INTO casino(user_id, day, n, game, pick, stake, win, data, code, at) VALUES(?,?,?,?,?,?,?,?,?,?)", uid, day_key(), done + 1, key, pick, stake, win, data, m[4], now())
    if win:
        await db.run("UPDATE players SET yuan=yuan+? WHERE user_id=?", win, uid)
    return await db.one("SELECT * FROM casino WHERE id=?", rid), ""


async def app(uid, r=None) -> str:
    """Mini ilova havolasi. r — natijasi ko'rsatiladigan o'yin."""
    try:
        name = (await msg.BOT.me()).username
    except Exception:
        name = BOT_LINK[1:]
    q = {"k": token(uid), "b": name}
    if r:
        q |= {"g": r["game"], "p": r["pick"], "s": r["stake"], "w": r["win"], "d": r["data"]}
    return "app:" + urljoin(GIFT_URL, "kazino.html") + "?" + urlencode(q)


def result(r) -> str:
    """Natija so'z bilan (sahifa ochilmasa ham ko'rsa bo'ladi)."""
    d = r["data"].split(".")
    k = r["game"]
    if k == "slot":
        s = " ".join(SLOT[int(i)] for i in d)
    elif k == "rul":
        n = int(d[0])
        s = f"{'🟢' if not n else '🔴' if n in RED else '⚫️'} {n}"
    elif k == "coin":
        s = GAMES[k][3][d[0]][0] if d[0] in GAMES[k][3] else "tanga qirrasi bilan turib qoldi"
    elif k == "dice":
        s = f"{d[0]} + {d[1]} = {int(d[0]) + int(d[1])}" + (", bir xil zarlar" if d[0] == d[1] else "")
    elif k == "rocket":
        s = f"×{int(d[0]) / 100:.2f} da portladi"
    elif k == "mine":
        s = f"{d[0]}-katakda bomba" if int(d[0]) else f"{r['pick']} ta katak bombasiz ochildi"
    elif k == "race":
        s = f"{RACERS[int(d[0])]} birinchi keldi"
    else:
        s = "siz {} — raqib {}".format(*(("2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A")[int(i) // 4] + "♠♥♦♣"[int(i) % 4] for i in d))
    icon, name, _, picks = GAMES[k]
    end = f"✅ Yutuq: <b>{money(r['win'])}</b>" if r["win"] > r["stake"] else f"🤝 Durang, {money(r['win'])} qaytdi" if r["win"] else "❌ Yutqazdingiz"
    return f"{icon} <b>{name}</b>" + (f" — {picks[r['pick']][0]}" if len(picks) > 1 else "") + f"\nTikildi: {money(r['stake'])}\nNatija: {s}\n{end}"


async def tick(bot):
    """Packdan kelgan pul sarflangan bo'lsa, u boshqa hisobda turmaydi."""
    await db.run("UPDATE players SET paid_yuan=MAX(0, yuan) WHERE paid_yuan>MAX(0, yuan)")
