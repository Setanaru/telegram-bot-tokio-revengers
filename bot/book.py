"""📖 Mavsum kitobi: o'yin voqealari yozib boriladi, mavsum oxirida esa hammaga komiks-kitob (PDF) bo'lib yuboriladi.

add() — voqeani yozadi, build() — kitobni chizadi, publish() — tugagan mavsum kitobini tarqatadi. Matn tale.py da, rasmlar comic.py da."""
import asyncio
import json
import logging
import time
from collections import defaultdict

from aiogram.types import BufferedInputFile

from . import config, db, game, heroes, msg
from .chats import CHATS
from .config import ADMIN_IDS
from .data import KIS_MASKS
from .pdf import jpeg_size
from .progress import local

log = logging.getLogger(__name__)
MAX_FILE = 45 * 1024 * 1024         # Telegram bot 50 MB gacha fayl yubora oladi
MAX_FACES = 20 * 1024 * 1024        # kitobga kiradigan sardor rasmlari jami shundan oshmaydi
FACES_SEC = 120                     # rasmlar shuncha vaqtda kelmasa, kitob kelganlari bilan chiziladi
KEEP = 3                            # shuncha oxirgi mavsum voqealari saqlanadi
_lock, _pics = asyncio.Lock(), {}


async def add(kind, at=None, **data):
    """Voqeani kitobga yozadi. Xato bo'lsa ham o'yinga xalal bermaydi."""
    try:
        await db.run("INSERT INTO book(season, at, kind, data) VALUES(?,?,?,?)", await game.season_no(), at or game.now(), kind, json.dumps(data, ensure_ascii=False))
    except Exception:
        log.exception("kitobga yozilmadi: %s", kind)


async def forget(iid):
    """Bosqin bekor qilindi: shu mavsum kitobidan boblari va natijasi o'chadi."""
    await db.run("DELETE FROM book WHERE season=? AND kind IN ('saga','inv','undo','kis') AND json_extract(data, '$.iid')=?", await game.season_no(), iid)


async def renamed(uid, old, new):
    """To'da nomi almashdi: oldingi boblarda nom eskicha qoladi, sardorining rasmi esa o'zida."""
    await add("name", uid=uid, old=old, new=new)


async def fight(t, teams, def_p, npc, size, leaders, w, dead, power, st, bare_face=""):
    """Jang tugadi. teams — hujumchi tomonlar (attacks satrlari), npc — himoyachi o'yinchi bo'lmasa, turi. Niqobli to'da soxta nomi bilan yoziladi."""
    try:
        inf = lambda h: [h["key"], heroes.info(h)["name"]]
        names = [(" + ".join(a["alias"] or a["p"]["gang"] for a in team), "" if team[0]["alias"] else team[0]["p"]["name"]) for team in teams] + [(def_p["gang"], def_p["name"]) if def_p else (game.npc_name(t), "")]
        foe = max((p for i, p in enumerate(power) if i != w), default=0)
        await add("fight", street=t["name"], sp=int(t["special"]), sides=[[g, n, size[i], [inf(h) for j, h in leaders if j == i and h]] for i, (g, n) in enumerate(names)],
                  w=w, dead=dead, ratio=round(max(power[w] / foe, 1.1), 2) if foe and power[w] else None, mask=next((i for i, team in enumerate(teams, 1) if any(a["alias"] for a in team)), 0),
                  tricks=[[i, heroes.info(h)["name"], iq] for i, h, iq, _ in (st or {}).get("tricks", ()) if h["key"] != "kisaki"], skills=[[i, heroes.info(h)["name"], heroes.HERO_SKILLS[h["key"]][0]] for i, h in (st or {}).get("skills", ())][:3],
                  bare_face=bare_face, **{"def": "gang" if def_p else npc})
    except Exception:
        log.exception("jang kitobga yozilmadi")


# ------------------------------------------------------------------ eski voqealar
async def startup(bot=None):
    """Birinchi marta ishga tushganda shu mavsumning oldingi voqealari bazadagi yozuvlardan tiklanadi."""
    if not await db.get_setting("book_init"):
        await db.set_setting("book_init", 1)
        if not await db.val("SELECT 1 FROM book LIMIT 1"):
            try:
                await backfill()
            except Exception:
                log.exception("eski voqealar kitobga ko'chmadi")
    try:
        await invasions()
    except Exception:
        log.exception("bosqinlar kitobga ko'chmadi")


async def invasions():
    """Shu mavsumda bo'lib o'tgan, lekin kitobga tushmagan (yoki yarim yozilgan) bosqinlarni to'ldiradi: har ishga tushganda tekshiriladi."""
    from . import saga
    n = await game.season_no()
    since = 0 if n == 1 else int(await db.get_setting("season_start", 0) or 0)
    rows = [(r["kind"], json.loads(r["data"])) for r in await db.all("SELECT kind, data FROM book WHERE season=? AND kind IN ('saga','inv','undo')", n)]
    ready, gone = ({e["iid"] for k, e in rows if k == kind} for kind in ("inv", "undo"))
    for inv in await db.all("SELECT * FROM invasion WHERE done=1 AND result IN ('win','lose','undone') AND arrive_at>=? ORDER BY id", since):
        if inv["id"] not in ready:
            for at, kind, data in await saga.retell(inv, {e["no"] for k, e in rows if k == "saga" and e["iid"] == inv["id"]}):
                await add(kind, at, **data)
        if inv["result"] == "undone" and inv["id"] not in gone:
            await add("undo", iid=inv["id"])


async def backfill():
    n, start = await game.season_no(), int(await db.get_setting("season_start", 0) or 0)
    since = 0 if n == 1 else start
    for p in await db.all("SELECT gang, name, created FROM players WHERE banned=0 AND created>=? ORDER BY created", since):
        await add("gang", p["created"] or start or None, gang=p["gang"], name=p["name"])
    for d in await db.all("SELECT gang, since FROM don_log WHERE season=? ORDER BY id", n):
        await add("don", d["since"], gang=d["gang"])
    fights = defaultdict(list)
    for a in await db.all("SELECT a.*, COALESCE(NULLIF(a.alias,''), x.gang) ag, x.name an, y.gang dg, y.name dn, t.name street, t.special sp FROM attacks a JOIN players x ON x.user_id=a.attacker_id "
                          "LEFT JOIN players y ON y.user_id=a.defender_id JOIN territories t ON t.id=a.territory_id WHERE a.done=1 AND a.created>=? AND a.result IN ('att','def','free','lost') ORDER BY a.id", since):
        fights[a["territory_id"], a["fight"] or a["arrive_at"]].append(a)
    for (_, at), rows in fights.items():
        win = next((i for i, a in enumerate(rows) if a["result"] in ("att", "free")), None)
        if win is None and not any(a["result"] == "def" for a in rows):
            continue
        a = rows[0]
        kind = "gang" if a["dg"] else "empty" if win is not None and not a["dead"] else "local"
        await add("fight", at, street=a["street"], sp=int(a["sp"]), sides=[[x["ag"], x["an"] if not x["alias"] else "", None, []] for x in rows] + [[a["dg"] or "Mahalliy to'da", a["dn"] or "", None, []]],
                  w=len(rows) if win is None else win, dead=sum(x["dead"] or 0 for x in rows), mask=next((i for i, x in enumerate(rows, 1) if x["alias"]), 0), **{"def": kind})


# ------------------------------------------------------------------ kitob
async def events(season) -> list:
    """Voqealar vaqt bo'yicha; who — undagi to'dalarning egalari: {nom: o'yinchi}."""
    out, own = [], await owners(season)
    for r in await db.all("SELECT * FROM book WHERE season=? AND kind!='name' ORDER BY at, id", season):
        e = json.loads(r["data"]) | {"kind": r["kind"], "at": r["at"], "lt": local(r["at"])}
        out.append(e | {"who": own(e)})
    return out


async def owners(season):
    """Voqeadagi to'da nomlari kimniki ekanini topadigan funksiya: nom keyin almashgan yoki boshqaga o'tgan bo'lishi mumkin. Niqobdagi to'da hech qachon ochilmaydi."""
    now = {p["gang"]: p for p in await db.all("SELECT user_id, gang, created FROM players")}
    swaps = [json.loads(r["data"]) | {"at": r["at"]} for r in await db.all("SELECT at, data FROM book WHERE kind='name' AND season>=? ORDER BY id", season)]

    def holder(name, at):
        for x in swaps:
            if x["at"] > at and name in (x["old"], x["new"]):
                return x["uid"] if name == x["old"] else None
        p = now.get(name)
        return p["user_id"] if p and (p["created"] or 0) <= at else None

    def who(e) -> dict:
        if e["kind"] == "fight":
            last, mask = len(e["sides"]) - 1, e.get("mask", 0) - 1
            names = [s[0] for i, s in enumerate(e["sides"]) if i != mask and (i < last or e.get("def", "gang") == "gang")]
        else:
            names = [e.get("gang")] + [e.get("foe")] * (e.get("foe") != "Zankuro" and e["kind"] == "night") + [g for g, _ in e.get("top", ())]
        out = {}
        for n in filter(None, names):
            one = [n] if holder(n, e["at"]) else n.split(" + ")         # birga kelgan ittifoqchilar: birinchisi boshchi
            uid = None if set(one) & set(KIS_MASKS) else holder(one[0], e["at"])
            if uid:
                out[n] = uid
        return out
    return who


async def over(season) -> bool:
    from . import season as s
    return season < await game.season_no() or bool(await s.closed())


async def write(season, pics=None):
    """Boblarni tuzadi (hali chizmaydi)."""
    from .tale import Tale
    evs, res = await events(season), await db.all("SELECT * FROM season_results WHERE season=? ORDER BY place", season)
    info = {"results": res, "over": await over(season), "pics": pics or {}, "link": config.BOT_LINK,
            "faces": {p["user_id"] for p in await db.all("SELECT user_id FROM players WHERE face_id!='' AND banned=0")}}
    await db.release()              # tuzilguncha o'yin kutib turmaydi
    return await asyncio.to_thread(Tale, season, evs, info)


async def pictures(bot, season) -> dict:
    """Admin qo'ygan personaj rasmlari: faqat shu mavsum janglarida qatnashganlari."""
    out = {}
    for k in sorted({h[0] for e in await events(season) if e["kind"] == "fight" for s in e["sides"] for h in s[3]}):
        fid = await heroes.pic(k) if k in heroes.HEROES else ""
        if fid and fid not in _pics:
            try:
                _pics[fid] = (await bot.download(fid)).read()
            except Exception as e:
                log.info("personaj rasmi olinmadi (%s): %s", k, e)
        if _pics.get(fid, b"")[:2] == b"\xff\xd8":
            out[k] = _pics[fid]
    return out


async def faces(bot, ids) -> dict:
    """Sardorlar yuborgan rasmlar: {o'yinchi: JPEG}. ids — keraklilari, muhimi birinchi. Saqlab qo'yilmaydi: almashtirilgan yoki o'chirilgan rasm kitobga tushmaydi."""
    files = {p["user_id"]: p["face_id"] for p in await db.all("SELECT user_id, face_id FROM players WHERE face_id!='' AND banned=0")}
    await db.release()
    got, turn = {}, asyncio.Semaphore(8)

    async def one(uid):
        async with turn:
            try:
                got[uid] = (await bot.download(files[uid])).read()
            except Exception as e:
                log.info("sardor rasmi olinmadi (%s): %s", uid, e)
    jobs = [asyncio.create_task(one(u)) for u in ids if u in files]
    if jobs:
        for j in (await asyncio.wait(jobs, timeout=FACES_SEC))[1]:
            j.cancel()
    out, left = {}, MAX_FACES
    for u in ids:
        if jpeg_size(got.get(u, b"")) and len(got[u]) <= left:
            out[u], left = got[u], left - len(got[u])
    return out


async def build(bot, season, only=None) -> bytes:
    """PDF kitob; only — bitta bob. Bo'sh mavsumda ham muqova va muqaddima chiqadi."""
    from .tale import draw
    await db.release()
    async with _lock:
        t0 = time.monotonic()
        tale = await write(season, await pictures(bot, season))
        data = await asyncio.to_thread(draw, tale, only, await faces(bot, tale.faces(only)))
        if len(data) > MAX_FILE:
            data = await asyncio.to_thread(draw, await write(season), only)
        log.info("kitob tayyor: %s-mavsum, %s KB, %.1f s", season, len(data) // 1024, time.monotonic() - t0)
    return data


async def sample(bot, p) -> bytes:
    """O'yinchiga: rasmi komiksda qanday chiqishi (ikki bet). Rasmni olib bo'lmasa — bo'sh."""
    from .tale import sample as page
    pic = await faces(bot, [p["user_id"]])
    return await asyncio.to_thread(page, p["gang"], p["user_id"], pic) if pic else b""


def file(data, season, only=None) -> BufferedInputFile:
    return BufferedInputFile(data, f"Tokyo_Revengers_{season}-mavsum" + (f"_{only}-bob" if only else "") + ".pdf")


def caption(season) -> str:
    return (f"📖 <b>{season}-MAVSUM KITOBI</b>\n\nBu mavsumdagi janglar, taxt uchun kurash va bosqinlar bitta komiks-kitobda. Hammasi rostdan ham bo'lgan: balki sizning to'dangiz ham shu yerdadir!\n\n"
            "Choy damlang va o'qing. 🍵")


async def publish(bot, season, again=False) -> int:
    """Tugagan mavsum kitobini guruh, kanal va hamma o'yinchiga yuboradi (o'zi bir marta). Nechta o'yinchiga ketganini qaytaradi."""
    if not again and await db.get_setting(f"book_sent:{season}"):
        return 0
    if not await db.val("SELECT 1 FROM book WHERE season=? AND kind='fight' LIMIT 1", season):
        return 0
    try:
        data = await build(bot, season)
        fid = await upload(bot, data, season)
    except Exception as e:
        log.exception("kitob chiqmadi")
        fid, data = "", str(e)
    if not fid:
        for a in ADMIN_IDS:
            await msg.notify(bot, a, f"📖 {season}-mavsum kitobini tarqatib bo'lmadi. Kuzatuv → 📖 Kitob bo'limidan qayta urinib ko'ring.")
        return 0
    text = caption(season)
    async with db.hold():           # yuborildi deb belgilash va navbatga qo'yish birga
        await db.set_setting(f"book_sent:{season}", game.now())
        await db.set_setting(f"book_file:{season}", fid)
        if CHATS["group"]["id"]:
            await msg.notify(bot, CHATS["group"]["id"], text, file=fid)
        if CHATS["channel"]["id"]:
            await msg.notify(bot, CHATS["channel"]["id"], text, file=fid)
        n = await msg.broadcast(bot, text, file=fid)
        await db.run("DELETE FROM book WHERE season<=?", await game.season_no() - KEEP)
    return n


async def upload(bot, data, season) -> str:
    """Faylni bir marta (adminga) yuklaydi: qolganlarga shu file_id bilan tez ketadi."""
    for a in ADMIN_IDS:
        try:
            m = await msg.insist(lambda: bot.send_document(a, file(data, season), caption=f"📖 {season}-mavsum kitobi tayyor. Hozir hammaga yuborilyapti."))
            if m.document:
                return m.document.file_id
        except Exception as e:
            log.info("kitob adminga bormadi (%s): %s", a, e)
    return ""
