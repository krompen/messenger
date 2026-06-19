"""Username search, smart picks, pattern filter and single-username check."""
from __future__ import annotations

import random

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import checker
import config
import database as db
import generator
import keyboards as kb
import texts
from states import CheckStates, SearchStates

router = Router()


def _format_results(found: list[str], title: str) -> str:
    if not found:
        return (
            f"{texts.BRAND}\n\n"
            f"😕 <b>Ничего не нашлось</b>\n{texts.LINE}\n"
            "Свободные короткие теги — редкость. Попробуйте ещё раз "
            "или увеличьте длину / используйте фильтр."
        )
    lines = [f"{texts.BRAND}\n", f"✨ <b>{title}</b>", texts.LINE]
    for name in found:
        lines.append(f"🟢 <code>{name}</code> · <a href='https://t.me/{name}'>t.me/{name}</a>")
    lines.append("")
    lines.append("Свободны в Telegram и не заняты на Fragment.")
    return "\n".join(lines)


async def _run_search(call: CallbackQuery, candidates: list[str], title: str, repeat_cb: str) -> None:
    user = call.from_user
    await db.get_or_create_user(user.id, user.username, user.first_name)

    if not await db.can_search(user.id):
        await call.answer("Лимит поисков на сегодня исчерпан 😔", show_alert=True)
        daily_used, limit, left = await db.quota_status(user.id)
        await call.message.edit_text(
            f"{texts.BRAND}\n\n⛔️ <b>Лимит исчерпан</b>\n{texts.LINE}\n"
            f"Сегодня использовано {daily_used}/{limit} поисков.\n"
            "Купите премиум или пригласите друзей, чтобы получить больше.",
            reply_markup=kb.back_menu("menu"),
        )
        return

    candidates = [c for c in candidates if checker.valid_username(c)]
    if not candidates:
        await call.answer("Не удалось сгенерировать кандидатов, попробуйте ещё раз", show_alert=True)
        return

    await db.consume_search(user.id)
    await call.message.edit_text(
        f"{texts.BRAND}\n\n🔎 Ищу свободные теги среди {len(candidates)} кандидатов…\n"
        "Это занимает несколько секунд."
    )
    await call.answer()

    found = await checker.find_free(candidates, config.RESULTS_PER_SEARCH)
    if found:
        await db.add_found(user.id, len(found))
    premium = db.is_premium(await db.get_user(user.id))
    await call.message.edit_text(
        _format_results(found, title),
        reply_markup=kb.after_search(repeat_cb, premium),
        disable_web_page_preview=True,
    )


@router.callback_query(F.data == "search:menu")
async def cb_search_menu(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    row = await db.get_or_create_user(
        call.from_user.id, call.from_user.username, call.from_user.first_name
    )
    premium = db.is_premium(row)
    allow_digits = bool(row["allow_digits"])
    daily_used, limit, left = await db.quota_status(call.from_user.id)
    mode = "буквы + цифры" if allow_digits else "только буквы (читабельные)"
    text = (
        f"{texts.BRAND}\n\n"
        f"🔍 <b>Поиск свободных тегов</b>\n{texts.LINE}\n"
        f"Доступно сегодня: <b>{max(0, limit - daily_used)}</b> + пакет <b>{left}</b>\n"
        f"Режим: <b>{mode}</b>\n\n"
        "Выберите длину тега:"
    )
    if not premium:
        text += "\n\n💎 Длина <b>5</b> и фильтр <code>a?b?c</code> — в премиуме."
    await call.message.edit_text(text, reply_markup=kb.search_menu(premium, allow_digits))
    await call.answer()


@router.callback_query(F.data == "search:digits")
async def cb_search_digits(call: CallbackQuery, state: FSMContext) -> None:
    await db.toggle_digits(call.from_user.id)
    await cb_search_menu(call, state)


@router.callback_query(F.data.startswith("search:len:"))
async def cb_search_len(call: CallbackQuery) -> None:
    length = int(call.data.split(":")[2])
    row = await db.get_or_create_user(
        call.from_user.id, call.from_user.username, call.from_user.first_name
    )
    premium = db.is_premium(row)
    min_len = config.PREMIUM_MIN_LEN if premium else config.REGULAR_MIN_LEN
    if length < min_len:
        await call.answer(
            f"Длина {length} доступна только в премиуме 💎", show_alert=True
        )
        return
    if row["allow_digits"]:
        candidates = generator.random_candidates(length, config.MAX_CANDIDATES_PER_SEARCH)
    else:
        candidates = generator.pronounceable_candidates(length, config.MAX_CANDIDATES_PER_SEARCH)
    await _run_search(
        call, candidates, f"Свободные теги ({length} символов)", f"search:len:{length}"
    )


@router.callback_query(F.data == "search:nice")
async def cb_search_nice(call: CallbackQuery) -> None:
    row = await db.get_or_create_user(
        call.from_user.id, call.from_user.username, call.from_user.first_name
    )
    premium = db.is_premium(row)
    min_len = config.PREMIUM_MIN_LEN if premium else config.REGULAR_MIN_LEN
    length = random.randint(min_len, config.REGULAR_MAX_LEN)
    candidates = generator.pronounceable_candidates(length, config.MAX_CANDIDATES_PER_SEARCH)
    await _run_search(call, candidates, "Красивые читаемые теги", "search:nice")


@router.callback_query(F.data == "search:pattern")
async def cb_search_pattern(call: CallbackQuery, state: FSMContext) -> None:
    row = await db.get_or_create_user(
        call.from_user.id, call.from_user.username, call.from_user.first_name
    )
    if not db.is_premium(row):
        await call.answer("Фильтр-маска доступна только в премиуме 💎", show_alert=True)
        return
    await state.set_state(SearchStates.waiting_pattern)
    await call.message.edit_text(
        f"{texts.BRAND}\n\n"
        f"🎭 <b>Фильтр по маске</b>\n{texts.LINE}\n"
        "Отправьте маску, где <code>?</code> — любой символ.\n\n"
        "Примеры: <code>a?b?c</code>, <code>x??oz</code>, <code>cat??</code>\n"
        "Длина 5–32, начинается с буквы.",
        reply_markup=kb.cancel_kb("menu"),
    )
    await call.answer()


@router.message(SearchStates.waiting_pattern)
async def on_pattern(message: Message, state: FSMContext) -> None:
    pattern = checker.normalize(message.text or "")
    if not generator.valid_pattern(pattern):
        await message.answer(
            "❌ Некорректная маска. Используйте буквы/цифры и <code>?</code>, "
            "длина 5–32, начинается с буквы.",
            reply_markup=kb.cancel_kb("menu"),
        )
        return
    await state.clear()
    user = message.from_user
    if not await db.can_search(user.id):
        await message.answer("⛔️ Лимит поисков на сегодня исчерпан.", reply_markup=kb.back_menu("menu"))
        return
    candidates = generator.pattern_candidates(pattern, config.MAX_CANDIDATES_PER_SEARCH)
    candidates = [c for c in candidates if checker.valid_username(c)]
    if not candidates:
        await message.answer("По этой маске нет валидных тегов.", reply_markup=kb.back_menu("menu"))
        return
    await db.consume_search(user.id)
    status = await message.answer(
        f"{texts.BRAND}\n\n🔎 Ищу свободные теги по маске <code>{texts.esc(pattern)}</code>…"
    )
    found = await checker.find_free(candidates, config.RESULTS_PER_SEARCH)
    if found:
        await db.add_found(user.id, len(found))
    premium = db.is_premium(await db.get_user(user.id))
    await status.edit_text(
        _format_results(found, f"Свободные теги по маске {texts.esc(pattern)}"),
        reply_markup=kb.after_search("search:pattern", premium),
        disable_web_page_preview=True,
    )


# ---------------------------------------------------------------- check

@router.callback_query(F.data == "check:start")
async def cb_check_start(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(CheckStates.waiting_username)
    await call.message.edit_text(
        f"{texts.BRAND}\n\n"
        f"✅ <b>Проверка тега</b>\n{texts.LINE}\n"
        "Отправьте юзернейм (с @ или без), и я проверю его "
        "в Telegram и на Fragment.",
        reply_markup=kb.cancel_kb("menu"),
    )
    await call.answer()


@router.message(CheckStates.waiting_username)
async def on_check(message: Message, state: FSMContext) -> None:
    name = checker.normalize(message.text or "")
    if not checker.valid_username(name):
        await message.answer(
            "❌ Это не похоже на корректный юзернейм Telegram.\n"
            "Правила: 5–32 символа, буквы/цифры/_, начинается с буквы.",
            reply_markup=kb.cancel_kb("menu"),
        )
        return
    await state.clear()
    status = await message.answer(f"🔎 Проверяю <code>{texts.esc(name)}</code>…")
    res = await checker.check(name)
    if res.free:
        text = (
            f"{texts.BRAND}\n\n"
            f"🟢 <b>@{texts.esc(name)} свободен!</b>\n{texts.LINE}\n"
            "• Telegram: свободен\n"
            "• Fragment: не занят\n\n"
            f"<a href='https://t.me/{name}'>t.me/{name}</a>"
        )
    else:
        text = (
            f"{texts.BRAND}\n\n"
            f"🔴 <b>@{texts.esc(name)} занят</b>\n{texts.LINE}\n"
            f"Причина: {texts.esc(res.reason)}"
        )
    await status.edit_text(
        text, reply_markup=kb.back_menu("menu"), disable_web_page_preview=True
    )
