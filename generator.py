"""Username candidate generation."""
from __future__ import annotations

import itertools
import random
import string

LETTERS = string.ascii_lowercase
LETTERS_DIGITS = string.ascii_lowercase + string.digits

# Consonant/vowel pools for pronounceable ("nice") usernames.
_CONS = "bcdfghjklmnpqrstvwxz"
_VOWELS = "aeiouy"


def random_candidates(length: int, count: int) -> list[str]:
    """Random telegram-valid usernames of the given length (letters + digits)."""
    out: set[str] = set()
    attempts = 0
    while len(out) < count and attempts < count * 20:
        attempts += 1
        first = random.choice(LETTERS)
        rest = "".join(random.choice(LETTERS_DIGITS) for _ in range(length - 2))
        last = random.choice(LETTERS + string.digits)
        out.add(first + rest + last)
    return list(out)


def pronounceable_candidates(length: int, count: int) -> list[str]:
    """Alternating consonant/vowel usernames that read nicely."""
    out: set[str] = set()
    attempts = 0
    while len(out) < count and attempts < count * 20:
        attempts += 1
        chars = []
        use_cons = random.random() < 0.5
        for _ in range(length):
            chars.append(random.choice(_CONS if use_cons else _VOWELS))
            use_cons = not use_cons
        out.add("".join(chars))
    return list(out)


def pattern_candidates(pattern: str, limit: int) -> list[str]:
    """Expand a mask like 'a?b?c' where '?' is a wildcard over [a-z0-9].

    Returns up to `limit` candidates (shuffled when the space is large).
    """
    pattern = pattern.strip().lower()
    positions = [i for i, ch in enumerate(pattern) if ch == "?"]
    if not positions:
        return [pattern]

    # Position 0 must stay a letter; other wildcards may be letters or digits.
    pools = [LETTERS if pos == 0 else LETTERS_DIGITS for pos in positions]
    total = 1
    for pool in pools:
        total *= len(pool)
    chars = list(pattern)

    if total <= limit * 4:
        results = []
        for combo in itertools.product(*pools):
            for pos, ch in zip(positions, combo):
                chars[pos] = ch
            results.append("".join(chars))
        random.shuffle(results)
        return results[:limit]

    # Large space: sample random fills.
    out: set[str] = set()
    attempts = 0
    while len(out) < limit and attempts < limit * 20:
        attempts += 1
        for pos, pool in zip(positions, pools):
            chars[pos] = random.choice(pool)
        out.add("".join(chars))
    return list(out)


def valid_pattern(pattern: str) -> bool:
    pattern = pattern.strip().lower()
    if not (5 <= len(pattern) <= 32):
        return False
    allowed = set(LETTERS_DIGITS + "?_")
    if any(ch not in allowed for ch in pattern):
        return False
    if "__" in pattern:
        return False
    # First char must be a fixed letter or a wildcard (filled with a letter).
    if pattern[0] != "?" and pattern[0] not in LETTERS:
        return False
    return True
