import os

from dotenv import load_dotenv

load_dotenv()

# ─────────────────────────────────────────────────────────────────────────────
# Вставьте сюда токен бота от @BotFather, например:
#   TOKEN = "123456:AA...your-token..."
# Если оставить пустым, токен будет взят из переменной окружения / .env (BOT_TOKEN).
# ВНИМАНИЕ: не публикуйте реальный токен в открытых репозиториях.
TOKEN = ""
# ─────────────────────────────────────────────────────────────────────────────


def _int(name: str, default: int = 0) -> int:
    raw = os.getenv(name, str(default)).strip()
    try:
        return int(raw)
    except ValueError:
        return default


BOT_TOKEN: str = (TOKEN or os.getenv("BOT_TOKEN", "")).strip()

# Owner / admin Telegram id. Можно задать прямо здесь или через .env (OWNER_ID).
OWNER_ID: int = _int("OWNER_ID", 8522769279)

# Telegram @username the "buy premium" button points to (without @).
PREMIUM_CONTACT: str = os.getenv("PREMIUM_CONTACT", "qqqqrent").lstrip("@")

# SQLite database path.
DB_PATH: str = os.getenv("DB_PATH", "bot.db")

# Daily free searches for regular (non-premium) users.
FREE_DAILY_SEARCHES: int = _int("FREE_DAILY_SEARCHES", 10)
# Daily free searches for premium users.
PREMIUM_DAILY_SEARCHES: int = _int("PREMIUM_DAILY_SEARCHES", 200)

# Length rules.
REGULAR_MIN_LEN: int = _int("REGULAR_MIN_LEN", 6)
REGULAR_MAX_LEN: int = _int("REGULAR_MAX_LEN", 7)
PREMIUM_MIN_LEN: int = _int("PREMIUM_MIN_LEN", 5)
PREMIUM_MAX_LEN: int = _int("PREMIUM_MAX_LEN", 7)

# How many free usernames a single search tries to return.
RESULTS_PER_SEARCH: int = _int("RESULTS_PER_SEARCH", 5)
# Maximum candidates probed during a single search before giving up.
MAX_CANDIDATES_PER_SEARCH: int = _int("MAX_CANDIDATES_PER_SEARCH", 80)

# Concurrency for availability checks.
CHECK_CONCURRENCY: int = _int("CHECK_CONCURRENCY", 8)

# Referral bonus (extra one-off searches added to balance per invited user).
REFERRAL_BONUS: int = _int("REFERRAL_BONUS", 5)

# Daily bonus searches a user can claim once every 24h.
DAILY_BONUS: int = _int("DAILY_BONUS", 3)

# Mandatory subscription channel (e.g. "@hento_nick"). Empty disables the gate.
# The bot must be an administrator of this channel to verify membership.
REQUIRED_CHANNEL: str = os.getenv("REQUIRED_CHANNEL", "@hento_nick").strip()


def required_channel_username() -> str:
    """Channel username without @, or '' when disabled."""
    ch = REQUIRED_CHANNEL.strip()
    if ch.startswith("https://t.me/"):
        ch = ch.rsplit("/", 1)[-1]
    return ch.lstrip("@")


def validate() -> None:
    missing = []
    if not BOT_TOKEN:
        missing.append("BOT_TOKEN")
    if not OWNER_ID:
        missing.append("OWNER_ID")
    if missing:
        raise SystemExit(
            "Missing required environment variables: "
            + ", ".join(missing)
            + ". Copy .env.example to .env and fill them in."
        )
