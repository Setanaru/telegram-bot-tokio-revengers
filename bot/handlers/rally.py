"""✊ Takemichi yurishi: o'yinchi odam va personaj beradi, admin boshlaydi yoki to'xtatadi."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from .. import game, heroes, invasion, msg, rally
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..ui import BACK, alert, grid, show
from .admin import log

router = Router()
owner = F.from_user.id.in_(ADMIN_IDS)


async def page(cb, uid):
    s = await rally.state()
    if not s:
        await show(cb, "😭 <b>Takemichi yurishi</b>\n\nHozir yurish yo'q.", [[BACK]])
        return
    if not await rally.calling():
        await show(cb, "😭 <b>Takemichi yurishi</b>\n\n⚔️ Chorrahada jang ketyapti! Natija tez orada.\n\n" + await rally.summary(), [[("🔄 Yangilash", "tk"), BACK]])
        return
    home, lead = await game.home_counts(uid), (await heroes.at_border()).get(uid)
    guards, mine = sum(sum(c.values()) for _, c in await invasion.posts(uid)), (await rally.crowd()).get(uid, 0)
    rows = [[(f"+10 {UNITS[u]['emoji']}", f"tk:s:{u}:10"), (f"Hamma {UNITS[u]['emoji']} ({home[u]})", f"tk:s:{u}:0")] for u in UNIT_ORDER if home[u]]
    if sum(home.values()):
        rows.append([("🚀 Uydagi hammani berish", "tk:s:all:0")])
    if guards:
        rows.append([(f"🛡 Qo'riqchilarni ham ({guards})", "tk:g")])
    if mine and not lead and await heroes.mine(uid):
        rows.append([("🦸 Personaj berish", "tk:h")])
    await show(cb, "😭 <b>Takemichi odam so'rayapti</b>\n\n— Yolg'iz borsam, yiqilaman. Birga borsak, Kisaki yiqiladi.\n\n" + await rally.summary()
               + f"\n\n⏱ Yurishgacha: <b>{game.left(s['until'] - game.now())}</b>\n\n👥 Siz berdingiz: <b>{mine} kishi</b>" + (f" va {heroes.name(lead)}" if lead else "") + f"\n🏠 Uyda: {game.count_str(home)}\n\n"
               "🎩 Yutsak, Kisaki quladi, taxt bo'sh qoladi.\n🏥 Yiqilganlarning bir qismi halok bo'ladi, qolgani kasalxonaga yotadi. Palata yetmasa, ketib qoladi.\n🔒 Berilgan odamni qaytarib bo'lmaydi, jangdan keyin o'zi qaytadi.",
               rows + [[("🔄 Yangilash", "tk"), BACK]])


async def told(cb, player, n):
    if n:
        await msg.group_post(cb.bot, f"✊ <b>{game.esc(player['gang'])}</b> Takemichiga {n} kishi berdi!\n\n" + await rally.summary(), minor=True, kind=None, markup=rally.markup())
    await alert(cb, f"✊ {n} kishi Takemichi safiga qo'shildi!" if n else "Beradigan odam yo'q yoki yurish boshlangan.")
    await page(cb, player["user_id"])


@router.callback_query(F.data == "tk")
async def cb_page(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    await page(cb, player["user_id"])


@router.callback_query(F.data.regexp(r"^tk:s:(all|talaba|bezori|mopedchi|kaltakchi):(0|10)$"))
async def cb_send(cb: CallbackQuery, player):
    _, _, u, n = cb.data.split(":")
    await told(cb, player, sum([await rally.send(player["user_id"], x, int(n)) for x in (UNIT_ORDER if u == "all" else [u])]))


@router.callback_query(F.data.in_({"tk:g", "tk:gg"}))
async def cb_guards(cb: CallbackQuery, player):
    uid = player["user_id"]
    if cb.data == "tk:g":
        await show(cb, "🛡 <b>Qo'riqchilarni ham berasizmi?</b>\n\nHamma hududingiz himoyasiz qoladi. Omon qolganlar jangdan keyin o'z postiga qaytadi.",
                   [[("✊ Ha, hammasini", "tk:gg"), ("❌ Yo'q", "tk")]])
        return
    await told(cb, player, sum([await rally.send_guards(uid, t["id"]) for t, _ in await invasion.posts(uid)]))


@router.callback_query(F.data.regexp(r"^tk:h(:\d{1,12})?$"))
async def cb_hero(cb: CallbackQuery, player):
    uid = player["user_id"]
    if cb.data != "tk:h":
        ok, text = await rally.send_hero(uid, int(cb.data[5:]))
        if ok:
            await msg.group_post(cb.bot, f"✊ <b>{game.esc(player['gang'])}</b> Takemichiga personaj berdi: {text}\n\n" + await rally.summary(), minor=True, kind=None, markup=rally.markup())
        await alert(cb, ("" if ok else "❗ ") + text)
        await page(cb, uid)
        return
    hs = await invasion.hero_choice(uid)
    await show(cb, "🦸 <b>Takemichining yoniga kim turadi?</b>\n\nHar to'dadan bittadan. Yigitlaringizni kuchaytiradi va o'zi ham jang qiladi. "
                   f"Yiqilsa o'lmaydi, {HERO_REST_H} soat dam oladi." + ("" if hs else "\n\n⚠️ Hamma personajingiz band, dam olyapti yoki och."),
               grid([(f"{heroes.name(h)} 💪{game.num(heroes.stats(h)['pw'])}", f"tk:h:{h['id']}") for h in hs]) + [[("⬅️ Orqaga", "tk"), BACK]])


# ------------------------------------------------------------------ admin
@router.callback_query(owner, F.data.in_({"adm_tk", "adm_tk:go", "adm_tk:off"}))
async def cb_admin(cb: CallbackQuery):
    act = cb.data[7:]
    if act == "go":
        why = await rally.start(cb.bot)
        await alert(cb, f"❗ {why}" if why else "✊ Takemichi odam yig'yapti!")
        if not why:
            await log(cb.from_user.id, "Takemichi yurishi boshlandi")
    elif act == "off" and await rally.state():
        await rally.cancel(cb.bot)
        await log(cb.from_user.id, "Takemichi yurishi bekor qilindi")
    s, end = await rally.state(), [("🐍 Kisaki", "adm_kis"), ("🛠 Admin panel", "adm")]
    if s:
        await show(cb, "😭 <b>Takemichi yurishi</b>\n\n" + (f"✊ Odam yig'yapti, yana {game.left(max(1, s['until'] - game.now()))}" if s["stage"] == "call" else "⚔️ Jang ketyapti") + "\n\n" + await rally.summary(),
                   [[("🔄 Yangilash", "adm_tk"), ("🛑 Bekor qilish", "adm_tk:off")], end])
        return
    await show(cb, f"😭 <b>Takemichi yurishi</b>\n\nTakemichi {RALLY_MIN} daqiqa hamma to'dadan odam va personaj so'raydi, keyin chorrahadagi Kisakiga hujum qiladi. Jang {RALLY_FIGHT_MIN} daqiqa. Urush ochiq bo'lishi shart emas.\n\n"
                   "🎩 Yutsa, Kisaki quladi va taxt bo'sh qoladi.\n\n" + ("🐍 Kisaki hozir taxtda." if (ok := bool(await rally.foe())) else "Kisaki hozir taxtda emas, yurish boshlab bo'lmaydi."),
               [[("✊ Hozir boshlash", "adm_tk:go")]] * ok + [end])
