"""Botni ishga tushirish: python main.py"""
import asyncio
import html
import logging
import re
from contextlib import suppress

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramUnauthorizedError
from aiogram.types import BotCommand, BotCommandScopeAllGroupChats, BotCommandScopeAllPrivateChats, Message

from . import acts, ai, chats, clash, db, flash, game, keep, msg, premium, tune, world
from . import staff as helpers
from .config import ADMIN_IDS, BOT_TOKEN, DB_PATH, PAY_CARD
from .handlers import (admin, agenda, ai_chat, alliance, bank, bans, book, casino, city, devices, discount, events, face, girl, giveaway, hero, invade, kisaki, life, live, looks, mail, menu, nights, orders, people,
                       promos, qamal, rules, seasons, spy, staff, stats, street, subs, territory, unions, vip, war, warplan)
from .middleware import GateMiddleware

NET_RETRY_SEC = 5
fallback = Router()


@fallback.message(F.chat.type == "private")
async def any_message(msg: Message, player):
    if player:
        await menu.send_menu(msg, player)


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=keep.Storage())
    gate = GateMiddleware()
    dp.message.outer_middleware(gate)
    dp.callback_query.outer_middleware(gate)
    dp.include_routers(staff.router, subs.router, events.router, live.router, admin.router, people.router, bans.router, promos.router, agenda.router, orders.router, unions.router, qamal.router, rules.router, mail.router, devices.router, giveaway.router, casino.router, stats.router, book.router, invade.router, kisaki.router, warplan.router, seasons.router, nights.router, discount.router, ai_chat.router, vip.router, looks.router, menu.router, life.router, city.router, territory.router, war.router, hero.router, girl.router, spy.router, street.router, bank.router, alliance.router, face.router, fallback)
    return dp


async def ticker(bot: Bot):
    db.SRC.set("tick")
    while True:
        try:
            await game.tick(bot)
        except Exception:
            logging.exception("tick")
        await world.tick(bot)
        await asyncio.sleep(20)


async def self_check(bot: Bot):
    """Sozlamalarni tekshiradi va xatoni oddiy tilda aytadi (konsolda va adminga)."""
    bad = []
    if not ADMIN_IDS:
        bad.append("ADMIN_IDS bo'sh — admin panel hech kimga ochilmaydi.")
    if not PAY_CARD:
        bad.append("PAY_CARD bo'sh — VIP pack sotib bo'lmaydi.")
    bad += await chats.problems(bot)
    for b in bad:
        logging.warning("SOZLAMA: %s", b)
    if bad:
        for a in ADMIN_IDS:
            await msg.notify(bot, a, "⚙️ <b>Bot yondi, lekin sozlamada kamchilik bor:</b>\n\n• " + "\n• ".join(html.escape(b, quote=False) for b in bad))


async def finish(dp, tasks):
    """Panelda «Restart» yoki «Stop» bosildi. Bosilgan tugmalar ishi tugaydi, navbatdagi xabarlar ketadi. Ulgurmagani yo'qolmaydi:
    chala ish bazaga yozilmaydi, ketmagan xabar bazada turadi."""
    logging.info("Bot to'xtayapti...")
    busy = getattr(dp, "_handle_update_tasks", None)
    if busy:
        await asyncio.wait(busy, timeout=5)
    await msg.drain(10)
    for x in tasks:
        x.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await msg.settle()
    await msg.store()


async def main():
    logging.basicConfig(level=logging.INFO)
    ai.install()
    if not re.fullmatch(r"\d+:[\w-]{30,}", BOT_TOKEN):
        raise SystemExit("❌ BOT_TOKEN to'ldirilmagan: .env faylini oching va @BotFather bergan tokenni BOT_TOKEN= dan keyin yozing")
    await db.init(DB_PATH)
    await chats.load()
    await premium.load()
    await flash.load()
    await clash.load()
    await helpers.load()
    await acts.load()
    await tune.load()
    # guruhda buyruq yozgan odam xabarini o'chirib yuborsa ham javob oddiy xabar bo'lib chiqadi
    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML, allow_sending_without_reply=True))
    try:
        bot.session.middleware(msg.SaveMiddleware())        # birinchi turadi
        bot.session.middleware(premium.PremiumMiddleware())
        bot.session.middleware(flash.FlashMiddleware())
        bot.session.middleware(helpers.TrimMiddleware())
        msg.BOT = bot
        for i in range(1, 7):
            try:
                me = await bot.me()
                break
            except TelegramUnauthorizedError:
                raise SystemExit("❌ BOT_TOKEN noto'g'ri. @BotFather dagi tokenni .env fayliga to'g'ri ko'chiring.")
            except msg.SHAKY as e:
                logging.warning("Telegramga ulanib bo'lmadi (%s/6): %s", i, e)
                await asyncio.sleep(NET_RETRY_SEC)
        else:
            raise SystemExit("❌ Telegramga ulanib bo'lmadi. Serverda internet bormi? Hosting yordamiga yozing.")
        logging.info("Bot ulandi: @%s", me.username)
        tasks = msg.start_workers()
        await msg.resume(bot)
        await world.startup(bot)
        await chats.refresh(bot)
        await self_check(bot)
        with suppress(Exception):
            await bot.set_my_commands([BotCommand(command="menu", description="🏯 Bosh menyu"),
                                       BotCommand(command="promo", description="🎟 Promokod kiritish"),
                                       BotCommand(command="help", description="📖 Qo'llanma")],
                                      scope=BotCommandScopeAllPrivateChats())
            await bot.set_my_commands([BotCommand(command="status", description="👤 Profil (reply qilsangiz — o'sha odamniki)"),
                                       BotCommand(command="top", description="🏆 Reyting")],
                                      scope=BotCommandScopeAllGroupChats())
        dp = build_dispatcher()
        logging.info("✅ Bot tayyor. Telegramda @%s ga /start yozing.", me.username)
        tasks += [asyncio.create_task(x(bot)) for x in (ticker, ai.loop, clash.loop)]
        try:
            await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types(), close_bot_session=False)
        finally:
            await finish(dp, tasks)
    finally:
        await bot.session.close()
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
