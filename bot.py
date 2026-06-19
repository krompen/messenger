"""FreeTag — Telegram bot that finds free usernames (Telegram + Fragment)."""
from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

import checker
import config
import database as db
from handlers import setup_routers
from middlewares import BanMiddleware, SubscriptionMiddleware

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("freetag")


async def _set_commands(bot: Bot) -> None:
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Меню / перезапуск"),
            BotCommand(command="menu", description="Главное меню"),
        ]
    )


async def main() -> None:
    config.validate()
    await db.init()
    await checker.startup()

    bot = Bot(
        token=config.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.update.middleware(BanMiddleware())
    dp.update.middleware(SubscriptionMiddleware())
    setup_routers(dp)

    await _set_commands(bot)
    me = await bot.get_me()
    logger.info("Starting @%s (owner=%s)", me.username, config.OWNER_ID)
    try:
        await dp.start_polling(bot)
    finally:
        await checker.shutdown()
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
