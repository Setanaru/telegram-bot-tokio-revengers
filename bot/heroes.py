"""🦸 Personajlar: hujumni yoki ko'cha himoyasini boshqaradi, o'z turidagi yigitlarni kuchaytiradi. Ro'yxati va sonlari — data.py da."""
import random
from collections import Counter

from . import db, game
from .battle import iq_chance
from .data import *  # noqa: F401,F403

DAY = 86400
esc = game.esc


def info(h) -> dict:
    return HEROES.get(h["key"]) or INV_HEROES.get(h["key"]) or KIS_HERO


def kisaki() -> dict:
    """Taxtdagi Kisakining o'zi: bazada satri yo'q, odamlariga bosh bo'lib jang qiladi."""
    return {"id": 0, "user_id": 0, "key": "kisaki", "status": "guard", "weapon": "", "armor": "", "charm": ""} | dict.fromkeys(HERO_STATS, 0)


def name(h) -> str:
    return f"{info(h)['emoji']} {info(h)['name']}"


def flock(hs) -> str:
    """Bir nechta personaj qisqa: har birining o'z emojisi va soni (emoji×soni)."""
    n = Counter(info(h)["emoji"] for h in hs)
    return " ".join(e + (f"×{k}" if k > 1 else "") for e, k in n.most_common())


def level(h) -> int:
    return 1 + sum(h[s] for s in HERO_STATS)


def legend(h) -> bool:
    """Legendar: bitta yetakchi chegarasiga kirmaydi, boshqa personaj yoniga qo'shimcha boradi."""
    return bool(info(h).get("legend"))


def wide(h) -> bool:
    """Hamma turdagi yigitlarni kuchaytiradimi (rare va legendar): unga qarshi ustun tur ham yo'q."""
    return info(h)["rare"] or legend(h)


def skill(h, locked=False):
    """🔥 Skilli (nomi, zarba +%, zarar −%, o'z zarbasi ×) yoki None. locked=True — hali ochilmaganini ham qaytaradi."""
    s = HERO_SKILLS.get(h["key"])
    return s if s and (locked or level(h) >= HERO_SKILL_LEVEL) else None


def skill_text(key) -> str:
    """Skill nima qilishi, o'yinchi tilida."""
    _, a, d, own = HERO_SKILLS[key]
    return f"safi zarbasi +{a}%, ko'radigan zarari −{d}%, o'z zarbasi ×{own}"


def skill_line(h) -> str:
    """Personaj sahifasidagi skill satri. Ochilmaguncha nima qilishi sir turadi."""
    s = skill(h)
    if s:
        return f"🔥 <b>Skill: {s[0]}</b>\nJang qizigach yonadi: {skill_text(h['key'])}\n"
    return f"🔒 <b>Yashirin skill</b>: {HERO_SKILL_LEVEL}-darajada ochiladi\n" if skill(h, True) else ""


def fired(st, names, most=8) -> list:
    """Jangda topilgan hiylalar va yongan skillar satrlari (hisobot uchun). names — tomonlar nomi."""
    out = [f"🧠 {names[i]}: <b>{name(h)}</b>{'' if h['key'] == 'kisaki' else f' (IQ {iq})'} {random.choice(TRICKS)} Safi {round((k - 1) * 100)}% kuchliroq urishdi!" for i, h, iq, k in st.get("tricks", ())]
    out += [f"🔥 {names[i]}: <b>{name(h)}</b> «{HERO_SKILLS[h['key']][0]}» skillini yoqdi!" for i, h in st["skills"]]
    return out[:most] + ([f"🔥 ...va yana {len(out) - most} ta skill yondi"] if len(out) > most else [])


TRICKS = ("raqibni tor ko'chaga chorlab, qopqonga tushirdi.", "raqib safining eng zaif joyini topib, hammani o'sha yerga tashladi.",
          "yolg'ondan chekinib, raqib safini cho'zib yubordi va birdan qaytdi.", "chiroqlarni o'chirtirib, raqibni qorong'ida adashtirdi.",
          "odamlarining yarmini orqadan aylantirib keldi.", "raqibni ikkiga bo'lib, navbat bilan urdi.")


def art(h, slot) -> float:
    """Taqilgan artefakt bonusi (0.0–0.35)."""
    return ARTIFACTS[h[slot]]["bonus"] if h[slot] in ARTIFACTS else 0.0


def satiety(h) -> int:
    return max(0, min(100, -(-(h["fed_until"] - game.now()) * 100 // DAY)))


def fit(h) -> bool:
    """Jangga yaraydimi: qorni yetarli to'qmi."""
    return satiety(h) >= HERO_MIN_FOOD


def stats(h, raid=False) -> dict:
    """Personajning jangdagi o'z ko'rsatkichlari. raid — bosqinchi Donga qarshi: HERO_PEAK faqat shunda qo'shiladi."""
    b = HERO_SELF[h["key"]]
    peak = 1 + raid * HERO_PEAK.get(h["key"], 0) * ((level(h) - 1) / (HERO_STAT_MAX * len(HERO_STATS))) ** 3      # oxirgi darajalarda keskin ochiladi
    s = {"atk": b["atk"] * (1 + HERO_STEP * h["atk"] + art(h, "weapon")) * peak, "hp": b["hp"] * (1 + HERO_STEP * h["hp"] + art(h, "armor")) * peak,
         "def": b["def"] + HERO_DEF_STEP * h["def"], "agi": b["agi"] + HERO_AGI_STEP * h["agi"], "iq": b["iq"] + HERO_IQ_STEP * h["iq"]}
    if h.get("weak_until", 0) > game.now():         # uchlik bilan mushtlashgan (stroll.py)
        s = {k: v * (1 - STROLL_WEAK) for k, v in s.items()}
    # odamlar kuchi bilan bir xil formulada (game.unit_power)
    s["pw"] = game.strength(s["atk"], s["hp"], s["def"], s["agi"])
    return s


def wits(h, foe=HERO_IQ_PLAIN) -> int:
    """Kuchsizroq safda yutish yo'lini topish ehtimoli, %. foe — raqib safidagi eng baland IQ."""
    return round(100 * iq_chance(stats(h)["iq"], foe))


def aura(h) -> tuple:
    """(zarba, jon) buffi ulushlarda: rare va legendar — hamma yigitga, qolganlar faqat o'z turiga."""
    k = min(1.0, HERO_LEAD_SHARE * h["lead"] / HERO_STAT_MAX + art(h, "charm"))
    return tuple((lo + (hi - lo) * k) / 100 for lo, hi in HERO_BUFF[info(h)["base"]])


def join(h, units, raid=False) -> None:
    """Yetakchi safga qo'shiladi: units dagi yigitlar kuchayadi, o'zi ham jang qiladi."""
    a, d = aura(h)
    before = game.side_power(units)
    for u in units:
        if not u.get("hero") and (wide(h) or u["type"] == info(h)["unit"]):
            u["mult"] *= 1 + a
            u["hp"] *= 1 + d
            u["max"] *= 1 + d
    s, sk = stats(h, raid), skill(h)
    tag = (h.get("user_id", 0), h["key"])                # skill shu belgi bo'yicha o'z safini topadi (battle.simulate)
    for u in units if sk else ():
        if not u.get("hero"):
            u["led"] = u.get("led", ()) + (tag,)
    # owner=0: palata, politsiya va o'lim personajga tegishli emas
    # rare va legendar hech qaysi turga kirmaydi: unga qarshi ustun tur yo'q
    units.append({"id": 0, "owner": 0, "type": None if wide(h) else info(h)["unit"], "hp": s["hp"], "max": s["hp"], "atk": s["atk"], "def": s["def"],
                  "agi": s["agi"], "iq": s["iq"], "mult": 1.0, "hero": h} | ({"led": (tag,), "skill": sk, "tag": tag} if sk else {}))
    units[-1]["gain"] = game.side_power(units) - before         # safga qancha kuch qo'shgani (hisobotda ko'rsatiladi)


# ------------------------------------------------------------------ rasmi (admin qo'yadi, hamma o'yinchiga bir xil)
async def pic(key) -> str:
    return await db.get_setting(f"hero_pic:{key}", "") or ""


async def pics() -> set:
    """Rasmi bor personajlar kalitlari."""
    return {k for k in HEROES | GIRLS if await pic(k)}


async def set_pic(key, file_id) -> None:
    await db.set_setting(f"hero_pic:{key}", file_id)


# ------------------------------------------------------------------ holati
async def mine(uid) -> list:
    await db.run("UPDATE heroes SET status='home', until=0 WHERE user_id=? AND status='rest' AND until<=?", uid, game.now())
    return await db.all("SELECT * FROM heroes WHERE user_id=? ORDER BY id", uid)


async def home_power(uid=None) -> dict:
    """Uyda turgan personajlar kuchi: {uid: (nechta, kuchi)}. Qo'riqda, jangda, chegarada va damdagilar kirmaydi."""
    out = {}
    for h in await db.all("SELECT * FROM heroes WHERE (? IS NULL OR user_id=?) AND (status='home' OR status='rest' AND until<=?)", uid, uid, game.now()):
        n, pw = out.get(h["user_id"], (0, 0))
        out[h["user_id"]] = n + 1, pw + round(stats(h)["pw"])
    return out


async def get(uid, hid):
    return next((h for h in await mine(uid) if h["id"] == hid), None)


async def ready(uid) -> list:
    """Hozir hujumga chiqa oladiganlar: uyda va qorni to'q."""
    return [h for h in await mine(uid) if h["status"] == "home" and fit(h)]


async def guards_of(t, hungry=False) -> list:
    """Ko'chani qo'riqlayotgan personajlar: yetakchi va yonidagi legendar. Ochi jang qilmaydi (hungry=True — baribir qaytaradi)."""
    if not t["owner_id"]:
        return []
    hs = await db.all("SELECT * FROM heroes WHERE territory_id=? AND status='guard' AND user_id=?", t["id"], t["owner_id"])
    return sorted((h for h in hs if hungry or fit(h)), key=legend)


async def crew_of(aid) -> list:
    """Hujumdagi hamma personaj. Odatda bitta (yonida legendar ham bo'lishi mumkin); Kisaki majburlagan hujumda sherikning hammasi boradi."""
    return await db.all("SELECT * FROM heroes WHERE attack_id=? AND status='attack' ORDER BY id", aid)


async def at_border(extra=False) -> dict:
    """Chegarada turgan personajlar: {egasi: personaj}. extra — yetakchilar yoniga qo'shimcha borgan legendarlar."""
    return {h["user_id"]: h for h in await db.all("SELECT * FROM heroes WHERE status='border' ORDER BY id") if legend(h) == extra}


async def border_free(uid, hs) -> list:
    """hs dan chegaraga hali qo'shilsa bo'ladiganlari: har to'dadan bitta yetakchi va bitta legendar."""
    busy = [k for k in (False, True) if uid in await at_border(k)]
    return [h for h in hs if h["status"] != "border" and legend(h) not in busy]


async def send_home(cond, *args) -> None:
    await db.run(f"UPDATE heroes SET status='home', territory_id=NULL, attack_id=NULL WHERE {cond}", *args)


@db.whole
async def back_to_post() -> None:
    """Chegaradan qaytish: ko'chadan borgani postiga (ko'cha hali ham o'ziniki va u yerda shu toifadagi boshqa personaj turmagan bo'lsa), qolganlari uyga."""
    k = f"IN ({','.join(repr(k) for k, x in HEROES.items() if x.get('legend'))})"
    await db.run("UPDATE heroes SET status='guard' WHERE status='border' AND EXISTS(SELECT 1 FROM territories t WHERE t.id=heroes.territory_id AND t.owner_id=heroes.user_id) "
                 f"AND NOT EXISTS(SELECT 1 FROM heroes h WHERE h.status='guard' AND h.territory_id=heroes.territory_id AND (h.key {k})=(heroes.key {k}))")
    await send_home("status='border'")


FAREWELL = ["Yiqildi, turdi. Yana yiqildi, yana turdi. Zankuro har safar kutib turdi. Oxirgisida kutadigan odam qolmadi.",
            "— Yotaver, — dedi Zankuro. U esa baribir o'rnidan turdi. Bu uning <b>oxirgi turishi</b> bo'ldi.",
            "Eski yaralari bitmagan edi. Buni Zankuro ham bilardi, u ham. Lekin hech biri orqaga yurmadi.",
            "— Uchrashuvlarimiz ko'payib ketdi, — dedi Zankuro va ceketini uning ustiga yopib ketdi."]
MONSTER = ["Bitta zarba. Ikkinchisi kerak bo'lmadi.", "— Yaxshi turgan eding, — dedi Zankuro. Zarbaning ovozi esa shundan keyin eshitildi.",
           "U zarbani ko'rdi. To'sishga ham ulgurdi. <b>Foydasi bo'lmadi.</b>", "Ko'prikdagilar keyin ham bahslashdi: Zankuro urdimi yoki shunchaki yonidan o'tdimi?"]


def wound(h) -> str:
    """Zankurodan olgan yarasi haqida bir satr (yarasi bo'lmasa — bo'sh)."""
    if not ZAN_KILL or not h["zan"]:
        return ""
    left = max(1, ZAN_KILL - h["zan"])
    return f"🩸 Zankurodan og'ir yara: {h['zan']} ta. " + ("Yana bir marta unga yiqilsa, <b>halok bo'ladi</b>" if left == 1 else f"Ko'pi bilan yana {left} marta unga yiqilsa, halok bo'ladi")


def danger() -> str:
    """Zankuro bilan jang xavfi: qoida bitta joyda yoziladi (chegara, qo'llanma, pack sahifasi)."""
    return f"🩸 Zankuro bilan jangda {ZAN_KILL} marta yiqilgan personaj halok bo'ladi, juda kuchayganida esa bir zarbada ham" if ZAN_KILL else ""


async def slay(h) -> dict:
    """Personaj halok bo'ldi: artefaktlari sumkaga qaytadi. Yozuvi qaytadi — bosqin bekor qilinsa, shundan tiriladi."""
    row = await db.one("SELECT * FROM heroes WHERE id=?", h["id"]) | {"territory_id": h["territory_id"]}       # posti: dam yozilganda o'chib bo'lgan
    for slot in HERO_SLOTS:
        await unequip(row["user_id"], row, slot)
    await db.run("DELETE FROM heroes WHERE id=?", row["id"])
    return row


@db.whole
async def revive(row) -> int:
    """Halok bo'lgan personaj artefaktlari bilan uyiga qaytadi: yangi raqami. Egasi o'rniga xuddi shundayini olib ulgurgan bo'lsa — 0."""
    uid = row["user_id"]
    if not await game.get_player(uid) or await db.val("SELECT 1 FROM heroes WHERE user_id=? AND key=?", uid, row["key"]):
        return 0
    row = row | {"id": None, "status": "home", "territory_id": None, "attack_id": None, "until": 0}         # eski raqami boshqa personajga berilgan bo'lishi mumkin
    for slot in HERO_SLOTS:         # sumkadagisini ishlatib yuborgan bo'lsa, artefaktsiz qaytadi
        if row[slot] and not await db.change("UPDATE hero_items SET n=n-1 WHERE user_id=? AND key=? AND n>0", uid, row[slot]):
            row[slot] = ""
    return await db.run(f"INSERT INTO heroes({','.join(row)}) VALUES({','.join('?' * len(row))})", *row.values())


@db.whole
async def after_battle(units, rec=None) -> dict:
    """Yiqilgan personaj dam oladi, hujumdan omon chiqqani uyga qaytadi. {egasi: matn} — yiqilganlar haqida.
    "zan" belgisi bori Zankuro bilan urishgan: yiqilsa og'ir yara oladi, ZAN_KILL-chisida halok bo'ladi (2 — Zankuro Monster darajasida: birinchisidayoq). rec — bosqin yozuvi (bekor qilish uchun)."""
    out = {}
    for u in units:
        h = u.get("hero")
        if not h:
            continue
        if u["hp"] <= 0:
            await db.run("UPDATE heroes SET status='rest', territory_id=NULL, attack_id=NULL, until=? WHERE id=?",
                         game.now() + HERO_REST_H * 3600, h["id"])
            line = f"🤕 {name(h)} yaralandi: {HERO_REST_H} soat dam oladi."
            if u.get("zan") and (ZAN_KILL or u["zan"] > 1) and h["user_id"] not in db.BOSS:
                if u["zan"] > 1 or h["zan"] + 1 >= ZAN_KILL:
                    row = await slay(h)
                    if rec is not None:
                        rec.setdefault("slain", []).append(row)
                    words = MONSTER if h["zan"] + 1 < ZAN_KILL else FAREWELL
                    line = (f"🕯 <b>{name(h)} halok bo'ldi.</b>\n<i>{random.choice(words)}</i>" + ("\n💍 Artefaktlari sumkangizda." if any(row[s] for s in HERO_SLOTS) else "")
                            + ("" if info(h)["pro"] else "\n🎲 Yangi bepul personajni 🦸 Personajlar bo'limidan olasiz."))
                else:
                    await db.run("UPDATE heroes SET zan=zan+1 WHERE id=?", h["id"])
                    if rec is not None:
                        rec.setdefault("zan", []).append([h["id"], h["user_id"]])
                    line += "\n" + wound(h | {"zan": h["zan"] + 1})
            out[h["user_id"]] = (out[h["user_id"]] + "\n" if h["user_id"] in out else "") + line
        elif h["status"] == "attack":
            await send_home("id=?", h["id"])
    return out


# ------------------------------------------------------------------ olish
async def add(uid, key) -> int:
    return await db.run("INSERT INTO heroes(user_id, key, fed_until, created) VALUES(?,?,?,?)", uid, key, game.now() + DAY, game.now())


@db.whole
async def roll_free(uid):
    """Bepul personaj — bir marta. Kalitini qaytaradi."""
    if any(not info(h)["pro"] for h in await mine(uid)):
        return None
    key = random.choice([k for k, x in HEROES.items() if not x["pro"]])
    await add(uid, key)
    return key


@db.whole
async def undo_free4(bot=None) -> None:
    """Bitta versiyada hammaga 4 ta bepul personaj berilgan edi. Har o'yinchida bittasi qoladi: birinchi olgani, birga berilgan bo'lsa — eng
    kuchaytirilgani. Olib qo'yilganlarining artefakti sumkaga, kuchaytirish puli egasiga qaytadi."""
    if await db.get_setting("free_heroes_v1") != "1":
        return
    own = {}
    for h in await db.all("SELECT * FROM heroes ORDER BY id"):
        if not info(h)["pro"]:
            own.setdefault(h["user_id"], []).append(h)
    for uid, hs in own.items():
        first = min(h["created"] for h in hs)
        keep = max((h for h in hs if h["created"] <= first + 5), key=lambda h: (level(h), sum(bool(h[s]) for s in HERO_SLOTS), random.random()))
        for h in hs:
            if h["id"] == keep["id"]:
                continue
            for slot in HERO_SLOTS:
                await unequip(uid, h, slot)
            back = sum(HERO_COST * n for s in HERO_STATS for n in range(1, h[s] + 1))
            if await db.change("DELETE FROM heroes WHERE id=?", h["id"]) and back:
                await db.run("UPDATE players SET yuan=yuan+? WHERE user_id=?", back, uid)
    await db.set_setting("free_heroes_v1", "0")


async def missing(uid) -> list:
    have = {h["key"] for h in await mine(uid)}
    return [k for k, x in HEROES.items() if x["pro"] and k not in have]


@db.whole
async def roll_pro(uid):
    """Packdan kelgan aylantirish: hamma premium personajdan biri, ehtimoli doim bir xil (chances). Bori yana tushsa, o'rniga HERO_TWIN_YUAN yuan."""
    if not await db.change("UPDATE players SET hero_rolls=hero_rolls-1 WHERE user_id=? AND hero_rolls>0", uid):
        return None
    odds = chances()
    key = random.choices(list(odds), list(odds.values()))[0]
    if key in await missing(uid):
        await add(uid, key)
    else:
        with db.source("twin"):
            await db.run("UPDATE players SET yuan=yuan+? WHERE user_id=?", HERO_TWIN_YUAN, uid)
    return key


def chances() -> dict:
    """Premium personajlarning tushish ehtimoli, %."""
    pro = {k: HERO_LEGEND_PCT if x.get("legend") else HERO_RARE_PCT if x["rare"] else 0 for k, x in HEROES.items() if x["pro"]}
    usual = (100 - sum(pro.values())) / sum(not v for v in pro.values())
    return {k: v or usual for k, v in pro.items()}


# ------------------------------------------------------------------ kuchaytirish
def cost(h, stat, p) -> int:
    return game.less(p, (HERO_COST_RARE if wide(h) else HERO_COST_PRO if info(h)["pro"] else HERO_COST) * (h[stat] + 1))


def feed_cost(h) -> int:
    return -(-HERO_FOOD * (100 - satiety(h)) // 100)


@db.whole
async def upgrade(uid, h, stat) -> str:
    """Kuchaytiradi. Xato yoki skill ochilgani haqida xabar qaytaradi."""
    if h[stat] >= HERO_STAT_MAX:
        return "Bu ko'rsatkich eng yuqori darajada."
    c = cost(h, stat, await game.get_player(uid))
    if not await game.pay(uid, c):
        return f"Pul yetmaydi: {game.money(c)} kerak."
    await db.run(f"UPDATE heroes SET {stat}={stat}+1 WHERE id=?", h["id"])
    if level(h) + 1 == HERO_SKILL_LEVEL and skill(h, True):
        return f"🔥 YASHIRIN SKILL OCHILDI: {skill(h, True)[0]}!\n\nJang qizigach yonadi: {skill_text(h['key'])}."
    return ""


@db.whole
async def feed(uid, h) -> str:
    c = feed_cost(h)
    if c <= 0:
        return "Qorni to'q."
    await game.consume_food(uid)
    if not await db.change("UPDATE players SET food=food-? WHERE user_id=? AND food>=?", c, uid, c):
        return f"Oziq yetmaydi: {c} 🍙 kerak."
    await db.run("UPDATE heroes SET fed_until=?, told=0 WHERE id=?", game.now() + DAY, h["id"])
    return ""


async def bag(uid) -> dict:
    return {r["key"]: r["n"] for r in await db.all("SELECT key, n FROM hero_items WHERE user_id=? AND n>0", uid)}


async def put(uid, key, n) -> None:
    await db.run("INSERT INTO hero_items(user_id, key, n) VALUES(?,?,?) ON CONFLICT(user_id, key) DO UPDATE SET n=n+excluded.n", uid, key, n)


@db.whole
async def equip(uid, h, key) -> str:
    """Sumkada bo'lsa taqadi, bo'lmasa sotib olib taqadi. Eskisi sumkaga qaytadi."""
    a = ARTIFACTS[key]
    if h[a["slot"]] == key:
        return "Bu allaqachon taqilgan."
    price = game.less(await game.get_player(uid), a["price"])
    if not await db.change("UPDATE hero_items SET n=n-1 WHERE user_id=? AND key=? AND n>0", uid, key) and not await game.pay(uid, price):
        return f"Pul yetmaydi: {game.money(price)} kerak."
    if h[a["slot"]]:
        await put(uid, h[a["slot"]], 1)
    await db.run(f"UPDATE heroes SET {a['slot']}=? WHERE id=?", key, h["id"])
    return ""


@db.whole
async def unequip(uid, h, slot) -> None:
    if h[slot]:
        await db.run(f"UPDATE heroes SET {slot}='' WHERE id=?", h["id"])
        await put(uid, h[slot], 1)


@db.whole
async def set_guard(uid, h, tid) -> str:
    t = await game.get_territory(tid)
    if not t or t["owner_id"] != uid:
        return "Bu ko'cha endi sizniki emas."
    if h["status"] not in ("home", "guard"):
        return "Personaj hozir band."
    if not fit(h):
        return f"Qorni och ({satiety(h)}%). Himoyaga chiqishi uchun kamida {HERO_MIN_FOOD}% kerak — avval to'ydiring."
    if h["status"] == "guard" and await game.fight_end(h["territory_id"]):
        return "U hozir jang qilyapti. Jang tugashini kuting." if await game.fight_end(h["territory_id"], seen=True) else game.BUSY
    old = next((x for x in await guards_of(t, hungry=True) if x["id"] != h["id"] and legend(x) == legend(h)), None)
    if old:
        return f"Bu ko'chada {name(old)} turibdi. Avval uni chaqirib oling."
    if not await db.change("UPDATE heroes SET status='guard', territory_id=? WHERE id=? AND status=?", tid, h["id"], h["status"]):
        return "Personaj hozir band."
    return ""


# ------------------------------------------------------------------ tozalash va tekshiruv
@db.whole
async def wipe(uid=None) -> None:
    """Noldan boshlash: hamma personaj va artefakt ketadi. Hali ochilmagan premium random (hero_rolls) qoladi."""
    w, a = (" WHERE user_id=?", (uid,)) if uid else ("", ())
    await db.run(f"DELETE FROM heroes{w}", *a)
    await db.run(f"DELETE FROM hero_items{w}", *a)


@db.whole
async def tick(bot):
    from .ui import kb
    ts = game.now()
    await db.run("UPDATE heroes SET status='home', until=0 WHERE status='rest' AND until<=?", ts)
    # bot jang o'rtasida o'chgan yoki ko'cha qo'ldan ketgan bo'lsa, personaj osilib qolmaydi
    await send_home("status='attack' AND NOT EXISTS (SELECT 1 FROM attacks a WHERE a.id=heroes.attack_id AND (a.done=0 OR a.arrive_at>?))", ts - 300 - FIGHT_SEC)
    if not await db.val("SELECT 1 FROM invasion WHERE done=0"):
        await back_to_post()
    await send_home("status='guard' AND NOT EXISTS (SELECT 1 FROM territories t WHERE t.id=heroes.territory_id AND t.owner_id=heroes.user_id)")

    async def hungry(h):
        if not fit(h):
            await db.run("UPDATE heroes SET told=1 WHERE id=?", h["id"])
            await game.notify(bot, h["user_id"], f"🍚 <b>{name(h)} och qoldi!</b>\n\nQorni {satiety(h)}%, kamida {HERO_MIN_FOOD}% kerak. U ko'chada turibdi, lekin to'ydirmaguningizcha jang qilmaydi.",
                              kb([[("🍙 To'ydirish", f"hx:v:{h['id']}")]]))
    await db.each("och personaj", await db.all("SELECT * FROM heroes WHERE status='guard' AND told=0 AND fed_until<=?", ts + DAY * HERO_MIN_FOOD // 100), hungry)
