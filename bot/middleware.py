"""Har bir xabar va tugma bosilishidan oldin: navbat, blok, obuna va ro'yxatdan o'tish tekshiruvi."""
import asyncio
import logging
import re
import time
from contextlib import suppress

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message

from . import bank, bans, chats, db, flash, game, msg, premium, quiz, staff, sure, watch
from .config import ADMIN_IDS
from .ui import Reg, alert, kb, toast

log = logging.getLogger(__name__)

SUB_TEXT = ("🏯 <b>TOKYO REVENGERS</b> o'yiniga xush kelibsiz!\n\n"
            "O'yinni boshlash uchun rasmiy kanal va guruhimizga obuna bo'ling, "
            "so'ng «✅ Tekshirish» tugmasini bosing.")
SUB_CACHE_SEC = 300       # obuna 5 daqiqada bir tekshiriladi — har tugmada emas
MAX_WAITING = 3           # bitta odamdan navbatda turadigan bosishlar
GROUP_COMMANDS = ("/status", "/top")

_sub_ok: dict[int, float] = {}
_locks: dict[int, asyncio.Lock] = {}
_waiting: dict[int, int] = {}


def sub_keyboard():
    rows = []
    for k in chats.KINDS:
        if chats.CHATS[k]["id"] and chats.CHATS[k]["url"]:
            rows.append([(chats.NAMES[k], chats.CHATS[k]["url"])])
    rows.append([("✅ Tekshirish", "check_sub")])
    return kb(rows)


async def is_subscribed(bot, uid, fresh=False) -> bool:
    if not fresh and _sub_ok.get(uid, 0) > time.monotonic():
        return True
    for k in chats.KINDS:
        chat = chats.CHATS[k]["id"]
        if not chat:
            continue
        try:
            m = await bot.get_chat_member(chat, uid)
        except msg.SHAKY as e:          # Telegram bir lahza javob bermadi: o'yindagi odam qulflanib qolmasin, admin ham bekorga bezovta bo'lmasin
            log.info("obuna tekshirilmadi: %s", e)
            return uid in _sub_ok or uid in ADMIN_IDS or bool(await game.get_player(uid))
        except Exception as e:
            await chats.report(bot, k, e)
            # avval tekshirilgan odam va admin Telegram xatosi tufayli qulflanib qolmasin
            return uid in _sub_ok or uid in ADMIN_IDS
        if m.status in ("member", "administrator", "creator"):
            continue
        if m.status == "restricted" and getattr(m, "is_member", False):
            continue
        _sub_ok.pop(uid, None)
        return False
    _sub_ok[uid] = time.monotonic() + SUB_CACHE_SEC
    return True


async def ask_name(target: Message):
    await target.answer("📝 Ro'yxatdan o'tish\n\nAvvalo personajingizga ism bering (2–20 belgi):")


async def remember_inviter(event, uid):
    """/start r12345 — kim taklif qilganini ro'yxatdan o'tishdan oldin eslab qoladi."""
    m = re.match(r"^/start r(\d{1,15})$", (event.text or "").strip()) if isinstance(event, Message) else None
    if m and int(m[1]) != uid and await game.get_player(int(m[1])):
        await db.run("INSERT OR IGNORE INTO referrals(user_id, inviter) VALUES(?,?)", uid, int(m[1]))


async def remember_payload(event, uid):
    """/start promo_KOD, fest, gift_5 (sovg'a havolasi) yoki gw5-... (sovg'a o'yini yutildi), cz... (kazinoda tikildi) — obuna yoki ro'yxatdan o'tish tugagach bajariladi."""
    m = re.match(r"^/start (promo_[\w-]{3,30}|fest|gift_\d{1,9}|gw\d{1,9}-[\w-]{1,60}|cz\d{3}[\w-]{1,60}|kazino|sa\d{1,9}-[ut]-[a-z2-7]{8})$", (event.text or "").strip()) if isinstance(event, Message) else None
    if m:
        await db.run("INSERT OR REPLACE INTO pending(user_id, payload, at) VALUES(?,?,?)", uid, m[1], game.now())


class GateMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if not isinstance(event, CallbackQuery):
            return await self.enter(handler, event, data)
        # har bir bosishga albatta javob qaytadi: aks holda tugma «yuklanmoqda» bo'lib aylanib turadi
        try:
            return await self.enter(handler, event, data)
        except Exception:
            await alert(event, "⚠️ Kutilmagan xato. Bosh menyudan (/menu) qayta urinib ko'ring.")
            raise
        finally:
            if event.id not in premium.ANSWERED:
                with suppress(Exception):
                    await event.answer()
            premium.ANSWERED.discard(event.id)

    async def enter(self, handler, event, data):
        user = data.get("event_from_user")
        if user is None:
            return await handler(event, data)
        if isinstance(event, Message) and event.chat.type != "private":
            # guruhda faqat /status va /top ga javob beramiz
            if event.migrate_to_chat_id and chats.CHATS["group"]["id"] == str(event.chat.id):
                await chats.save("group", event.migrate_to_chat_id, chats.CHATS["group"]["url"], chats.CHATS["group"]["title"])
                return          # oddiy guruh superguruhga aylandi — raqami o'zgaradi
            text = (event.text or "").split()
            command = text[0].split("@")[0].lower() if text else ""
            if quiz.silent(event):          # quiz ketyapti: guruhda hech kim, admin ham yoza olmaydi
                try:
                    if command == "/quiz" and (user.id in ADMIN_IDS or staff.can(user.id, "quiz")):
                        await handler(event, data)          # /quiz stop ishlayveradi, keyin u ham o'chadi
                finally:
                    if quiz.RUN:
                        quiz.hush(data["bot"], event)
                return
            if command == "/quiz" and event.sender_chat and event.sender_chat.id == event.chat.id:
                await event.reply("🧠 Anonim admin sifatida yozdingiz — kimligingizni ko'ra olmayapman. "
                                  "Anonimlikni o'chiring yoki botning shaxsiy chatida /quiz 10 deb yozing.")
                return
            if command in ("/ulash", "/quiz") and user.id in ADMIN_IDS or command == "/quiz" and staff.can(user.id, "quiz"):
                return await handler(event, data)
            if command not in GROUP_COMMANDS:
                return
            player = await game.get_player(user.id)
            if not (player and player["banned"]):
                data["player"] = player
                token = premium.ASKED.set(not await premium.vip_chat(user.id))     # oddiy a'zo so'ragan javob oddiy emojida, VIPniki premium
                try:
                    return await handler(event, data)
                finally:
                    premium.ASKED.reset(token)
            return
        if isinstance(event, CallbackQuery) and event.message and event.message.chat.type != "private" and (event.data or "").startswith("nv:"):
            # guruhdagi tanlov: guruhga ro'yxat yoki obuna so'rovi chiqmasin
            player = await game.get_player(user.id)
            if not player or player["banned"]:
                await alert(event, "⛔ Siz bloklangansiz." + bans.told(player) if player else f"Avval botda to'da tuzing: @{(await data['bot'].me()).username}")
                return
            data["player"] = player
            async with db.hold():
                return await handler(event, data)

        # Bitta o'yinchining bosishlari navbat bilan bajariladi: tez-tez bosib pulni ikki marta sarflab bo'lmaydi
        uid = user.id
        watch.click(uid)
        watch.stop_live(uid)
        if _waiting.get(uid, 0) >= MAX_WAITING and uid not in ADMIN_IDS:
            if isinstance(event, CallbackQuery):
                await alert(event, "⏳ Sekinroq! Oldingi bosishlaringiz bajarilyapti.")
            return
        lock = _locks.setdefault(uid, asyncio.Lock())
        _waiting[uid] = _waiting.get(uid, 0) + 1
        try:
            async with lock:
                run = lambda: self.gate(handler, event, data, user)
                return await (flash.around(event, data["bot"], run) if isinstance(event, CallbackQuery) and _waiting[uid] == 1 else run())
        finally:
            _waiting[uid] -= 1
            if not _waiting[uid]:
                _waiting.pop(uid, None)
                _locks.pop(uid, None)

    async def gate(self, handler, event, data, user):
        # navbat kutilayotganda holat o'zgargan bo'lishi mumkin — filtrlar yangisini ko'rsin
        data["raw_state"] = await data["state"].get_state()
        part = watch.src_of(event.data or "") if isinstance(event, CallbackQuery) else watch.src_of(text=event.text, state=data["raw_state"])
        db.SRC.set(part)            # shu bosish davomidagi pul harakatlari shu bo'limga yoziladi
        db.WHO.set(user.id)
        player = await game.get_player(user.id)
        bot = data["bot"]
        msg = event if isinstance(event, Message) else event.message
        if msg is None:
            return

        if player and player["banned"] and not await bans.over(bot, player):
            text = "⛔ Siz o'yindan bloklangansiz." + bans.told(player)
            await (alert(event, text) if isinstance(event, CallbackQuery) else event.answer(game.esc(text)))
            return

        if user.id not in ADMIN_IDS and await db.get_setting("maintenance") == "1":
            text = "🔧 Botda texnik ishlar ketyapti. Birozdan keyin qayting — hech narsa yo'qolmaydi."
            if isinstance(event, CallbackQuery):
                await alert(event, text)
            else:
                await event.answer(text)
            return

        if isinstance(event, CallbackQuery) and user.id in ADMIN_IDS and \
                (event.data or "").startswith(("vok:", "vno:", "adm_ord")):
            # to'lovni tasdiqlash uchun admin o'yinchi bo'lishi shart emas
            return await self.act(handler, event, data, user.id)

        await remember_payload(event, user.id)
        if player is None:
            await remember_inviter(event, user.id)

        if isinstance(event, CallbackQuery) and event.data == "check_sub":
            return await self.act(handler, event, data, user.id)

        # admin kanalni sozlab turib o'zi qulflanib qolmasin
        if user.id not in ADMIN_IDS and not await is_subscribed(bot, user.id):
            if isinstance(event, CallbackQuery):
                await alert(event, "Avval kanal va guruhga obuna bo'ling!")
            await msg.answer(SUB_TEXT, reply_markup=sub_keyboard())
            return

        if player is None:
            state = data["state"]
            cur = await state.get_state()
            if isinstance(event, Message) and cur in (Reg.name.state, Reg.gang.state):
                return await self.act(handler, event, data, user.id)
            await state.set_state(Reg.name)
            if isinstance(event, CallbackQuery):
                await toast(event)
            await ask_name(msg)
            return

        if user.id not in ADMIN_IDS and watch.locked(user.id, part):
            text = "🔧 Bu bo'lim vaqtincha yopiq: admin tekshiryapti. Boshqa bo'limlar ishlayveradi."
            await (alert(event, text) if isinstance(event, CallbackQuery) else event.answer(text))
            return

        if user.id in bank.LATE:            # qarzi muddati o'tgan: topgani sarflanishidan oldin bankka o'tadi
            await bank.squeeze(bot, user.id)
            player = await game.get_player(user.id)

        ts = game.now()
        if player["username"] != user.username or ts - player["last_seen"] > 300:
            await db.run("UPDATE players SET username=?, last_seen=? WHERE user_id=?", user.username, ts, user.id)
        return await self.act(handler, event, data, user.id)

    async def act(self, handler, event, data, uid):
        """Bosish — yaxlit amal: pul yechilib, tovar berilmay qolmaydi, o'rtasiga boshqaning bosishi yoki fon vazifasi kirmaydi."""
        async with db.hold():
            data["player"] = await game.get_player(uid)
            if isinstance(event, CallbackQuery) and (event := await sure.gate(handler, event, data)) is None:       # muhim admin tugmasi: avval savol yoki ruxsat
                return None
            return await handler(event, data)
