"""Shared helpers for rendering the main menu and user context."""
from __future__ import annotations

from aiogram.types import CallbackQuery, Message

import database as db
import keyboards as kb
import texts


async def is_staff(user_id: int) -> bool:
    row = await db.get_user(user_id)
    return bool(row) and row["status"] in ("owner", "support")


async def show_main_menu(event: Message | CallbackQuery) -> None:
    user = event.from_user
    row = await db.get_or_create_user(user.id, user.username, user.first_name)
    staff = row["status"] in ("owner", "support")
    premium = db.is_premium(row)
    markup = kb.main_menu(staff, premium)
    if isinstance(event, CallbackQuery):
        try:
            await event.message.edit_text(
                texts.WELCOME, reply_markup=markup, disable_web_page_preview=True
            )
        except Exception:
            await event.message.answer(
                texts.WELCOME, reply_markup=markup, disable_web_page_preview=True
            )
        await event.answer()
    else:
        await event.answer(
            texts.WELCOME, reply_markup=markup, disable_web_page_preview=True
        )
