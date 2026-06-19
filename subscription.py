"""Mandatory-subscription gate helper.

The bot must be an administrator of the required channel for membership checks
to work. If the check cannot be performed (bot not admin / channel missing) we
fail open so the bot never locks everyone out because of misconfiguration.
"""
from __future__ import annotations

import logging
import time

from aiogram import Bot
from aiogram.enums import ChatMemberStatus

import config

logger = logging.getLogger("freetag.subscription")

_cache: dict[int, tuple[bool, float]] = {}
_TTL = 60.0
_SUBSCRIBED = {
    ChatMemberStatus.CREATOR,
    ChatMemberStatus.ADMINISTRATOR,
    ChatMemberStatus.MEMBER,
}


async def is_subscribed(bot: Bot, user_id: int) -> bool:
    channel = config.required_channel_username()
    if not channel:
        return True
    now = time.time()
    cached = _cache.get(user_id)
    if cached and cached[1] > now:
        return cached[0]
    try:
        member = await bot.get_chat_member(f"@{channel}", user_id)
        ok = member.status in _SUBSCRIBED
    except Exception as exc:  # bot not admin, channel missing, etc.
        logger.warning("subscription check failed for @%s: %s", channel, exc)
        ok = True
    _cache[user_id] = (ok, now + _TTL)
    return ok


def invalidate(user_id: int) -> None:
    _cache.pop(user_id, None)
