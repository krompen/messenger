"""Telegram username availability checking via t.me and fragment.com.

A username is considered FREE only when it is:
  * not occupied on Telegram (t.me profile page has no profile block), and
  * not taken / sold / on auction on Fragment.

Bot API cannot check username availability, so we rely on public HTTP pages.
Results are cached in-memory for a short while to avoid hammering the sources.
"""
from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass
from typing import Optional

import aiohttp

import config

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

# Telegram username syntax: 5-32 chars, [a-z0-9_], start with a letter,
# end with a letter/digit, no double underscores.
_USERNAME_RE = re.compile(r"^[a-z][a-z0-9_]{3,30}[a-z0-9]$")

# Cache: name -> (result, expires_at)
_cache: dict[str, tuple["CheckResult", float]] = {}
_CACHE_TTL = 600.0

_session: Optional[aiohttp.ClientSession] = None
_sem: Optional[asyncio.Semaphore] = None


@dataclass
class CheckResult:
    username: str
    free: bool
    telegram_taken: bool
    fragment_status: str  # 'free' | 'taken' | 'sold' | 'auction' | 'available' | 'unknown'
    reason: str


def normalize(username: str) -> str:
    return username.strip().lstrip("@").lower()


def valid_username(username: str) -> bool:
    username = normalize(username)
    if "__" in username:
        return False
    return bool(_USERNAME_RE.match(username))


async def startup() -> None:
    global _session, _sem
    timeout = aiohttp.ClientTimeout(total=15)
    _session = aiohttp.ClientSession(
        headers={"User-Agent": _UA}, timeout=timeout
    )
    _sem = asyncio.Semaphore(config.CHECK_CONCURRENCY)


async def shutdown() -> None:
    if _session is not None:
        await _session.close()


async def _telegram_taken(username: str) -> Optional[bool]:
    """True if occupied, False if free, None on network error."""
    assert _session is not None
    url = f"https://t.me/{username}"
    try:
        async with _session.get(url) as resp:
            text = await resp.text()
    except (aiohttp.ClientError, asyncio.TimeoutError):
        return None
    # The profile preview block only renders for existing entities.
    return 'tgme_page_title"' in text or 'class="tgme_page_title' in text


async def _fragment_status(username: str) -> str:
    """Return fragment status string, or 'free'/'unknown'."""
    assert _session is not None
    url = f"https://fragment.com/username/{username}"
    try:
        async with _session.get(url, allow_redirects=False) as resp:
            if resp.status in (301, 302, 303, 307, 308):
                # No record on Fragment -> not occupied there.
                return "free"
            text = await resp.text()
    except (aiohttp.ClientError, asyncio.TimeoutError):
        return "unknown"
    m = re.search(r'tm-section-header-status tm-status-(\w+)"', text)
    if not m:
        return "free"
    kind = m.group(1)
    if kind == "avail":
        return "available"
    if kind == "taken":
        return "taken"
    if kind == "unavail":
        # Could be "Sold" or "On auction"; both mean occupied/reserved.
        if "On auction" in text or "On sale" in text:
            return "auction"
        return "sold"
    return "unknown"


async def check(username: str) -> CheckResult:
    username = normalize(username)
    cached = _cache.get(username)
    now = time.time()
    if cached and cached[1] > now:
        return cached[0]

    assert _sem is not None
    async with _sem:
        tg_taken = await _telegram_taken(username)
        frag = "free"
        if tg_taken is False:
            frag = await _fragment_status(username)

    if tg_taken is None:
        result = CheckResult(username, False, False, "unknown", "Не удалось проверить Telegram")
    elif tg_taken:
        result = CheckResult(username, False, True, "—", "Занят в Telegram")
    elif frag in ("taken", "sold", "auction"):
        labels = {"taken": "занят", "sold": "продан", "auction": "на аукционе"}
        result = CheckResult(username, False, False, frag, f"На Fragment: {labels[frag]}")
    elif frag == "unknown":
        result = CheckResult(username, False, False, "unknown", "Не удалось проверить Fragment")
    else:
        result = CheckResult(username, True, False, frag, "Свободен")

    _cache[username] = (result, now + _CACHE_TTL)
    return result


async def find_free(candidates: list[str], need: int) -> list[str]:
    """Probe candidates concurrently, return up to `need` free usernames."""
    found: list[str] = []
    lock = asyncio.Lock()
    stop = asyncio.Event()

    async def worker(name: str) -> None:
        if stop.is_set():
            return
        res = await check(name)
        if res.free:
            async with lock:
                if len(found) < need:
                    found.append(res.username)
                if len(found) >= need:
                    stop.set()

    # Process in small waves so we can stop early once we have enough.
    batch = max(config.CHECK_CONCURRENCY, 4)
    for i in range(0, len(candidates), batch):
        if stop.is_set():
            break
        chunk = candidates[i : i + batch]
        await asyncio.gather(*(worker(c) for c in chunk))
    return found[:need]
