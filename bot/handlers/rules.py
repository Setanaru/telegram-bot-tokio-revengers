"""🎛 Qoidalar va qiyinlik sahifasi (tune.py): faqat bosh adminda."""
import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import db, game, tune
from ..acts import log
from ..config import ADMIN_IDS
from ..data import VIP_PACKS
from ..tune import GROUPS, LEVELS, PACKS, RULES
from ..ui import Admin, alert, grid, kb, show

router = Router()
router.message.filter(F.from_user.id.in_(ADMIN_IDS))
router.callback_query.filter(F.from_user.id.in_(ADMIN_IDS))
ADM = ("🛠 Admin panel", "adm")


def val(key, v=None) -> str:
    return f"{game.num(tune.value(key) if v is None else v)}{RULES[key].unit}"


def default(key) -> int:
    return tune.hard() if RULES[key].group == "hard" else RULES[key].base


def full(key) -> str:
    """Qoidaning to'liq nomi: pack ichidagisida qaysi pack ekani ham."""
    g = RULES[key].group
    return f"{PACKS[g]} · {RULES[key].name}" if g in PACKS else RULES[key].name


def line(key, name="") -> str:
    was = f" <i>({'umumiy daraja' if RULES[key].group == 'hard' else 'asli'} {val(key, default(key))})</i>" if key in tune.OVER else ""
    return f"{name or RULES[key].name}: <b>{val(key)}</b>{was}"


def level(pct) -> str:
    return LEVELS.get(pct, f"{pct}%")


def home() -> tuple:
    changed = [k for k in RULES if k in tune.OVER]
    text = (f"🎛 <b>Qoidalar va qiyinlik</b>\n\n🔥 Qiyinlik: <b>{level(tune.hard())}</b> ({tune.hard()}%)\n\n"
            + ("✏️ <b>O'zgartirilganlari</b>\n" + "\n".join([line(k, full(k)) for k in changed[:40]] + [f"… va yana {len(changed) - 40} ta"] * (len(changed) > 40)) if changed else "Hamma qoida asl holatida.")
            + "\n\nO'zgartirish darrov kuchga kiradi, qo'llanma va quiz javoblari ham o'zi yangilanadi. O'yinchilarga xabar bormaydi.")
    return text, grid([(t, f"adm_tn:g:{g}") for g, t in GROUPS.items()], 2) + ([[("♻️ Hammasini asliga qaytarish", "adm_tn:z")]] if tune.OVER else []) + [[ADM]]


def packs() -> tuple:
    """Hamma pack: narxi va ichida nima bori."""
    from .vip import pack_lines, som
    return ("💎 <b>Packlar</b>\n\n" + "\n\n".join(f"<b>{p['title']}</b> — {som(p['price'])}" + (" ✏️" if any(RULES[x].group == f"k_{k}" for x in tune.OVER if x in RULES) else "") + f"\n{pack_lines(k) or 'ichi bo‘sh'}" for k, p in VIP_PACKS.items())
            + "\n\nNarxini yoki ichidagi miqdorni o'zgartirish uchun packni tanlang.",
            grid([(t, f"adm_tn:g:{g}") for g, t in PACKS.items()], 2) + [[("⬅️ Qoidalar", "adm_tn"), ADM]])


def group(g) -> tuple:
    if g == "pack":
        return packs()
    keys = [k for k, r in RULES.items() if r.group == g]
    if g in PACKS:
        text = (f"<b>{PACKS[g]}</b> — narxi va tarkibi\n\n" + "\n".join(line(k) for k in keys if tune.value(k) or k in tune.OVER)
                + "\n\nQaysi birini o'zgartirasiz? Hozir packda yo'q narsani ham qo'shsangiz bo'ladi. 0 qilsangiz, tarkibdan chiqadi.")
        mine = [[("♻️ Packni asliga qaytarish", f"adm_tn:k:{g}")]] if any(k in tune.OVER for k in keys) else []
        return text, grid([(RULES[k].name, f"adm_tn:r:{k}") for k in keys], 3) + mine + [[("⬅️ Packlar", "adm_tn:g:pack"), ADM]]
    text = f"🎛 <b>{GROUPS[g]}</b>\n\n" + "\n".join(line(k) for k in keys)
    rows = grid([(RULES[k].name, f"adm_tn:r:{k}") for k in keys], 2)
    if g == "hard":
        text += ("\n\nDaraja hamma xavfni birdan o'zgartiradi. Xohlasangiz, har birini alohida sozlaysiz.\n100% — eski, yengil holat.")
        rows = grid([(("• " if p == tune.hard() else "") + t, f"adm_tn:v:{p}") for p, t in LEVELS.items()], 2) + rows
    return text, rows + [[("⬅️ Qoidalar", "adm_tn"), ADM]]


def rule(key) -> tuple:
    r, v = RULES[key], tune.value(key)
    lo, hi = tune.fit(key, -10 ** 9), tune.fit(key, 10 ** 9)
    (small, big), step = r.steps, lambda d: (f"{'−' if d < 0 else '+'}{game.num(abs(d))}", f"adm_tn:s:{key}:{d}")
    text = (f"🎛 <b>{full(key)}</b>\n\nHozir: <b>{val(key)}</b>" + (f"\n{'Umumiy daraja' if r.group == 'hard' else 'Asli'}: {val(key, default(key))}" if key in tune.OVER else "")
            + (f"\n{r.see()}" if r.see else "") + (f"\n\n{r.note}" if r.note else "") + f"\n\nAniq sonni yozib yuborsangiz ham bo'ladi: {game.num(lo)} dan {game.num(hi)} gacha.")
    rows = [[step(-big), step(-small)] * (v > lo) + [step(small), step(big)] * (v < hi)]
    return text, rows + ([[("↩️ Asliga qaytarish", f"adm_tn:d:{key}")]] if key in tune.OVER else []) + [[(f"⬅️ {(GROUPS | PACKS)[r.group].split(' ', 1)[1]}", f"adm_tn:g:{r.group}"), ADM]]


async def put(uid, key, v) -> bool:
    """Bitta qoidani o'zgartiradi (v=None — asliga). O'zgarmagan bo'lsa — False."""
    was, r = tune.value(key), RULES[key]
    new = default(key) if v is None else tune.fit(key, v)
    if new == was and (v is not None or key not in tune.OVER):
        return False
    await tune.change({key: None if new == default(key) else new})
    await log(uid, f"Qoida «{full(key)}»: {val(key, was)} → {val(key, new)}")
    await db.release()          # yangi qiymat saqlangach kuchga kiradi, sahifa esa yangisini ko'rsatsin
    return True


@router.callback_query(F.data.regexp(r"^adm_tn(:(z|[gk]:\w{2,12}|[rd]:\w{2,24}|v:\d{2,3}|s:\w{2,24}:-?\d{1,6}))?$"))
async def cb_rules(cb: CallbackQuery, state: FSMContext):
    """g — guruh, r — bitta qoida, k — packni asliga, s — qadam, d — asliga, v — qiyinlik darajasi, z — hammasini asliga."""
    await state.clear()
    _, act, key, step = (cb.data.split(":") + [""] * 3)[:4]
    me = cb.from_user.id
    if act == "z" and tune.OVER:
        await tune.change(dict.fromkeys(tune.OVER))
        await log(me, "Hamma qoidalar asliga qaytarildi")
        await db.release()
        await alert(cb, "♻️ Hamma qoida asl holatiga qaytdi.")
    elif act == "k" and key in PACKS:
        await tune.change({k: None for k, r in RULES.items() if r.group == key and k in tune.OVER})
        await log(me, f"{PACKS[key]}: narxi va tarkibi asliga qaytarildi")
        await db.release()
        await show(cb, *group(key))
        return
    elif act == "g" and key in GROUPS | PACKS:
        await show(cb, *group(key))
        return
    elif act == "v" and int(key) in LEVELS:
        was = tune.hard()
        await tune.change({"hard": int(key)} | {k: None for k, r in RULES.items() if r.group == "hard"})
        if was != int(key):
            await log(me, f"Qiyinlik: {level(was)} → {level(int(key))}")
        await db.release()
        await show(cb, *group("hard"))
        return
    elif act in ("r", "s", "d") and key in RULES:
        if act == "s" and not await put(me, key, tune.value(key) + int(step)):
            await alert(cb, "Bundan nariga o'zgartirib bo'lmaydi.")
        elif act == "d":
            await put(me, key, None)
        await state.set_state(Admin.tune)
        await state.update_data(key=key)
        await show(cb, *rule(key))
        return
    await show(cb, *home())


@router.message(Admin.tune, F.text, ~F.text.startswith("/"))
async def msg_rule(msg: Message, state: FSMContext):
    key = (await state.get_data()).get("key")
    s = re.sub(r"[\s.,'’%¥]", "", msg.text)
    if key not in RULES:
        await state.clear()
        return
    lo, hi = tune.fit(key, -10 ** 9), tune.fit(key, 10 ** 9)
    if not re.fullmatch(r"[0-9]{1,9}", s) or not lo <= int(s) <= hi:
        await msg.answer(f"❗ {game.num(lo)} dan {game.num(hi)} gacha son yozing.", reply_markup=kb([[("⬅️ Orqaga", f"adm_tn:r:{key}")]]))
        return
    await put(msg.from_user.id, key, int(s))
    text, rows = rule(key)
    await msg.answer("✅ Saqlandi.\n\n" + text, reply_markup=kb(rows))
