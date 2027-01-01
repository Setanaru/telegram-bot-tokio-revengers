"""📢 Majburiy obuna: kanal va guruhni admin panelning o'zidan ulash."""
import html

from aiogram import F, Router
from aiogram.filters import ADMINISTRATOR, ChatMemberUpdatedFilter, Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, ChatMemberUpdated, Message

from .. import chats, config
from .. import msg as msg_
from ..ui import Admin, grid, kb, show, toast

router = Router()
for ob in (router.message, router.callback_query, router.my_chat_member):
    ob.filter(F.from_user.id.in_(config.ADMIN_IDS))
esc = lambda s: html.escape(str(s), quote=False)
SUBS_BACK = kb([[("📢 Majburiy obuna", "adm_subs"), ("🛠 Admin panel", "adm")]])


@router.callback_query(F.data == "adm_subs")
async def cb_subs(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Admin.chat)
    lines, off = ["📢 <b>Majburiy obuna</b>\n"], []
    for k in chats.KINDS:
        c = chats.CHATS[k]
        if not c["id"]:
            lines.append(f"{chats.NAMES[k]}: ❌ ulanmagan")
            continue
        ok = await chats.is_admin(cb.bot, c["id"])
        lines.append(f"{chats.NAMES[k]}: <b>{esc(c['title'] or c['id'])}</b>\n"
                     f"    {'✅ bot admin' if ok else '❌ bot admin emas — obunani tekshira olmaydi!'}\n"
                     f"    {'🔗 ' + esc(c['url']) if c['url'] else '''❌ havola yo'q — tugma chiqmaydi'''}")
        off.append((f"❌ {'Kanalni' if k == 'channel' else 'Guruhni'} uzish", f"adm_unsub:{k}"))
    lines.append("\n<b>Qanday ulanadi:</b>\n"
                 "1. Botni kanalga (yoki guruhga) <b>admin</b> qilib qo'shing — bot o'zi tanib, ulashni taklif qiladi.\n"
                 "2. Yoki shu yerga <code>@nomi</code> yoki <code>t.me/nomi</code> ni yozing.\n"
                 "3. Yopiq kanal: undan bitta postni shu yerga forward qiling. Yopiq guruh: guruhning o'zida /ulash deb yozing.\n\n"
                 "ℹ️ Obuna oynasi adminga va allaqachon a'zo bo'lganlarga chiqmaydi — 👁 tugmasi bilan ko'ring.")
    await show(cb, "\n".join(lines), grid(off) + [[("👁 Ko'rish", "adm_subview"), ("🔄 Yangilash", "adm_subs"), ("🛠 Admin panel", "adm")]])


@router.callback_query(F.data == "adm_subview")
async def cb_preview(cb: CallbackQuery):
    from ..middleware import SUB_TEXT, sub_keyboard
    await toast(cb)
    if any(c["id"] for c in chats.CHATS.values()):
        await cb.message.answer(SUB_TEXT, reply_markup=sub_keyboard())
    else:
        await cb.message.answer("❌ Kanal ham, guruh ham ulanmagan — o'yinchilardan obuna so'ralmayapti.", reply_markup=SUBS_BACK)


@router.callback_query(F.data.startswith("adm_unsub:"))
async def cb_unsub(cb: CallbackQuery, state: FSMContext):
    k = cb.data.split(":")[1]
    if k in chats.KINDS:
        await chats.save(k)
    await cb_subs(cb, state)


@router.callback_query(F.data.startswith("adm_sub:"))
async def cb_sub(cb: CallbackQuery):
    _, text = await chats.connect(cb.bot, int(cb.data.split(":")[1]))
    await show(cb, text, [[("📢 Majburiy obuna", "adm_subs"), ("🛠 Admin panel", "adm")]])


@router.message(Command("ulash"), F.chat.type.in_({"group", "supergroup"}))
async def cmd_connect(msg: Message):
    _, text = await chats.connect(msg.bot, msg.chat.id)
    await msg.answer(text)


@router.message(Admin.chat, F.chat.type == "private", ~F.text.startswith("/"))
async def msg_chat(msg: Message, state: FSMContext):
    origin = getattr(msg.forward_origin, "chat", None)
    ref = origin.id if origin else config._chat((msg.text or "").split("\n")[0])
    if not ref or (isinstance(ref, str) and ("/+" in ref or "joinchat" in ref or ref.startswith("@+"))):
        await msg.answer("❗ Yopiq kanal havolasidan taniy olmayman. Kanaldan bitta postni shu yerga forward qiling, "
                         "yopiq guruhda esa /ulash deb yozing.", reply_markup=SUBS_BACK)
        return
    ok, text = await chats.connect(msg.bot, ref)
    if ok:
        await state.clear()
    await msg.answer(text, reply_markup=SUBS_BACK)


@router.my_chat_member(ChatMemberUpdatedFilter(ADMINISTRATOR), F.chat.type.in_({"channel", "group", "supergroup"}))
async def on_promoted(event: ChatMemberUpdated):
    """Admin botni kanal/guruhga admin qildi — bir tugma bilan ulashni taklif qilamiz."""
    kind = "channel" if event.chat.type == "channel" else "group"
    if chats.CHATS[kind]["id"] in (str(event.chat.id), f"@{event.chat.username}"):
        return
    await msg_.notify(event.bot, event.from_user.id, f"{chats.NAMES[kind]}: bot <b>{esc(event.chat.title)}</b> da admin bo'ldi.\nMajburiy obunaga qo'shilsinmi?",
                      kb([[("✅ Ha, ulash", f"adm_sub:{event.chat.id}")], [("❌ Yo'q", "adm")]]))
