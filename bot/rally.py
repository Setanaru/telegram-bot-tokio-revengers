"""✊ Takemichi yurishi: Kisaki taxtda turganda Takemichi hamma to'dadan odam va personaj so'raydi, muddat tugagach hammasi birga chorrahaga boradi.
Yutsa, Kisaki ketadi va taxt bo'sh qoladi. Yutqazsa, Kisakining yiqilgan odamlari o'rni to'lmaydi. Urush ochiq bo'lishi shart emas."""
import json
from datetime import datetime

from . import db, game, heroes, invasion, msg
from .battle import death_rate
from .data import *  # noqa: F401,F403
from .progress import TZ, add_xp, track

esc, num, now = game.esc, game.num, game.now
RID = -7                # yurishdagilar members.status='border' va shu invasion_id bilan turadi (bosqin raqamlari musbat)
T = "😭 <b>Takemichi</b>"
BEATS = (       # jang boshlangandan keyin necha soniyada: natija hali noma'lum
    (200, "😭 <b>YIQILDI. YANA TURDI</b>\n\nChorrahada qulog'ni kar qiladigan shovqin. Takemichi birinchi zarbadayoq yerga quladi. Turdi. Yana quladi. Yana turdi.\n\n"
          "— Nega yiqilib qolmaysan?! — baqirdi Kisakining yigitlaridan biri.\n— Chunki orqamda ular turibdi, — dedi u labidagi qonni artib.\n\nOrqasidagi saf bir qadam oldinga yurdi."),
    (420, "🐍 <b>KO'ZMA-KO'Z</b>\n\nOlomon ichida yo'l ochildi. Kisaki taxt zinasida, ko'zoynagi chiroqda yaltirab turibdi.\n\n— Sen hech qachon qahramon bo'lmagansan, Takemichi.\n"
          "— Bilaman. Men yig'loqman. Lekin bugun <b>yolg'iz emasman</b>.\n\nIkkalasi bir vaqtda qadam tashladi. Oxirgi to'qnashuv boshlandi..."))


async def state():
    return json.loads(await db.get_setting("rally") or "null")


async def save(s) -> None:
    await db.set_setting("rally", json.dumps(s) if s else "")


async def calling():
    """Odam yig'ish ketyaptimi: holati yoki None."""
    s = await state()
    return s if s and s["stage"] == "call" and s["until"] > now() else None


async def foe():
    """Kisaki hozir taxtdami: chorraha qatori yoki None."""
    hq = await game.get_hq()
    return hq if (game.garrison(hq) or {}).get("kis") else None


async def crowd() -> dict:
    """{sardor: nechta odam bergan}"""
    return {r["owner_id"]: r["c"] for r in await db.all("SELECT owner_id, COUNT(*) c FROM members WHERE status='border' AND invasion_id=? GROUP BY 1 ORDER BY c DESC", RID)}


async def squad() -> list:
    return await db.all("SELECT * FROM heroes WHERE status='border' ORDER BY id")


async def summary() -> str:
    c, hs, hq = await crowd(), await squad(), await foe()
    return (f"😭 Takemichi safida: <b>{num(sum(c.values()))} kishi</b>, {len(c)} ta to'da" + (f"\n🦸 Personajlar: {heroes.flock(hs)}" if hs else "")
            + (f"\n🐍 Kisaki odamlari: <b>{num(sum(game.npc_counts(hq).values()))} kishi</b>" if hq else ""))


def markup():
    from .ui import kb
    return kb([[("✊ Takemichiga odam berish", "tk")]])


@db.whole
async def start(bot, minutes=RALLY_MIN) -> str:
    """Takemichi odam so'raydi. Bo'lmasa — sababi."""
    if await state():
        return "Yurish allaqachon ketyapti."
    if not await foe():
        return "Kisaki hozir taxtda emas."
    if await invasion.current():
        return "Hozir bosqin ketyapti. Avval u tugasin."
    until = now() + minutes * 60
    await save({"stage": "call", "at": now(), "until": until, "told": 0})
    text = (f"😭 <b>TAKEMICHI KELDI!</b>\n\nYomg'ir. Shibuya chorrahasiga yaqin tor ko'cha. Yirtiq kurtkali, yuzi ko'kargan bir yigit to'dalarning eshigini birma-bir taqillatyapti.\n\n"
            "— Men Takemichi Hanagaki. Zo'r urisholmayman, bilaman, — ovozi titradi. — Lekin Kisaki hammangizni aldadi. Bir-biringizga qarshi qo'ydi. Do'stlaringizni o'ziga ishlatdi. "
            "Yolg'iz borsam, yiqilaman. <b>Birga borsak, u yiqiladi.</b>\n\nU boshini egdi. Yomg'irmi, ko'z yoshimi, bilib bo'lmadi.\n\n— Iltimos. Menga odam bering.\n\n"
            + await summary() + f"\n\n⏱ Yurish: <b>{datetime.fromtimestamp(until, TZ):%H:%M}</b> da. Ungacha odam va bitta personaj bering.\n"
            "🎩 Yutsak, Kisaki quladi va taxt <b>bo'sh</b> qoladi: chorraha hech kimniki emas.\n🏥 Yaralanganlar kasalxonaga yotadi, omon qolganlar joyiga qaytadi.")
    await msg.group_post(bot, text, channel=False, markup=markup())
    await msg.broadcast(bot, text, markup())
    return ""


async def home() -> int:
    """Yurishdagi hamma joyiga qaytadi."""
    n = await invasion.back_to_post("invasion_id=?", RID)
    await heroes.back_to_post()
    return n


@db.whole
async def cancel(bot, why="Yurish bekor qilindi.") -> None:
    if not await state():
        return
    await save(None)
    n = await home()
    await msg.group_post(bot, f"😭 <b>Takemichi yurishi to'xtadi</b>\n\n{why} {num(n)} kishi joyiga qaytdi.", channel=False)


# ------------------------------------------------------------------ odam berish
@db.whole
async def send(uid, utype, n) -> int:
    """Uydagilar (n=0 — shu turdagi hammasi)."""
    if not await calling():
        return 0
    await game.consume_food(uid)
    return await db.change("UPDATE members SET status='border', invasion_id=? WHERE id IN (SELECT id FROM members WHERE owner_id=? AND status='home' AND secret=0 AND type=? LIMIT ?)", RID, uid, utype, n or -1)


@db.whole
async def send_guards(uid, tid) -> int:
    """Bitta ko'cha qo'riqchilari. Ko'chasi esida turadi: omon qolgani postiga qaytadi."""
    if not await calling() or await game.fight_end(tid):
        return 0
    await game.consume_food(uid)
    return await db.change("UPDATE members SET status='border', invasion_id=? WHERE owner_id=? AND status='guard' AND secret=0 AND territory_id=?", RID, uid, tid)


@db.whole
async def send_hero(uid, hid) -> tuple:
    if not await calling():
        return False, "Kech qoldingiz: yurish boshlangan yoki tugagan."
    h = next((x for x in await invasion.hero_choice(uid) if x["id"] == hid), None)
    if not h:
        return False, "Bu personaj hozir band yoki och."
    if uid in await heroes.at_border():
        return False, "Personajingiz safda turibdi: har to'dadan bittadan."
    if not (await crowd()).get(uid):
        return False, "Avval odam bering, personaj ularga yetakchi bo'ladi."
    if not await db.change("UPDATE heroes SET status='border' WHERE id=? AND status=?", hid, h["status"]):
        return False, "Bu personaj hozir band."
    return True, f"{heroes.name(h)} Takemichining yoniga turdi!"


# ------------------------------------------------------------------ jang
@db.whole
async def resolve(bot) -> None:
    hq = await foe()
    ours = await db.all("SELECT * FROM members WHERE status='border' AND invasion_id=?", RID)
    by = {}
    for m in ours:
        by.setdefault(m["owner_id"], []).append(m)
    who = {u: await game.get_player(u) for u in by}
    units = {u: [game.make_unit(m, 1.0, who[u]) for m in ms] for u, ms in by.items()}
    for h in await squad():
        if h["user_id"] in units:
            heroes.join(h, units[h["user_id"]])
    for u in (x for us in units.values() for x in us):         # Takemichi hammaga dalda beradi
        u["mult"] *= 1 + RALLY_BUFF
        u["hp"] *= 1 + RALLY_BUFF
        u["max"] *= 1 + RALLY_BUFF
    power = {u: game.side_power(x) for u, x in units.items()}
    mine, foes = [x for us in units.values() for x in us], game.npc_units(hq)
    n0 = len(foes)
    edge = game.matchup([mine, foes])
    a, b = game.side_power(mine) * edge[0], game.side_power(foes) * edge[1]
    w, st = game.simulate([mine, foes])
    won = w == 0
    down = [u for u in mine if u["hp"] <= 0]
    lost = await game.handle_wounded([u for u in down if not u.get("hero")], False, death_rate(a, b, won))
    hurt = await heroes.after_battle(down)
    left = [u for u in foes if u["hp"] > 0]
    kills, xp = {}, RALLY_XP[0] if won else RALLY_XP[1]
    for u in mine:
        o = u["hero"]["user_id"] if u.get("hero") else u["owner"]
        kills[o] = kills.get(o, 0) + u.get("kills", 0)
    await save(None)
    await home()
    top = sorted(power, key=lambda u: -power[u])
    dead = sum(r[0] + r[2] for r in lost.values())
    tail = (f"\n\n📊 Takemichi safi: {num(len(ours))} kishi, {len(by)} ta to'da. ☠️ {num(dead)} kishidan ayrildik, 🏥 {num(sum(r[1] for r in lost.values()))} kishi yaralandi.\n"
            f"🐍 Kisakidan {num(n0 - len(left))} kishi yiqildi.\n\n🎖 <b>Eng katta kuch berganlar</b>\n" + "\n".join(f"{i}. {esc(who[u]['gang'])} — {num(len(by[u]))} kishi" for i, u in enumerate(top[:5], 1))
            + ("\n\n" + "\n".join(heroes.fired(st, ("Takemichi safi", "Kisaki"))) if heroes.fired(st, ("Takemichi safi", "Kisaki")) else ""))
    if won:
        text = ("😭 <b>TAKEMICHI YUTDI!</b>\n\nOxirgi zarba sekin edi. Hamma ko'rdi. Kisaki ham ko'rdi, lekin qocholmadi: orqasida endi hech kim yo'q edi.\n\n"
                "Ko'zoynak asfaltga tushib, chil-chil sindi. Takemichi uning ustida turib, bolalardek yig'lardi.\n\n— Yutdik... Yutdik-ku...\n\nChorrahada yuzlab ovoz birdan hayqirdi.\n\n— Taxt-chi? Kim o'tiradi? — so'radi kimdir.\n— Hech kim, — dedi Takemichi ko'zini artib. — Bugun u bo'sh tursin." + tail + "\n\n🎩 Kisaki quladi. Chorraha egasiz, Tokio Donsiz qoldi. Uni faqat urush ochilganda kelib egallash mumkin.")
    else:
        await db.run("UPDATE territories SET garrison=? WHERE id=?", json.dumps(game.garrison(hq) | {"units": game.count_members(left)}), hq["id"])
        text = ("😭 <b>TAKEMICHI YIQILDI</b>\n\nBu safar u turolmadi. Do'stlari uni qo'ltig'idan ko'tarib, yomg'ir ichida olib ketishdi.\n\n— Ko'rdingmi? Qahramon yo'q, — dedi Kisaki. Lekin ovozi titradi: atrofida turganlar ancha kamayib qolgan edi.\n\n"
                "Takemichi boshini ko'tardi:\n— Men... yana kelaman." + tail
                + f"\n\n🎩 Chorrahada yana <b>{num(len(left))} kishi</b> qoldi, yiqilganlar o'rniga yangisi kelmaydi. Urush paytida kim ularni yengsa, o'sha Don bo'ladi.")
    await msg.group_post(bot, text, channel=False)
    for r in await db.all("SELECT user_id FROM players WHERE banned=0"):
        u = r["user_id"]
        if u not in by:
            await game.info(bot, u, text)
            continue
        await track(u, "kill", kills.get(u, 0))
        await add_xp(u, xp)
        await game.notify(bot, u, text + f"\n\n👤 <b>Siz uchun</b>\n🩸 {game.loss_text(lost[u]) if u in lost else 'Hamma odamingiz omon qoldi!'}" + (f"\n{hurt[u]}" if u in hurt else "") + f"\n✨ +{xp} obro'")
    if won:
        from . import book
        await book.add("kis", stage="fall", gang="Takemichi")
        await game.dethrone()           # hikoyani kisaki.rule() o'zi yopadi
        await db.set_setting("throne_free", 1)      # Don tayinlanmaydi: taxtni faqat urushda kelib egallash mumkin


@db.whole
async def plan(bot) -> None:
    """Bir martalik yurish: RALLY_DAY kuni 20:00 dan keyin birinchi tekshiruvda boshlanadi (bot kechroq yonsa ham)."""
    t = datetime.fromtimestamp(now(), TZ)
    if f"{t:%Y-%m-%d}" != RALLY_DAY or not RALLY_FROM <= t.hour * 60 + t.minute < RALLY_LAST or await db.get_setting("rally_day") == RALLY_DAY:
        return
    await db.set_setting("rally_day", RALLY_DAY)
    why = await start(bot, min(RALLY_MIN, RALLY_END - t.hour * 60 - t.minute))       # tungi voqeadan oldin tugasin
    if why:
        from .config import ADMIN_IDS
        for a in ADMIN_IDS:
            await game.notify(bot, a, f"😭 Takemichi yurishi boshlanmadi: {why}")


async def tick(bot) -> None:
    await plan(bot)
    await step(bot)


@db.whole
async def step(bot) -> None:
    s, ts = await state(), now()
    if not s:
        return
    if not await foe():
        await cancel(bot, "Kisaki taxtdan ketgan.")
    elif await invasion.current():
        await cancel(bot, "Shaharga bosqin kelyapti, hamma chegaraga kerak.")
    elif s["stage"] == "call" and ts >= s["until"]:
        if not await crowd():
            await cancel(bot, "Hech kim odam bermadi. Takemichi yomg'irda yolg'iz qoldi.")
            return
        await save({"stage": "fight", "at": ts, "beat": 0})
        text = (f"✊ <b>YURISH BOSHLANDI!</b>\n\nTakemichi oldinda. U orqasiga qaradi va qotib qoldi: ko'cha to'la odam.\n\n— Shuncha... men uchunmi?\n— Sen uchun emas, yig'loq, — kuldi kimdir. — <b>Tokio uchun.</b>\n\n"
                + await summary() + f"\n\n⏱ Jang {RALLY_FIGHT_MIN} daqiqa davom etadi.")
        await msg.group_post(bot, text, channel=False)
        for u in await crowd():
            await game.notify(bot, u, text)
    elif s["stage"] == "call" and s["until"] - s["at"] > 25 * 60 and (k := 2 if s["until"] - ts <= 15 * 60 else 1 if ts >= (s["at"] + s["until"]) // 2 else 0) > s["told"]:
        await save(s | {"told": k})
        text = f"⏰ <b>Takemichi {game.left(s['until'] - ts)}dan keyin yo'lga chiqadi!</b>\n\n— Yana ozgina odam bo'lsa... — dedi u safni sanab.\n\n" + await summary()
        await msg.group_post(bot, text, channel=False, markup=markup())
        await msg.broadcast(bot, text, markup())
    elif s["stage"] == "fight":
        if ts >= s["at"] + RALLY_FIGHT_MIN * 60:
            await resolve(bot)
        elif s["beat"] < len(BEATS) and ts >= s["at"] + BEATS[s["beat"]][0]:
            await save(s | {"beat": s["beat"] + 1})
            await msg.group_post(bot, BEATS[s["beat"]][1], channel=False)
