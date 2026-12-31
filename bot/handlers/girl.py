"""🎀 Support girl'lar menyusi: ochish, ko'chaga qo'yish, uyga qaytarish."""
from aiogram import F, Router
from aiogram.types import CallbackQuery

from .. import game, girls, heroes
from ..data import *  # noqa: F401,F403
from ..ui import BACK, alert, grid, show, show_photo

router = Router()
esc = game.esc
HOME = [("🎀 Support girl", "sg"), BACK]


def about(key) -> str:
    x = GIRLS[key]
    return (f"Hududga qo'ying: o'sha hudud <b>{x['pct']}%</b> ko'proq yuan va oziq beradi. Xohlagan payt boshqa hududga ko'chirasiz." if x["kind"] == "income" else
            f"Hududga qo'ying: qaysi hududda tursa ham, butun to'da kuniga <b>{x['pct']}%</b> kam oziq yeydi. Uyda tursa, ishlamaydi." if x["kind"] == "food" else
            f"Hududga qo'yish shart emas, o'zi ishlaydi: to'da xarajatlari <b>{x['pct']}%</b> arzon.\n\n{GIRL_SAVES}")


async def menu(cb, uid):
    p, have = await game.get_player(uid), await girls.mine(uid)
    left = girls.odds(await girls.missing(uid))
    lines = ["🎀 <b>Support girl'lar</b>\n", "Jangga chiqmaydi, lekin to'dangizga yordam beradi.\n"]
    for k, tid in have.items():
        where = "" if GIRLS[k]["kind"] == "save" else f"\n    📍 {esc((await game.get_territory(tid))['name'])}" if tid else "\n    ⚠️ uyda: hududga qo'ying"
        lines.append(f"<b>{girls.name(k)}</b> — {girls.skill(k)}{where}")
    if p["save"]:
        lines.append(f"\n💸 Jami chegirmangiz: <b>{p['save']}%</b>")
    if d := await girls.diet(uid):
        lines.append(("" if p["save"] else "\n") + f"🍙 To'da <b>{d}%</b> kam yeyapti: kuniga {game.food_str(await game.daily_food(uid))}")
    if left:
        lines.append(("\n" if have else "") + "<b>Hali sizda yo'q</b> (tushish ehtimoli):\n" + "\n".join(f"{girls.name(k)} — {girls.skill(k)} · {c:.0f}%" for k, c in left.items()))
        lines.append(f"\n🎁 {VIP_PACKS['support']['title']} bittasini random ochadi, takrorlanmaydi.")
    lines.append("♻️ Yangi mavsumda o'chadi.")
    top = [(f"🎀 Ochish ({p['girl_rolls']} ta)", "sg:roll")] if p["girl_rolls"] and left else [("🎁 Pack olish", "vi:support")] if left else []
    await show(cb, "\n".join(lines), [top] * bool(top) + grid([(girls.name(k) + ("" if tid or GIRLS[k]["kind"] == "save" else " ⚠️"), f"sg:v:{k}") for k, tid in have.items()])
               + [[("⬅️ Personajlar", "hx"), BACK]])


async def view(cb, uid, key):
    tid = (await girls.mine(uid))[key]
    t = await game.get_territory(tid) if tid else None
    inc = GIRLS[key]["kind"] != "save"
    rows = [[("🔁 Ko'chirish" if t else "📍 Hududga qo'yish", f"sg:g:{key}")] + ([("🏠 Uyga", f"sg:h:{key}")] if t else [])] if inc else []
    await show_photo(cb, await heroes.pic(key), f"<b>{girls.name(key)}</b>\n<i>{GIRLS[key]['line']}</i>\n\n{about(key)}"
                     + (f"\n\n📍 Hozir: <b>{esc(game.tname(t))}</b>" if t else "\n\n🏠 Hozir uyda, foyda bermayapti." if inc else ""), rows + [HOME])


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
                     [[("📍 Hududga qo'yish", f"sg:g:{key}")]] * (x["kind"] != "save") + [HOME])


@router.callback_query(F.data.regexp(r"^sg:[vgh]:\w+(:\d+)?$"))
async def cb_girl(cb: CallbackQuery, player):
    _, act, key, *arg = cb.data.split(":")
    uid = player["user_id"]
    have = await girls.mine(uid)
    if key not in have:
        await alert(cb, "Bu qiz sizda yo'q.")
        await menu(cb, uid)
        return
    err = ""
    if act == "h" and have[key]:
        err = await girls.place(uid, key, 0)
    elif act == "g" and arg:
        err = await girls.place(uid, key, int(arg[0]))
        if not err:
            await alert(cb, f"✅ {girls.name(key)} ishga tushdi: {girls.badge(key)}")
    elif act == "g" and GIRLS[key]["kind"] != "save":
        ts, busy = await game.territories_of(uid), await girls.posts(uid)
        ts.sort(key=lambda t: -game.rate(t))
        await show(cb, f"📍 <b>{girls.name(key)}</b> qaysi hududda tursin?\n\n" + ("Daromadi eng kattasi birinchi turibdi." if GIRLS[key]["kind"] == "income" else "Oziq tejashga hudud farq qilmaydi: daromad qizlari turmaganini tanlang.") if ts else "Sizda hudud yo'q.",
                   grid([(f"{game.tshort(t)} {int(game.rate(t))}¥" + (f" {GIRLS[busy[t['id']]]['emoji']}" if t["id"] in busy else ""), f"sg:g:{key}:{t['id']}") for t in ts]) + [[("⬅️ Orqaga", f"sg:v:{key}"), BACK]])
        return
    if err:
        await alert(cb, err)
    await view(cb, uid, key)
