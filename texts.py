"""Text snippets and small formatting helpers (HTML parse mode)."""
from __future__ import annotations

import html
import time

BRAND = "✦ <b>FreeTag</b> ✦"
LINE = "━━━━━━━━━━━━━━━"


def esc(text: str) -> str:
    return html.escape(str(text), quote=False)


def status_label(status: str) -> str:
    return {
        "owner": "👑 Овнер",
        "support": "🛟 Техподдержка",
        "user": "👤 Пользователь",
    }.get(status, "👤 Пользователь")


def fmt_left(ts: int) -> str:
    """Human readable time left until unix ts."""
    now = int(time.time())
    if ts <= now:
        return "нет"
    delta = ts - now
    days, rem = divmod(delta, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    parts = []
    if days:
        parts.append(f"{days}д")
    if hours:
        parts.append(f"{hours}ч")
    if not days and minutes:
        parts.append(f"{minutes}м")
    return " ".join(parts) or "<1м"


WELCOME = (
    f"{BRAND}\n\n"
    "🔎 <b>Поиск свободных юзернеймов</b>\n"
    "Бот выдаёт только <b>незанятые</b> теги — проверка по Telegram и Fragment.\n\n"
    "• 🔍 <b>Поиск</b> — генерация свободных тегов\n"
    "• ✅ <b>Проверить</b> — проверка конкретного юза\n"
    "• 🤖 <b>Подбор</b> — красивые читаемые теги\n"
    "• 👑 <b>Премиум</b> — короткие теги (5 букв) и фильтр <code>a?b?c</code>\n\n"
    "▸ Выберите действие:"
)

HELP = (
    f"{BRAND}\n\n"
    "ℹ️ <b>Как это работает</b>\n"
    f"{LINE}\n"
    "Бот генерирует кандидатов и проверяет каждый по двум источникам:\n"
    "1) <b>Telegram</b> (t.me) — занят ли тег\n"
    "2) <b>Fragment</b> — не продан / не на аукционе\n\n"
    "В выдачу попадают только полностью свободные теги.\n\n"
    "🔹 Обычные пользователи: длина <b>6–7</b> символов\n"
    "🔹 Премиум: длина <b>от 5</b> символов + фильтр-маска <code>a?b?c</code>\n\n"
    "Лимиты по поискам обновляются каждый день."
)
