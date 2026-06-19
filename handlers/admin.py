"""Admin panel: broadcast, grants, roles, bans, ticket handling.

Owner-only: broadcast, give premium / searches, set role, ban, stats.
Staff (owner + support): view & answer tickets, find user.
"""
from __future__ import annotations

import asyncio

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import config
import database as db
import keyboards as kb
import texts
from states import AdminStates

router = Router()


async def _role(user_id: int) -> str:
    row = await db.get_user(user_id)
    return row["status"] if row else "user"


async def _is_owner(user_id: int) -> bool:
    return user_id == config.OWNER_ID or await _role(user_id) == "owner"


async def _is_staff(user_id: int) -> bool:
    return await _role(user_id) in ("owner", "support")


def _user_card(row) -> str:
    uname = f"@{row['username']}" if row["username"] else (row["first_name"] or "—")
    premium = "да · " + texts.fmt_left(row["premium_until"]) if db.is_premium(row) else "нет"
    return (
        f"👤 <b>{texts.esc(uname)}</b>\n{texts.LINE}\n"
        f"ID: <code>{row['user_id']}</code>\n"
        f"Статус: {texts.status_label(row['status'])}\n"
        f"Премиум: {premium}\n"
        f"Доп. поисков: {row['searches_left']}\n"
        f"Найдено тегов: {row['total_found']}\n"
        f"Рефералов: {row['referrals']}\n"
        f"Бан: {'да' if row['banned'] else 'нет'}"
    )


@router.callback_query(F.data == "admin:menu")
async def cb_admin_menu(call: CallbackQuery, state: FSMContext) -> None:
    if not await _is_staff(call.from_user.id):
        await call.answer("Недостаточно прав", show_alert=True)
        return
    await state.clear()
    owner = await _is_owner(call.from_user.id)
    head = "🛠 <b>Админ-панель</b>" if owner else "🛟 <b>Панель поддержки</b>"
    await call.message.edit_text(
        f"{texts.BRAND}\n\n{head}\n{texts.LINE}\nВыберите действие:",
        reply_markup=kb.admin_menu(),
    )
    await call.answer()


# ------------------------------------------------------------- broadcast

@router.callback_query(F.data == "admin:broadcast")
async def cb_broadcast(call: CallbackQuery, state: FSMContext) -> None:
    if not await _is_owner(call.from_user.id):
        await call.answer("Только для владельца", show_alert=True)
        return
    await state.set_state(AdminStates.broadcast)
    await call.message.edit_text(
        f"{texts.BRAND}\n\n📢 Отправьте сообщение (текст/фото/любой контент) "
        "для рассылки всем пользователям:",
        reply_markup=kb.cancel_kb("admin:menu"),
    )
    await call.answer()


@router.message(AdminStates.broadcast)
async def on_broadcast_content(message: Message, state: FSMContext) -> None:
    await state.update_data(chat_id=message.chat.id, message_id=message.message_id)
    count = await db.count_users()
    await message.answer(
        f"Сообщение получено. Отправить рассылку <b>{count}</b> пользователям?",
        reply_markup=kb.broadcast_confirm(),
    )


@router.callback_query(F.data == "admin:broadcast:go")
async def cb_broadcast_go(call: CallbackQuery, state: FSMContext) -> None:
    if not await _is_owner(call.from_user.id):
        await call.answer("Только для владельца", show_alert=True)
        return
    data = await state.get_data()
    await state.clear()
    chat_id = data.get("chat_id")
    message_id = data.get("message_id")
    if not chat_id:
        await call.answer("Нет сообщения для рассылки", show_alert=True)
        return
    await call.message.edit_text("📤 Рассылка запущена…")
    await call.answer()
    sent = failed = 0
    for uid in await db.all_user_ids():
        try:
            await call.bot.copy_message(uid, chat_id, message_id)
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)
    await call.message.answer(
        f"✅ Рассылка завершена.\nДоставлено: {sent}\nНе доставлено: {failed}",
        reply_markup=kb.back_menu("admin:menu"),
    )


# ---------------------------------------------------------- grants/roles

@router.callback_query(F.data == "admin:giveprem")
async def cb_giveprem(call: CallbackQuery, state: FSMContext) -> None:
    if not await _is_owner(call.from_user.id):
        await call.answer("Только для владельца", show_alert=True)
        return
    await state.set_state(AdminStates.give_premium)
    await call.message.edit_text(
        f"{texts.BRAND}\n\n👑 Выдать премиум.\nФормат: <code>&lt;id или @username&gt; &lt;дней&gt;</code>\n"
        "Пример: <code>123456789 30</code>",
        reply_markup=kb.cancel_kb("admin:menu"),
    )
    await call.answer()


@router.message(AdminStates.give_premium)
async def on_giveprem(message: Message, state: FSMContext) -> None:
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].lstrip("-").isdigit():
        await message.answer("Формат: <code>&lt;id/@username&gt; &lt;дней&gt;</code>", reply_markup=kb.cancel_kb("admin:menu"))
        return
    target = await db.find_user(parts[0])
    if target is None:
        await message.answer("Пользователь не найден (он должен был писать боту).", reply_markup=kb.cancel_kb("admin:menu"))
        return
    days = int(parts[1])
    until = await db.add_premium_days(target["user_id"], days)
    await state.clear()
    await message.answer(
        f"✅ Премиум для <code>{target['user_id']}</code> выдан на {days} дн. "
        f"(до {texts.fmt_left(until)} осталось).",
        reply_markup=kb.back_menu("admin:menu"),
    )
    try:
        await message.bot.send_message(
            target["user_id"], f"👑 Вам выдан премиум на {days} дн.!"
        )
    except Exception:
        pass


@router.callback_query(F.data == "admin:givesearch")
async def cb_givesearch(call: CallbackQuery, state: FSMContext) -> None:
    if not await _is_owner(call.from_user.id):
        await call.answer("Только для владельца", show_alert=True)
        return
    await state.set_state(AdminStates.give_searches)
    await call.message.edit_text(
        f"{texts.BRAND}\n\n🎟 Выдать пакет поисков.\nФормат: <code>&lt;id/@username&gt; &lt;кол-во&gt;</code>\n"
        "Пример: <code>@user 50</code>",
        reply_markup=kb.cancel_kb("admin:menu"),
    )
    await call.answer()


@router.message(AdminStates.give_searches)
async def on_givesearch(message: Message, state: FSMContext) -> None:
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].lstrip("-").isdigit():
        await message.answer("Формат: <code>&lt;id/@username&gt; &lt;кол-во&gt;</code>", reply_markup=kb.cancel_kb("admin:menu"))
        return
    target = await db.find_user(parts[0])
    if target is None:
        await message.answer("Пользователь не найден.", reply_markup=kb.cancel_kb("admin:menu"))
        return
    amount = int(parts[1])
    await db.add_searches(target["user_id"], amount)
    await state.clear()
    await message.answer(
        f"✅ Пользователю <code>{target['user_id']}</code> добавлено {amount} поисков.",
        reply_markup=kb.back_menu("admin:menu"),
    )
    try:
        await message.bot.send_message(target["user_id"], f"🎟 Вам начислено {amount} поисков!")
    except Exception:
        pass


@router.callback_query(F.data == "admin:setrole")
async def cb_setrole(call: CallbackQuery, state: FSMContext) -> None:
    if not await _is_owner(call.from_user.id):
        await call.answer("Только для владельца", show_alert=True)
        return
    await state.set_state(AdminStates.set_role)
    await call.message.edit_text(
        f"{texts.BRAND}\n\n🛟 Назначить роль. Отправьте id или @username пользователя:",
        reply_markup=kb.cancel_kb("admin:menu"),
    )
    await call.answer()


@router.message(AdminStates.set_role)
async def on_setrole(message: Message, state: FSMContext) -> None:
    target = await db.find_user((message.text or "").strip())
    if target is None:
        await message.answer("Пользователь не найден.", reply_markup=kb.cancel_kb("admin:menu"))
        return
    await state.clear()
    await message.answer(
        f"Выберите роль для <code>{target['user_id']}</code>:",
        reply_markup=kb.role_kb(target["user_id"]),
    )


@router.callback_query(F.data.startswith("admin:role:"))
async def cb_role_set(call: CallbackQuery) -> None:
    if not await _is_owner(call.from_user.id):
        await call.answer("Только для владельца", show_alert=True)
        return
    _, _, uid, role = call.data.split(":")
    uid = int(uid)
    if uid == config.OWNER_ID:
        await call.answer("Нельзя менять роль владельца", show_alert=True)
        return
    await db.set_status(uid, role)
    await call.message.edit_text(
        f"✅ Роль пользователя <code>{uid}</code> изменена на {texts.status_label(role)}.",
        reply_markup=kb.back_menu("admin:menu"),
    )
    await call.answer()
    try:
        await call.bot.send_message(uid, f"ℹ️ Ваша роль обновлена: {texts.status_label(role)}")
    except Exception:
        pass


@router.callback_query(F.data == "admin:ban")
async def cb_ban(call: CallbackQuery, state: FSMContext) -> None:
    if not await _is_owner(call.from_user.id):
        await call.answer("Только для владельца", show_alert=True)
        return
    await state.set_state(AdminStates.ban)
    await call.message.edit_text(
        f"{texts.BRAND}\n\n🚫 Бан/разбан. Отправьте id или @username — статус переключится:",
        reply_markup=kb.cancel_kb("admin:menu"),
    )
    await call.answer()


@router.message(AdminStates.ban)
async def on_ban(message: Message, state: FSMContext) -> None:
    target = await db.find_user((message.text or "").strip())
    if target is None:
        await message.answer("Пользователь не найден.", reply_markup=kb.cancel_kb("admin:menu"))
        return
    await state.clear()
    if target["user_id"] == config.OWNER_ID:
        await message.answer("Нельзя забанить владельца.", reply_markup=kb.back_menu("admin:menu"))
        return
    new_state = not bool(target["banned"])
    await db.set_banned(target["user_id"], new_state)
    await message.answer(
        f"✅ Пользователь <code>{target['user_id']}</code> "
        f"{'забанен 🚫' if new_state else 'разбанен ✅'}.",
        reply_markup=kb.back_menu("admin:menu"),
    )


# -------------------------------------------------------------- find user

@router.callback_query(F.data == "admin:finduser")
async def cb_finduser(call: CallbackQuery, state: FSMContext) -> None:
    if not await _is_staff(call.from_user.id):
        await call.answer("Недостаточно прав", show_alert=True)
        return
    await state.set_state(AdminStates.find_user)
    await call.message.edit_text(
        f"{texts.BRAND}\n\n👤 Отправьте id или @username для поиска пользователя:",
        reply_markup=kb.cancel_kb("admin:menu"),
    )
    await call.answer()


@router.message(AdminStates.find_user)
async def on_finduser(message: Message, state: FSMContext) -> None:
    target = await db.find_user((message.text or "").strip())
    await state.clear()
    if target is None:
        await message.answer("Пользователь не найден.", reply_markup=kb.back_menu("admin:menu"))
        return
    await message.answer(
        f"{texts.BRAND}\n\n{_user_card(target)}", reply_markup=kb.back_menu("admin:menu")
    )


# ----------------------------------------------------------------- stats

@router.callback_query(F.data == "admin:stats")
async def cb_stats(call: CallbackQuery) -> None:
    if not await _is_staff(call.from_user.id):
        await call.answer("Недостаточно прав", show_alert=True)
        return
    total = await db.count_users()
    open_t = len(await db.open_tickets())
    await call.message.edit_text(
        f"{texts.BRAND}\n\n📊 <b>Статистика</b>\n{texts.LINE}\n"
        f"Пользователей: <b>{total}</b>\n"
        f"Открытых тикетов: <b>{open_t}</b>",
        reply_markup=kb.back_menu("admin:menu"),
    )
    await call.answer()


# --------------------------------------------------------------- tickets

@router.callback_query(F.data == "admin:tickets")
async def cb_tickets(call: CallbackQuery, state: FSMContext) -> None:
    if not await _is_staff(call.from_user.id):
        await call.answer("Недостаточно прав", show_alert=True)
        return
    await state.clear()
    tickets = await db.open_tickets()
    if not tickets:
        await call.message.edit_text(
            f"{texts.BRAND}\n\n📨 Открытых тикетов нет.",
            reply_markup=kb.back_menu("admin:menu"),
        )
        await call.answer()
        return
    await call.message.edit_text(
        f"{texts.BRAND}\n\n📨 <b>Открытые тикеты</b>\n{texts.LINE}\nВыберите тикет:",
        reply_markup=kb.tickets_list(tickets),
    )
    await call.answer()


@router.callback_query(F.data.startswith("admin:ticket:"))
async def cb_ticket_view(call: CallbackQuery) -> None:
    if not await _is_staff(call.from_user.id):
        await call.answer("Недостаточно прав", show_alert=True)
        return
    ticket_id = int(call.data.split(":")[2])
    ticket = await db.get_ticket(ticket_id)
    if ticket is None:
        await call.answer("Тикет не найден", show_alert=True)
        return
    target = await db.get_user(ticket["user_id"])
    uname = (target and target["username"] and f"@{target['username']}") or str(ticket["user_id"])
    msgs = await db.ticket_messages(ticket_id)
    lines = [
        f"{texts.BRAND}\n",
        f"📨 <b>Тикет #{ticket_id}</b> · {texts.esc(uname)} (<code>{ticket['user_id']}</code>)",
        f"Статус: {ticket['status']}",
        texts.LINE,
    ]
    for m in msgs[-20:]:
        who = "🛟 Поддержка" if m["sender"] == "staff" else "👤 Юзер"
        lines.append(f"{who}: {texts.esc(m['text'])}")
    await call.message.edit_text(
        "\n".join(lines),
        reply_markup=kb.ticket_actions(ticket_id, ticket["status"] == "closed"),
    )
    await call.answer()


@router.callback_query(F.data.startswith("admin:reply:"))
async def cb_ticket_reply(call: CallbackQuery, state: FSMContext) -> None:
    if not await _is_staff(call.from_user.id):
        await call.answer("Недостаточно прав", show_alert=True)
        return
    ticket_id = int(call.data.split(":")[2])
    await state.set_state(AdminStates.reply_ticket)
    await state.update_data(ticket_id=ticket_id)
    await call.message.edit_text(
        f"{texts.BRAND}\n\n✍️ Ответ по тикету #{ticket_id}. Отправьте текст:",
        reply_markup=kb.cancel_kb(f"admin:ticket:{ticket_id}"),
    )
    await call.answer()


@router.message(AdminStates.reply_ticket)
async def on_ticket_reply(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    ticket_id = data.get("ticket_id")
    await state.clear()
    text = (message.text or "").strip()
    ticket = await db.get_ticket(ticket_id) if ticket_id else None
    if ticket is None or not text:
        await message.answer("Не удалось отправить ответ.", reply_markup=kb.back_menu("admin:menu"))
        return
    await db.add_ticket_message(ticket_id, "staff", message.from_user.id, text)
    try:
        await message.bot.send_message(
            ticket["user_id"],
            f"🛟 <b>Ответ поддержки</b> (тикет #{ticket_id}):\n{texts.LINE}\n{texts.esc(text)}",
            reply_markup=kb.user_ticket_kb(),
        )
        delivered = True
    except Exception:
        delivered = False
    await message.answer(
        "✅ Ответ отправлен." if delivered else "⚠️ Ответ сохранён, но пользователь недоступен.",
        reply_markup=kb.ticket_actions(ticket_id, False),
    )
