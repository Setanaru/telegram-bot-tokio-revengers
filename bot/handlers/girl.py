"""🎀 Support girl'lar menyusi: ro'yxati, ochish va kartasi."""
from aiogram import F, Router
from aiogram.types import CallbackQuery

from .. import game, girls, heroes
from ..data import *  # noqa: F401,F403
from ..ui import BACK, alert, grid, show, show_photo

router = Router()
HOME = [("🎀 Support girl", "sg"), BACK]


def about(key) -> str:
    x = GIRLS[key]
    return {"income": f"Hamma hududlaringiz <b>{x['pct']}%</b> ko'proq yuan va oziq beradi.", "food": f"Butun to'da kuniga <b>{x['pct']}%</b> kam oziq yeydi.",
            "save": f"To'da xarajatlari <b>{x['pct']}%</b> arzon.\n\n{GIRL_SAVES}"}[x["kind"]] + "\n\n✅ O'zi ishlaydi: hududga qo'yish shart emas."


async def menu(cb, uid):
    p, have = await game.get_player(uid), await girls.mine(uid)
    left = girls.odds(await girls.missing(uid))
    lines = ["🎀 <b>Support girl'lar</b>\n", "Jangga chiqmaydi, lekin butun to'dangizga yordam beradi. Hududga qo'yilmaydi, o'zi ishlaydi.\n"]
    lines += [f"<b>{girls.name(k)}</b> — {girls.skill(k)}" for k in have]
    total = [f"💴 Hamma hudud daromadi: <b>+{girls.total(have, 'income')}%</b>"] * bool(girls.total(have, "income"))
    if p["save"]:
        total.append(f"💸 Jami chegirmangiz: <b>{p['save']}%</b>")
    if d := girls.total(have, "food"):
        total.append(f"🍙 To'da <b>{d}%</b> kam yeyapti: kuniga {game.food_str(await game.daily_food(uid))}")
    if total:
        lines.append("\n" + "\n".join(total))
    if left:
        lines.append(("\n" if have else "") + "<b>Hali sizda yo'q</b> (tushish ehtimoli):\n" + "\n".join(f"{girls.name(k)} — {girls.skill(k)} · {c:.0f}%" for k, c in left.items()))
        lines.append(f"\n🎁 {VIP_PACKS['support']['title']} bittasini random ochadi, takrorlanmaydi.")
    lines.append("♻️ Yangi mavsumda o'chadi.")
    top = [(f"🎀 Ochish ({p['girl_rolls']} ta)", "sg:roll")] if p["girl_rolls"] and left else [("🎁 Pack olish", "vi:support")] if left else []
    await show(cb, "\n".join(lines), [top] * bool(top) + grid([(girls.name(k), f"sg:v:{k}") for k in have]) + [[("⬅️ Personajlar", "hx"), BACK]])


@router.callback_query(F.data == "sg")
async def cb_menu(cb: CallbackQuery, player):
    await menu(cb, player["user_id"])


@router.callback_query(F.data == "sg:roll")
async def cb_roll(cb: CallbackQuery, player):
    uid = player["user_id"]
    key = await girls.roll(uid)
    if not key:
        await alert(cb, "Tayyor aylantirish yo'q. U Support girl packidan keladi.")
        await menu(cb, uid)
        return
    x = GIRLS[key]
    await show_photo(cb, await heroes.pic(key), f"🎲 Aylanyapti...\n\n🎉 <b>SIZGA {x['emoji']} {x['name'].upper()} CHIQDI!</b>\n<i>{x['line']}</i>\n\n{about(key)}",
                     [HOME])


@router.callback_query(F.data.regexp(r"^sg:[vgh]:\w+(:\d+)?$"))       # g va h — eski xabarlardagi «hududga qo'yish» tugmalari
async def cb_girl(cb: CallbackQuery, player):
    _, act, key, *_ = cb.data.split(":")
    if key not in await girls.mine(player["user_id"]):
        await alert(cb, "Bu qiz sizda yo'q.")
        await menu(cb, player["user_id"])
        return
    if act != "v":
        await alert(cb, "🎀 Endi qizlarni hududga qo'yish shart emas: ular butun to'daga o'zi ishlaydi.")
    await show_photo(cb, await heroes.pic(key), f"<b>{girls.name(key)}</b>\n<i>{GIRLS[key]['line']}</i>\n\n{about(key)}", [HOME])
