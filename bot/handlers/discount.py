"""🏷 Admin: VIP do'kon chegirmasi."""
import html
import json

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import db, discount, game, staff
from .. import msg as msg_
from ..acts import log
from ..data import *  # noqa: F401,F403
from ..ui import Admin, alert, grid, kb, show
from .vip import som

router = Router()
router.message.filter(staff.Allowed())
router.callback_query.filter(staff.Allowed())
esc = lambda s: html.escape(str(s), quote=False)
BACK_ADM = [("🛠 Admin panel", "adm")]


async def draft() -> dict:
    d = {"pct": 20, "days": 1, "name": "", "packs": list(VIP_PACKS)} | json.loads(await db.get_setting("discount_draft") or "{}")
    d["packs"] = [k for k in VIP_PACKS if k in d["packs"]]
    return d


async def save(d) -> None:
    await db.set_setting("discount_draft", json.dumps(d))


def announce_text(d) -> str:
    return (f"🏷 <b>{esc(d['name'] or 'CHEGIRMA')}: −{d['pct']}%!</b>\n\n"
            + "\n".join(f"{VIP_PACKS[k]['title']} — <s>{som(VIP_PACKS[k]['price'])}</s> <b>{som(discount.price(k, d))}</b>" for k in VIP_PACKS if k in d["packs"])
            + f"\n\n⏳ Chegirma {game.left(d['until'] - game.now())} davom etadi. 💎 VIP do'konda!")


async def view():
    on, d = await discount.active(), await draft()
    if on:
        return (f"🏷 <b>Chegirma</b> — yoniq ✅\n\n{announce_text(on)}\n\n<i>Muddati tugasa o'zi o'chadi. Foizini o'zgartirish uchun avval to'xtating.</i>",
                [[("⛔ To'xtatish", "adm_ds:stop")], BACK_ADM])
    text = (f"🏷 <b>Chegirma</b> — o'chiq\n\n📉 Foiz: <b>−{d['pct']}%</b>\n⏳ Muddat: <b>{d['days']} kun</b>\n"
            f"🎉 Nomi: <b>{esc(d['name'] or 'CHEGIRMA')}</b>\n\n"
            + "\n".join(f"{'✅' if k in d['packs'] else '▫️'} {pk['title']} — {som(pk['price'])}"
                        + (f" → <b>{som(discount.cut(pk['price'], d['pct']))}</b>" if k in d["packs"] else "") for k, pk in VIP_PACKS.items())
            + "\n\nPackni ro'yxatga qo'shish yoki chiqarish uchun ustiga bosing.")
    keys = [("✅ " + pk["btn"].split(" ", 1)[1] if k in d["packs"] else pk["btn"], f"adm_ds:p:{k}") for k, pk in VIP_PACKS.items()]
    return text, [[(f"{n:+d}%".replace("-", "−"), f"adm_ds:c:{n}") for n in (-10, -5, 5, 10)],
                  [(f"{'• ' if d['days'] == n else ''}{n} kun", f"adm_ds:d:{n}") for n in DISCOUNT_DAYS],
                  [("🎉 Bayram nomini yozish", "adm_ds:name")],
                  *grid(keys), [("📢 Yoqish va hammaga e'lon qilish", "adm_ds:on:1")], [("🔕 E'lonsiz yoqish", "adm_ds:on:0"), *BACK_ADM]]


@router.callback_query(F.data.regexp(r"^adm_ds(:(stop|name|c:-?\d{1,2}|d:\d{1,2}|p:\w+|on:[01]))?$"))
async def cb_discount(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    _, act, arg = (cb.data.split(":") + ["", ""])[:3]
    d, on = await draft(), await discount.active()
    if act == "stop":
        if on:
            await discount.stop()
            await log(cb.from_user.id, f"Chegirma to'xtatildi (−{on['pct']}%)", "sale", "", f"−{on['pct']}% to'xtatdi")
        await show(cb, *await view())
        return
    if act and on:          # eski xabardagi tugma: ikki marta yoqilib, ikki marta e'lon ketmasin
        await alert(cb, "Chegirma allaqachon yoniq.")
        await show(cb, *await view())
        return
    if act == "name":
        await state.set_state(Admin.discount)
        await show(cb, "🎉 Chegirma nomini yozing (30 belgigacha).\nMasalan: <code>Yangi yil chegirmasi</code>\n\nNomsiz qoldirish uchun: <code>0</code>",
                   [[("❌ Bekor qilish", "adm_ds")]])
        return
    if act == "c":
        d["pct"] = max(DISCOUNT_MIN, min(DISCOUNT_MAX, d["pct"] + int(arg)))
    elif act == "d" and int(arg) in DISCOUNT_DAYS:
        d["days"] = int(arg)
    elif act == "p" and arg in VIP_PACKS:
        d["packs"] = [k for k in VIP_PACKS if (k in d["packs"]) != (k == arg)]
    elif act == "on":
        if not d["packs"]:
            await alert(cb, "Kamida bitta packni tanlang.")
            return
        now_on = await discount.start(d["pct"], d["days"], d["name"], d["packs"])
        await log(cb.from_user.id, f"Chegirma yoqildi: −{d['pct']}%, {d['days']} kun, {len(d['packs'])} ta pack", "sale", now_on["until"], f"−{d['pct']}%, {d['days']} kun")
        if arg == "1":
            text = announce_text(now_on)
            await msg_.group_post(cb.bot, text)
            await msg_.broadcast(cb.bot, text, kb([[("💎 VIP do'kon", "vip")]]))
        await show(cb, *await view())
        return
    await save(d)
    await show(cb, *await view())


@router.message(Admin.discount, F.text, ~F.text.startswith("/"))
async def msg_name(msg: Message, state: FSMContext):
    name = " ".join(msg.text.split())
    if len(name) > 30:
        await msg.answer("❗ 30 belgidan oshmasin. Qayta yozing:", reply_markup=kb([[("❌ Bekor qilish", "adm_ds")]]))
        return
    await state.clear()
    await save(await draft() | {"name": "" if name == "0" else name})
    text, rows = await view()
    await msg.answer(text, reply_markup=kb(rows))
