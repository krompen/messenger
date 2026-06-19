"""Inline keyboards. Everything in the bot is driven by buttons."""
from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def main_menu(is_staff: bool, premium: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🔍 Поиск", callback_data="search:menu")
    b.button(text="✅ Проверить", callback_data="check:start")
    b.button(text="🤖 Подбор", callback_data="search:nice")
    b.button(text="👤 Профиль", callback_data="profile")
    b.button(text="👑 Премиум", callback_data="premium")
    b.button(text="🎁 Бонус", callback_data="bonus")
    b.button(text="🤝 Пригласить", callback_data="referral")
    b.button(text="🏆 Топ", callback_data="top")
    b.button(text="🆘 Поддержка", callback_data="support:open")
    b.button(text="ℹ️ Помощь", callback_data="help")
    if is_staff:
        b.button(text="🛠 Админка", callback_data="admin:menu")
    b.adjust(2, 2, 2, 2, 2, 1)
    return b.as_markup()


def subscribe_kb(channel_username: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="📢 Подписаться", url=f"https://t.me/{channel_username}")
    b.button(text="✅ Я подписался", callback_data="subcheck")
    b.adjust(1)
    return b.as_markup()


def back_menu(target: str = "menu") -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="‹ Назад", callback_data=target)
    return b.as_markup()


def search_menu(premium: bool, allow_digits: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🔤 6 букв", callback_data="search:len:6")
    b.button(text="🔤 7 букв", callback_data="search:len:7")
    if premium:
        b.button(text="💎 5 букв", callback_data="search:len:5")
        b.button(text="🎭 Фильтр a?b?c", callback_data="search:pattern")
    b.button(text="🤖 Красивые теги", callback_data="search:nice")
    digits_label = "🔢 Цифры: ВКЛ" if allow_digits else "🔢 Цифры: ВЫКЛ"
    b.button(text=digits_label, callback_data="search:digits")
    b.button(text="‹ Назад", callback_data="menu")
    if premium:
        b.adjust(2, 2, 1, 1, 1)
    else:
        b.adjust(2, 1, 1, 1)
    return b.as_markup()


def after_search(length_cb: str, premium: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🔁 Ещё", callback_data=length_cb)
    b.button(text="🔍 Поиск", callback_data="search:menu")
    b.button(text="‹ В меню", callback_data="menu")
    b.adjust(2, 1)
    return b.as_markup()


def premium_kb(contact: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="💳 Купить премиум", url=f"https://t.me/{contact}")
    b.button(text="‹ Назад", callback_data="menu")
    b.adjust(1)
    return b.as_markup()


def support_kb(has_ticket: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="✍️ Написать в поддержку", callback_data="support:write")
    if has_ticket:
        b.button(text="📨 Мой тикет", callback_data="support:view")
    b.button(text="‹ Назад", callback_data="menu")
    b.adjust(1)
    return b.as_markup()


def cancel_kb(target: str = "menu") -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="✖️ Отмена", callback_data=target)
    return b.as_markup()


# ----------------------------------------------------------------- admin

def admin_menu() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="📢 Рассылка", callback_data="admin:broadcast")
    b.button(text="👑 Выдать премиум", callback_data="admin:giveprem")
    b.button(text="🎟 Выдать поиски", callback_data="admin:givesearch")
    b.button(text="🛟 Назначить роль", callback_data="admin:setrole")
    b.button(text="🚫 Бан / разбан", callback_data="admin:ban")
    b.button(text="📨 Тикеты", callback_data="admin:tickets")
    b.button(text="👤 Найти юзера", callback_data="admin:finduser")
    b.button(text="📊 Статистика", callback_data="admin:stats")
    b.button(text="‹ Назад", callback_data="menu")
    b.adjust(2, 2, 2, 2, 1)
    return b.as_markup()


def broadcast_confirm() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="✅ Отправить", callback_data="admin:broadcast:go")
    b.button(text="✖️ Отмена", callback_data="admin:menu")
    b.adjust(2)
    return b.as_markup()


def tickets_list(tickets) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for t in tickets:
        flag = "🟢" if t["status"] == "open" else "🟡"
        b.button(
            text=f"{flag} Тикет #{t['id']} (uid {t['user_id']})",
            callback_data=f"admin:ticket:{t['id']}",
        )
    b.button(text="‹ Назад", callback_data="admin:menu")
    b.adjust(1)
    return b.as_markup()


def ticket_actions(ticket_id: int, closed: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    if not closed:
        b.button(text="✍️ Ответить", callback_data=f"admin:reply:{ticket_id}")
        b.button(text="🔒 Закрыть", callback_data=f"admin:closeticket:{ticket_id}")
    b.button(text="‹ К тикетам", callback_data="admin:tickets")
    b.adjust(2, 1)
    return b.as_markup()


def role_kb(user_id: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="👤 Пользователь", callback_data=f"admin:role:{user_id}:user")
    b.button(text="🛟 Техподдержка", callback_data=f"admin:role:{user_id}:support")
    b.button(text="✖️ Отмена", callback_data="admin:menu")
    b.adjust(2, 1)
    return b.as_markup()


def user_ticket_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="✍️ Ответить", callback_data="support:write")
    b.button(text="‹ В меню", callback_data="menu")
    b.adjust(1)
    return b.as_markup()
