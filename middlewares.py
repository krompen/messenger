"""Middlewares: block banned users and enforce channel subscription."""
from __future__ import annotations

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, Bot
from aiogram.types import CallbackQuery, Message, TelegramObject, Update

import config
import database as db
import keyboards as kb
import subscription
import texts


class BanMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: Update,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is not None and user.id != config.OWNER_ID:
            row = await db.get_user(user.id)
            if row is not None and row["banned"]:
                inner = event.message or event.callback_query
                if isinstance(inner, CallbackQuery):
                    await inner.answer("Вы заблокированы 🚫", show_alert=True)
                elif isinstance(inner, Message):
                    await inner.answer("Вы заблокированы 🚫")
                return None
        return await handler(event, data)


_GATE_TEXT = (
    f"{texts.BRAND}\n\n"
    "🔒 <b>Доступ закрыт</b>\n"
    f"{texts.LINE}\n"
    "Чтобы пользоваться ботом, подпишитесь на наш канал.\n"
    "После подписки нажмите «✅ Я подписался»."
)


class SubscriptionMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: Update,
        data: dict[str, Any],
    ) -> Any:
        channel = config.required_channel_username()
        user = data.get("event_from_user")
        bot: Bot = data.get("bot")
        if not channel or user is None or bot is None:
            return await handler(event, data)

        # Owner and staff bypass the gate.
        if user.id == config.OWNER_ID:
            return await handler(event, data)
        row = await db.get_user(user.id)
        if row is not None and row["status"] in ("owner", "support"):
            return await handler(event, data)

        # Always let the "I subscribed" check button reach its handler.
        cq = event.callback_query
        if cq is not None and cq.data == "subcheck":
            return await handler(event, data)

        if await subscription.is_subscribed(bot, user.id):
            return await handler(event, data)

        markup = kb.subscribe_kb(channel)
        if cq is not None:
            try:
                await cq.message.edit_text(
                    _GATE_TEXT, reply_markup=markup, disable_web_page_preview=True
                )
            except Exception:
                await cq.message.answer(
                    _GATE_TEXT, reply_markup=markup, disable_web_page_preview=True
                )
            await cq.answer()
        elif event.message is not None:
            await event.message.answer(
                _GATE_TEXT, reply_markup=markup, disable_web_page_preview=True
            )
        return None
