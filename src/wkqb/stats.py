"""What the bot reads in its chat and what it sends, counted by kind, for monitoring. The bot only
counts; wkqb-web adds the counts of all bots up (/api/stats.php, see
Wkqb\\Controller\\ApiController::stats() there) and shows the totals on its /metrics page. Only numbers
are reported, never texts or names.

With the counts the bot reports how long ago it last read anything from its chat stream, as a sign of life:
Webkicks sends a keep-alive every minute, so a bot that reads nothing has lost its chat, however quiet the
chat is. wkqb-web shows on /metrics how many of the running bots still receive.
"""

from collections import Counter
from collections.abc import Mapping
from enum import StrEnum

import aiohttp

#: Seconds between two reports
INTERVAL = 60.0
#: Timeout for one report
TIMEOUT = 10.0


class Kind(StrEnum):
    """What a chat line was for the bot. Every line of others the bot reads counts as exactly one kind, and
    so does every line the bot sends (wkqb-web has the same list: Wkqb\\Bot\\MessageCounts::KINDS).
    Commands count whether or not the sender was allowed to use them."""

    CUSTOM_COMMAND = "custom_command"
    """A command the managers entered in the web interface"""
    SYSTEM = "system"
    """!ping, !reload, !level, !ignore, ..."""
    QUOTE = "quote"
    """!quote, !zitat, !suche"""
    POINTS = "points"
    """!mypoints, !toplist, and the commands that manage the points"""
    HANGMAN = "hangman"
    WORDMIX = "wordmix"
    QUIZ = "quiz"
    """!quiz, and right answers sent as normal messages"""
    TIMEBOMB = "timebomb"
    """!zeitbombe, !schneide, !cheat"""
    POTATO = "potato"
    """!kartoffel, !wurf"""
    UNKNOWN_COMMAND = "unknown_command"
    KI = "ki"
    """A KI entry reacted"""
    OTHER = "other"
    """Messages, whispers and /me lines the bot did nothing with, also those of ignored users"""
    LOGIN = "login"
    """Somebody else logged in"""
    OWN = "own"
    """What the bot sent: answers, greetings, game lines, ...; but not the two kinds below, and no chat
    commands like /w"""
    OWN_QUOTE = "own_quote"
    """A quote the bot sent by its schedule (not the answer to !quote)"""
    OWN_CALENDAR = "own_calendar"
    """A calendar message"""


class StatsError(Exception):
    """wkqb-web couldn't be reached or failed; the same report may work later."""


class StatsRefused(StatsError):
    """wkqb-web refused the report (4xx); it would refuse it again."""


class Counts:
    """The lines since the last report, by kind."""

    def __init__(self) -> None:
        self._counts: Counter[Kind] = Counter()

    def add(self, kind: Kind, number: int = 1) -> None:
        self._counts[kind] += number

    def take(self) -> dict[Kind, int]:
        """The counts so far; counting starts again at 0."""
        counts = dict(self._counts)
        self._counts.clear()
        return counts

    def give_back(self, counts: Mapping[Kind, int]) -> None:
        """After a report that didn't arrive: the counts go into the next one."""
        self._counts.update(counts)


async def report(
    session: aiohttp.ClientSession, url: str, counts: Mapping[Kind, int], received_ago: float | None = None
) -> None:
    """Sends the counts to wkqb-web, which adds them to its totals, and how many seconds ago the bot last read
    anything from its chat stream (None: nothing yet, which wkqb-web isn't told)."""
    body: dict[str, object] = {"messages": {str(kind): number for kind, number in counts.items()}}
    if received_ago is not None:
        body["received_seconds_ago"] = max(0, int(received_ago))
    try:
        async with session.post(url, json=body, timeout=aiohttp.ClientTimeout(total=TIMEOUT)) as response:
            if 400 <= response.status < 500:
                raise StatsRefused(f"HTTP {response.status}")
            if response.status != 200:
                raise StatsError(f"HTTP {response.status}")
    except (aiohttp.ClientError, TimeoutError) as e:
        raise StatsError(f"{type(e).__name__}: {e}") from e
