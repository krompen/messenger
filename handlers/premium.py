"""Premium info; purchase routes to the owner's DM."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery

import config
import database as db
import keyboards as kb
import texts

router = Router()


@router.callback_query(F.data == "premium")
async def cb_premium(call: CallbackQuery) -> None:
    row = await db.get_or_create_user(
        call.from_user.id, call.from_user.username, call.from_user.first_name
    )
    active = db.is_premium(row)
    status_line = (
        f"✅ У вас активен премиум · осталось {texts.fmt_left(row['premium_until'])}"
        if active
        else "🔒 У вас нет премиума"
    )
    text = (
        f"{texts.BRAND}\n\n"
        f"👑 <b>Премиум</b>\n{texts.LINE}\n"
        f"{status_line}\n\n"
        "Что даёт премиум:\n"
        "• 💎 Поиск тегов от <b>5</b> символов\n"
        "• 🎭 Фильтр по маске <code>a?b?c</code>\n"
        f"• 🚀 До <b>{config.PREMIUM_DAILY_SEARCHES}</b> поисков в день\n"
        "• ⚡️ Приоритетная поддержка\n\n"
        f"💳 Оформить можно у владельца: @{texts.esc(config.PREMIUM_CONTACT)}"
    )
    await call.message.edit_text(
        text,
        reply_markup=kb.premium_kb(config.PREMIUM_CONTACT),
        disable_web_page_preview=True,
    )
    await call.answer()
