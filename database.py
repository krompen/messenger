"""Async SQLite data layer."""
from __future__ import annotations

import time
from datetime import date
from typing import Optional

import aiosqlite

import config

_db: Optional[aiosqlite.Connection] = None


async def init() -> None:
    global _db
    _db = await aiosqlite.connect(config.DB_PATH)
    _db.row_factory = aiosqlite.Row
    await _db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id       INTEGER PRIMARY KEY,
            username      TEXT,
            first_name    TEXT,
            status        TEXT    NOT NULL DEFAULT 'user',
            premium_until INTEGER NOT NULL DEFAULT 0,
            searches_left INTEGER NOT NULL DEFAULT 0,
            daily_used    INTEGER NOT NULL DEFAULT 0,
            daily_date    TEXT    NOT NULL DEFAULT '',
            referred_by   INTEGER,
            referrals     INTEGER NOT NULL DEFAULT 0,
            total_found   INTEGER NOT NULL DEFAULT 0,
            banned        INTEGER NOT NULL DEFAULT 0,
            last_bonus    INTEGER NOT NULL DEFAULT 0,
            allow_digits  INTEGER NOT NULL DEFAULT 0,
            created_at    INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS tickets (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER NOT NULL,
            status     TEXT    NOT NULL DEFAULT 'open',
            created_at INTEGER NOT NULL,
            updated_at INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS ticket_messages (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id  INTEGER NOT NULL,
            sender     TEXT    NOT NULL,
            sender_id  INTEGER NOT NULL,
            text       TEXT    NOT NULL,
            created_at INTEGER NOT NULL
        );
        """
    )
    await _db.commit()

    # Lightweight migration for databases created before new columns existed.
    cur = await _db.execute("PRAGMA table_info(users)")
    cols = {r["name"] for r in await cur.fetchall()}
    if "last_bonus" not in cols:
        await _db.execute(
            "ALTER TABLE users ADD COLUMN last_bonus INTEGER NOT NULL DEFAULT 0"
        )
        await _db.commit()
    if "allow_digits" not in cols:
        await _db.execute(
            "ALTER TABLE users ADD COLUMN allow_digits INTEGER NOT NULL DEFAULT 0"
        )
        await _db.commit()

    # Ensure the configured owner always has owner status.
    if config.OWNER_ID:
        await get_or_create_user(config.OWNER_ID, None, "Owner")
        await _db.execute(
            "UPDATE users SET status='owner' WHERE user_id=?", (config.OWNER_ID,)
        )
        await _db.commit()


async def close() -> None:
    if _db is not None:
        await _db.close()


def _conn() -> aiosqlite.Connection:
    assert _db is not None, "database.init() must be called first"
    return _db


# ---------------------------------------------------------------- users

async def get_or_create_user(
    user_id: int, username: Optional[str], first_name: Optional[str]
) -> aiosqlite.Row:
    db = _conn()
    cur = await db.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    row = await cur.fetchone()
    if row is None:
        now = int(time.time())
        status = "owner" if user_id == config.OWNER_ID else "user"
        await db.execute(
            "INSERT INTO users (user_id, username, first_name, status, created_at) "
            "VALUES (?,?,?,?,?)",
            (user_id, username, first_name, status, now),
        )
        await db.commit()
        cur = await db.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
    else:
        # Keep username / first_name fresh.
        if row["username"] != username or row["first_name"] != first_name:
            await db.execute(
                "UPDATE users SET username=?, first_name=? WHERE user_id=?",
                (username, first_name, user_id),
            )
            await db.commit()
    return row


async def get_user(user_id: int) -> Optional[aiosqlite.Row]:
    cur = await _conn().execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    return await cur.fetchone()


async def find_user(identifier: str) -> Optional[aiosqlite.Row]:
    """Find a user by numeric id or @username."""
    identifier = identifier.strip()
    db = _conn()
    if identifier.lstrip("-").isdigit():
        cur = await db.execute("SELECT * FROM users WHERE user_id=?", (int(identifier),))
        return await cur.fetchone()
    uname = identifier.lstrip("@").lower()
    cur = await db.execute(
        "SELECT * FROM users WHERE LOWER(username)=?", (uname,)
    )
    return await cur.fetchone()


def is_premium(row: aiosqlite.Row) -> bool:
    return int(row["premium_until"]) > int(time.time())


async def set_status(user_id: int, status: str) -> None:
    db = _conn()
    await db.execute("UPDATE users SET status=? WHERE user_id=?", (status, user_id))
    await db.commit()


async def add_premium_days(user_id: int, days: int) -> int:
    db = _conn()
    row = await get_user(user_id)
    now = int(time.time())
    base = max(int(row["premium_until"]) if row else 0, now)
    new_until = base + days * 86400
    await db.execute(
        "UPDATE users SET premium_until=? WHERE user_id=?", (new_until, user_id)
    )
    await db.commit()
    return new_until


async def add_searches(user_id: int, amount: int) -> None:
    db = _conn()
    await db.execute(
        "UPDATE users SET searches_left = MAX(0, searches_left + ?) WHERE user_id=?",
        (amount, user_id),
    )
    await db.commit()


async def claim_daily_bonus(user_id: int, amount: int) -> tuple[bool, int]:
    """Grant a daily bonus if 24h passed. Returns (granted, seconds_until_next)."""
    db = _conn()
    row = await get_user(user_id)
    assert row is not None
    now = int(time.time())
    last = int(row["last_bonus"])
    if now - last < 86400:
        return False, 86400 - (now - last)
    await db.execute(
        "UPDATE users SET searches_left = searches_left + ?, last_bonus = ? "
        "WHERE user_id=?",
        (amount, now, user_id),
    )
    await db.commit()
    return True, 86400


async def toggle_digits(user_id: int) -> bool:
    """Flip the 'include digits' preference. Returns the new value."""
    db = _conn()
    row = await get_user(user_id)
    new_val = 0 if (row and row["allow_digits"]) else 1
    await db.execute(
        "UPDATE users SET allow_digits=? WHERE user_id=?", (new_val, user_id)
    )
    await db.commit()
    return bool(new_val)


async def set_banned(user_id: int, banned: bool) -> None:
    db = _conn()
    await db.execute(
        "UPDATE users SET banned=? WHERE user_id=?", (1 if banned else 0, user_id)
    )
    await db.commit()


async def quota_status(user_id: int) -> tuple[int, int, int]:
    """Return (daily_used, daily_limit, searches_left) refreshing the daily counter."""
    db = _conn()
    row = await get_user(user_id)
    assert row is not None
    today = date.today().isoformat()
    daily_used = int(row["daily_used"])
    if row["daily_date"] != today:
        daily_used = 0
        await db.execute(
            "UPDATE users SET daily_used=0, daily_date=? WHERE user_id=?",
            (today, user_id),
        )
        await db.commit()
    limit = config.PREMIUM_DAILY_SEARCHES if is_premium(row) else config.FREE_DAILY_SEARCHES
    return daily_used, limit, int(row["searches_left"])


async def can_search(user_id: int) -> bool:
    daily_used, limit, left = await quota_status(user_id)
    return daily_used < limit or left > 0


async def consume_search(user_id: int) -> None:
    """Spend one search: prefer daily allowance, fall back to package balance."""
    db = _conn()
    daily_used, limit, left = await quota_status(user_id)
    if daily_used < limit:
        await db.execute(
            "UPDATE users SET daily_used = daily_used + 1 WHERE user_id=?", (user_id,)
        )
    elif left > 0:
        await db.execute(
            "UPDATE users SET searches_left = searches_left - 1 WHERE user_id=?",
            (user_id,),
        )
    await db.commit()


async def add_found(user_id: int, count: int) -> None:
    db = _conn()
    await db.execute(
        "UPDATE users SET total_found = total_found + ? WHERE user_id=?",
        (count, user_id),
    )
    await db.commit()


async def all_user_ids() -> list[int]:
    cur = await _conn().execute("SELECT user_id FROM users WHERE banned=0")
    return [r["user_id"] for r in await cur.fetchall()]


async def count_users() -> int:
    cur = await _conn().execute("SELECT COUNT(*) AS c FROM users")
    row = await cur.fetchone()
    return int(row["c"])


async def staff_ids() -> list[int]:
    cur = await _conn().execute(
        "SELECT user_id FROM users WHERE status IN ('owner','support')"
    )
    return [r["user_id"] for r in await cur.fetchall()]


async def top_users(limit: int = 10) -> list[aiosqlite.Row]:
    cur = await _conn().execute(
        "SELECT * FROM users ORDER BY total_found DESC, referrals DESC LIMIT ?",
        (limit,),
    )
    return await cur.fetchall()


# ------------------------------------------------------------- referrals

async def set_referrer(user_id: int, referrer_id: int) -> bool:
    """Attach a referrer once. Returns True if newly applied."""
    db = _conn()
    row = await get_user(user_id)
    if row is None or row["referred_by"] is not None or referrer_id == user_id:
        return False
    if await get_user(referrer_id) is None:
        return False
    await db.execute(
        "UPDATE users SET referred_by=? WHERE user_id=?", (referrer_id, user_id)
    )
    await db.execute(
        "UPDATE users SET referrals = referrals + 1, searches_left = searches_left + ? "
        "WHERE user_id=?",
        (config.REFERRAL_BONUS, referrer_id),
    )
    await db.commit()
    return True


# --------------------------------------------------------------- tickets

async def open_or_get_ticket(user_id: int) -> int:
    """Return id of the user's active (non-closed) ticket, creating one if needed."""
    db = _conn()
    cur = await db.execute(
        "SELECT id FROM tickets WHERE user_id=? AND status!='closed' "
        "ORDER BY id DESC LIMIT 1",
        (user_id,),
    )
    row = await cur.fetchone()
    if row:
        return int(row["id"])
    now = int(time.time())
    cur = await db.execute(
        "INSERT INTO tickets (user_id, status, created_at, updated_at) "
        "VALUES (?, 'open', ?, ?)",
        (user_id, now, now),
    )
    await db.commit()
    return int(cur.lastrowid)


async def add_ticket_message(
    ticket_id: int, sender: str, sender_id: int, text: str
) -> None:
    db = _conn()
    now = int(time.time())
    await db.execute(
        "INSERT INTO ticket_messages (ticket_id, sender, sender_id, text, created_at) "
        "VALUES (?,?,?,?,?)",
        (ticket_id, sender, sender_id, text, now),
    )
    new_status = "open" if sender == "user" else "answered"
    await db.execute(
        "UPDATE tickets SET updated_at=?, status=? WHERE id=?",
        (now, new_status, ticket_id),
    )
    await db.commit()


async def get_ticket(ticket_id: int) -> Optional[aiosqlite.Row]:
    cur = await _conn().execute("SELECT * FROM tickets WHERE id=?", (ticket_id,))
    return await cur.fetchone()


async def set_ticket_status(ticket_id: int, status: str) -> None:
    db = _conn()
    await db.execute(
        "UPDATE tickets SET status=?, updated_at=? WHERE id=?",
        (status, int(time.time()), ticket_id),
    )
    await db.commit()


async def ticket_messages(ticket_id: int) -> list[aiosqlite.Row]:
    cur = await _conn().execute(
        "SELECT * FROM ticket_messages WHERE ticket_id=? ORDER BY id", (ticket_id,)
    )
    return await cur.fetchall()


async def tickets_by_status(status: str) -> list[aiosqlite.Row]:
    cur = await _conn().execute(
        "SELECT * FROM tickets WHERE status=? ORDER BY updated_at DESC", (status,)
    )
    return await cur.fetchall()


async def open_tickets() -> list[aiosqlite.Row]:
    cur = await _conn().execute(
        "SELECT * FROM tickets WHERE status!='closed' ORDER BY updated_at DESC"
    )
    return await cur.fetchall()
