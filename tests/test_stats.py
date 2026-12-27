import aiohttp
import pytest
from aiohttp.test_utils import TestServer

from fake_webkicks import FakeWebkicks
from wkqb.stats import Counts, Kind, StatsError, StatsRefused, report


def test_counts() -> None:
    counts = Counts()
    assert counts.take() == {}
    counts.add(Kind.KI)
    counts.add(Kind.KI)
    counts.add(Kind.LOGIN, 3)
    taken = counts.take()
    assert taken == {Kind.KI: 2, Kind.LOGIN: 3}
    counts.add(Kind.KI)
    counts.give_back(taken)  # the report failed
    assert counts.take() == {Kind.KI: 3, Kind.LOGIN: 3}
    assert counts.take() == {}


async def test_report(fake: FakeWebkicks, server: TestServer, session: aiohttp.ClientSession) -> None:
    url = str(server.make_url("/api/stats.php?b_id=abcdef1234"))
    await report(session, url, {Kind.CUSTOM_COMMAND: 3, Kind.OTHER: 120})
    assert fake.stats == [{"custom_command": 3, "other": 120}]
    assert fake.received == [None]  # nothing read yet: wkqb-web keeps what it knows
    await report(session, url, {}, 61.9)
    await report(session, url, {Kind.KI: 1}, 0.0)
    assert fake.stats[1:] == [{}, {"ki": 1}]
    assert fake.received[1:] == [61, 0]


def test_kinds() -> None:
    # as wkqb-web's Wkqb\\Bot\\MessageCounts::KINDS: it leaves out what it doesn't know
    assert [str(kind) for kind in Kind] == [
        "custom_command",
        "system",
        "quote",
        "points",
        "hangman",
        "wordmix",
        "quiz",
        "timebomb",
        "potato",
        "unknown_command",
        "ki",
        "other",
        "login",
        "own",
        "own_quote",
        "own_calendar",
    ]


async def test_report_errors(fake: FakeWebkicks, server: TestServer, session: aiohttp.ClientSession) -> None:
    url = str(server.make_url("/api/stats.php?b_id=abcdef1234"))
    fake.fail["stats"] = 503
    with pytest.raises(StatsError, match="HTTP 503") as error:
        await report(session, url, {Kind.OTHER: 1})
    assert not isinstance(error.value, StatsRefused)  # worth another try
    with pytest.raises(StatsError, match="ClientConnectorError") as error:
        await report(session, "http://127.0.0.1:1/x", {Kind.OTHER: 1})
    assert not isinstance(error.value, StatsRefused)
    for status in (400, 404):
        fake.fail["stats"] = status
        with pytest.raises(StatsRefused, match=f"HTTP {status}"):
            await report(session, url, {Kind.OTHER: 1})
    assert fake.stats == []
