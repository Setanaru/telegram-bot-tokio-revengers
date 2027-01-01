"""🎀 Support girl'lar menyusi: ro'yxati, ochish, kartasi va darajasini oshirish."""
from aiogram import F, Router
from aiogram.types import CallbackQuery

from .. import game, girls, heroes
from ..data import *  # noqa: F401,F403
from ..ui import BACK, alert, grid, show, show_photo

router = Router()
HOME = [("🎀 Support girl", "sg"), BACK]


def about(key, lvl) -> str:
    n = girls.pct(key, lvl)
    lines = [f"⭐ Daraja: <b>{lvl}/{GIRL_MAX}</b>\n", {"income": f"Hamma hududlaringiz <b>{n}%</b> ko'proq yuan va oziq beradi.", "food": f"Butun to'da kuniga <b>{n}%</b> kam oziq yeydi.",
                                                    "save": f"To'da xarajatlari <b>{n}%</b> arzon."}[GIRLS[key]["kind"]]]
    lines.append(f"⬆️ Keyingi darajada: <b>{girls.pct(key, lvl + 1)}%</b>, eng yuqorisida: <b>{GIRLS[key]['pct']}%</b>" if lvl < GIRL_MAX else "✅ Eng yuqori darajada.")
    return "\n".join(lines) + (f"\n\n{GIRL_SAVES}" if GIRLS[key]["kind"] == "save" else "")


async def card(cb, uid, key, head="") -> None:
    p, lvl = await game.get_player(uid), (await girls.mine(uid))[key]
    c = girls.cost(key, lvl, p) if lvl < GIRL_MAX else 0
    await show_photo(cb, await heroes.pic(key), (head or f"<b>{girls.name(key)}</b>") + f"\n<i>{GIRLS[key]['line']}</i>\n\n{about(key, lvl)}" + (f"\n\n💴 Pulingiz: {game.money(p['yuan'])}" if c else ""),
                     [[(f"⬆️ {lvl + 1}-daraja — {game.money(c)}", f"sg:u:{key}:{lvl}")]] * bool(c) + [HOME])


async def menu(cb, uid):
    p, have = await game.get_player(uid), await girls.mine(uid)
    lines = ["🎀 <b>Support girl'lar</b>\n", "Jangga chiqmaydi, lekin butun to'dangizga yordam beradi. Hududga qo'yilmaydi, o'zi ishlaydi.\n"]
    lines += [f"<b>{girls.name(k)}</b> — {girls.skill(k, n)} (⭐ {n}/{GIRL_MAX})" for k, n in have.items()]
    total = [f"💴 Hamma hudud daromadi: <b>+{girls.total(have, 'income')}%</b>"] * bool(girls.total(have, "income"))
    if p["save"]:
        total.append(f"💸 Jami chegirmangiz: <b>{p['save']}%</b>")
    if d := girls.total(have, "food"):
        total.append(f"🍙 To'da <b>{d}%</b> kam yeyapti: kuniga {game.food_str(await game.daily_food(uid))}")
    if total:
        lines.append("\n" + "\n".join(total))
    lines.append(("\n" if have else "") + "<b>Packdan tushish ehtimoli</b>:\n" + "\n".join(f"{girls.name(k)} — {girls.grows(k)} · {c:.0f}%" + (" ✅" if k in have else "") for k, c in girls.odds().items()))
    lines.append(f"\n⭐ Yangi qiz 1-darajada keladi, {GIRL_MAX}-darajagacha yuanga oshirasiz.\n🔁 Ehtimollar doim bir xil. Sizda bori yana tushsa, o'rniga {game.money(GIRL_TWIN_YUAN)} beriladi.")
    lines.append("♻️ Yangi mavsumda o'chadi.")
    top = [(f"🎀 Ochish ({p['girl_rolls']} ta)", "sg:roll")] if p["girl_rolls"] else [("🎁 Pack olish", "vi:support")] if len(have) < len(GIRLS) else []
    await show(cb, "\n".join(lines), [top] * bool(top) + grid([(girls.name(k), f"sg:v:{k}") for k in have]) + [[("⬅️ Personajlar", "hx"), BACK]])


@router.callback_query(F.data == "sg")
async def cb_menu(cb: CallbackQuery, player):
    await menu(cb, player["user_id"])


@router.callback_query(F.data == "sg:roll")
async def cb_roll(cb: CallbackQuery, player):
    uid = player["user_id"]
    got = await girls.roll(uid)
    if not got:
        await alert(cb, "Tayyor aylantirish yo'q. U Support girl packidan keladi.")
        await menu(cb, uid)
        return
    key, new = got
    up = f"{GIRLS[key]['emoji']} {GIRLS[key]['name'].upper()}"
    if new:
        await card(cb, uid, key, f"🎲 Aylanyapti...\n\n🎉 <b>SIZGA {up} CHIQDI!</b>")
        return
    p = await game.get_player(uid)
    await show_photo(cb, await heroes.pic(key), f"🎲 Aylanyapti...\n\n🔁 <b>{up} YANA CHIQDI!</b>\n<i>U allaqachon sizning to'dangizda.</i>\n\n💴 O'rniga <b>{game.money(GIRL_TWIN_YUAN)}</b> berildi.",
                     [[(f"🎀 Yana ochish ({p['girl_rolls']} ta)", "sg:roll")]] * bool(p["girl_rolls"]) + [HOME])


@router.callback_query(F.data.regexp(r"^sg:u:\w+:\d+$"))
async def cb_up(cb: CallbackQuery, player):
    uid, (_, _, key, lvl) = player["user_id"], cb.data.split(":")
    if key not in await girls.mine(uid):
        await alert(cb, "Bu qiz sizda yo'q.")
        await menu(cb, uid)
        return
    if err := await girls.upgrade(uid, key, int(lvl)):
        await alert(cb, err)
    await card(cb, uid, key)


@router.callback_query(F.data.regexp(r"^sg:[vgh]:\w+(:\d+)?$"))       # g va h — eski xabarlardagi «hududga qo'yish» tugmalari
async def cb_girl(cb: CallbackQuery, player):
    _, act, key, *_ = cb.data.split(":")
    if key not in await girls.mine(player["user_id"]):
        await alert(cb, "Bu qiz sizda yo'q.")
        await menu(cb, player["user_id"])
        return
    if act != "v":
        await alert(cb, "🎀 Endi qizlarni hududga qo'yish shart emas: ular butun to'daga o'zi ishlaydi.")
    await card(cb, player["user_id"], key)
