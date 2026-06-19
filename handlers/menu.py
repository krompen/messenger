"""Start, main menu, profile, referral, top, help."""
from __future__ import annotations

import time

from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import config
import database as db
import keyboards as kb
import subscription
import texts
from handlers.common import show_main_menu

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject, state: FSMContext) -> None:
    await state.clear()
    user = message.from_user
    await db.get_or_create_user(user.id, user.username, user.first_name)
    # Referral payload: /start ref_<id> or just the numeric id.
    if command.args:
        payload = command.args.strip()
        if payload.startswith("ref_"):
            payload = payload[4:]
        if payload.isdigit():
            referrer = int(payload)
            if await db.set_referrer(user.id, referrer):
                try:
                    await message.bot.send_message(
                        referrer,
                        f"🎉 По вашей ссылке пришёл новый пользователь! "
                        f"+{config.REFERRAL_BONUS} поисков.",
                    )
                except Exception:
                    pass
    await show_main_menu(message)


@router.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await show_main_menu(message)


@router.callback_query(F.data == "menu")
async def cb_menu(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await show_main_menu(call)


@router.callback_query(F.data == "subcheck")
async def cb_subcheck(call: CallbackQuery, state: FSMContext) -> None:
    subscription.invalidate(call.from_user.id)
    if await subscription.is_subscribed(call.bot, call.from_user.id):
        await state.clear()
        await call.answer("Спасибо за подписку! 🎉")
        await show_main_menu(call)
    else:
        channel = config.required_channel_username()
        await call.answer("Вы ещё не подписались на канал 🔒", show_alert=True)
        try:
            await call.message.edit_reply_markup(reply_markup=kb.subscribe_kb(channel))
        except Exception:
            pass


@router.callback_query(F.data == "bonus")
async def cb_bonus(call: CallbackQuery) -> None:
    granted, wait = await db.claim_daily_bonus(call.from_user.id, config.DAILY_BONUS)
    if granted:
        text = (
            f"{texts.BRAND}\n\n"
            f"🎁 <b>Ежедневный бонус получен!</b>\n{texts.LINE}\n"
            f"Вам начислено <b>+{config.DAILY_BONUS}</b> поисков.\n"
            "Заходите завтра за новым бонусом."
        )
    else:
        text = (
            f"{texts.BRAND}\n\n"
            f"⏳ <b>Бонус уже получен</b>\n{texts.LINE}\n"
            f"Следующий бонус будет доступен через {texts.fmt_left(int(time.time()) + wait)}."
        )
    await call.message.edit_text(text, reply_markup=kb.back_menu("menu"))
    await call.answer()


@router.callback_query(F.data == "help")
async def cb_help(call: CallbackQuery) -> None:
    await call.message.edit_text(
        texts.HELP, reply_markup=kb.back_menu("menu"), disable_web_page_preview=True
    )
    await call.answer()


@router.callback_query(F.data == "profile")
async def cb_profile(call: CallbackQuery) -> None:
    user = call.from_user
    row = await db.get_or_create_user(user.id, user.username, user.first_name)
    daily_used, limit, left = await db.quota_status(user.id)
    premium = db.is_premium(row)
    prem_line = (
        f"👑 <b>Премиум активен</b> · осталось {texts.fmt_left(row['premium_until'])}"
        if premium
        else "🔒 Премиум не активен"
    )
    text = (
        f"{texts.BRAND}\n\n"
        f"👤 <b>Профиль</b>\n{texts.LINE}\n"
        f"ID: <code>{user.id}</code>\n"
        f"Статус: {texts.status_label(row['status'])}\n"
        f"{prem_line}\n\n"
        f"🔎 Поисков сегодня: <b>{daily_used}/{limit}</b>\n"
        f"🎟 Доп. поисков (пакет): <b>{left}</b>\n"
        f"✨ Найдено свободных тегов: <b>{row['total_found']}</b>\n"
        f"🎁 Приглашено друзей: <b>{row['referrals']}</b>"
    )
    await call.message.edit_text(text, reply_markup=kb.back_menu("menu"))
    await call.answer()


@router.callback_query(F.data == "referral")
async def cb_referral(call: CallbackQuery) -> None:
    user = call.from_user
    row = await db.get_or_create_user(user.id, user.username, user.first_name)
    me = await call.bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{user.id}"
    text = (
        f"{texts.BRAND}\n\n"
        f"🎁 <b>Пригласить друзей</b>\n{texts.LINE}\n"
        f"За каждого друга по вашей ссылке вы получаете "
        f"<b>+{config.REFERRAL_BONUS}</b> поисков.\n\n"
        f"Приглашено: <b>{row['referrals']}</b>\n\n"
        f"🔗 Ваша ссылка:\n<code>{link}</code>"
    )
    await call.message.edit_text(
        text, reply_markup=kb.back_menu("menu"), disable_web_page_preview=True
    )
    await call.answer()


@router.callback_query(F.data == "top")
async def cb_top(call: CallbackQuery) -> None:
    rows = await db.top_users(10)
    lines = [f"{texts.BRAND}\n", "🏆 <b>Топ охотников за тегами</b>", texts.LINE]
    medals = ["🥇", "🥈", "🥉"]
    for i, r in enumerate(rows):
        if r["total_found"] <= 0:
            continue
        name = r["username"] and f"@{r['username']}" or (r["first_name"] or "user")
        medal = medals[i] if i < 3 else f"{i + 1}."
        lines.append(f"{medal} {texts.esc(name)} — {r['total_found']} тегов")
    if len(lines) == 3:
        lines.append("Пока пусто — найдите первый свободный тег!")
    await call.message.edit_text("\n".join(lines), reply_markup=kb.back_menu("menu"))
    await call.answer()


@router.message(StateFilter(None))
async def fallback(message: Message, state: FSMContext) -> None:
    """Any stray message (not part of a flow) reopens the menu."""
    await show_main_menu(message)
