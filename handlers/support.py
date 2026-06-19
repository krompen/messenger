"""User-facing support: open a ticket, write messages, view conversation."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import database as db
import keyboards as kb
import texts
from states import SupportStates

router = Router()


async def _active_ticket_id(user_id: int):
    for t in await db.open_tickets():
        if t["user_id"] == user_id:
            return t["id"]
    return None


@router.callback_query(F.data == "support:open")
async def cb_support_open(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    has = await _active_ticket_id(call.from_user.id) is not None
    text = (
        f"{texts.BRAND}\n\n"
        f"🆘 <b>Поддержка</b>\n{texts.LINE}\n"
        "Опишите проблему — команда поддержки ответит вам прямо здесь, в боте.\n"
    )
    if has:
        text += "\nУ вас есть активный тикет."
    await call.message.edit_text(text, reply_markup=kb.support_kb(has))
    await call.answer()


@router.callback_query(F.data == "support:write")
async def cb_support_write(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(SupportStates.waiting_message)
    await call.message.edit_text(
        f"{texts.BRAND}\n\n✍️ Напишите сообщение для поддержки одним сообщением:",
        reply_markup=kb.cancel_kb("support:open"),
    )
    await call.answer()


@router.callback_query(F.data == "support:view")
async def cb_support_view(call: CallbackQuery) -> None:
    ticket_id = await _active_ticket_id(call.from_user.id)
    if ticket_id is None:
        await call.answer("У вас нет активного тикета", show_alert=True)
        return
    msgs = await db.ticket_messages(ticket_id)
    lines = [f"{texts.BRAND}\n", f"📨 <b>Тикет #{ticket_id}</b>", texts.LINE]
    for m in msgs[-15:]:
        who = "🛟 Поддержка" if m["sender"] == "staff" else "👤 Вы"
        lines.append(f"{who}: {texts.esc(m['text'])}")
    await call.message.edit_text("\n".join(lines), reply_markup=kb.user_ticket_kb())
    await call.answer()


@router.message(SupportStates.waiting_message)
async def on_support_message(message: Message, state: FSMContext) -> None:
    await state.clear()
    text = (message.text or "").strip()
    if not text:
        await message.answer("Отправьте, пожалуйста, текстовое сообщение.", reply_markup=kb.cancel_kb("support:open"))
        return
    user = message.from_user
    await db.get_or_create_user(user.id, user.username, user.first_name)
    ticket_id = await db.open_or_get_ticket(user.id)
    await db.add_ticket_message(ticket_id, "user", user.id, text)

    await message.answer(
        f"✅ Сообщение отправлено в поддержку (тикет #{ticket_id}).\n"
        "Ответ придёт сюда же.",
        reply_markup=kb.back_menu("menu"),
    )

    uname = f"@{user.username}" if user.username else user.first_name
    notify = (
        f"🆘 <b>Новое сообщение в поддержку</b>\n"
        f"Тикет #{ticket_id} · {texts.esc(uname)} (<code>{user.id}</code>)\n"
        f"{texts.LINE}\n{texts.esc(text)}"
    )
    for staff_id in await db.staff_ids():
        if staff_id == user.id:
            continue
        try:
            await message.bot.send_message(staff_id, notify)
        except Exception:
            pass
