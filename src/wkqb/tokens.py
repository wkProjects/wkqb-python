"""Placeholders in the texts configured in the web interface.

    %USER% %TIME% %PARAM% %SATZ% %THIS% %TOTAL% ...   replaced by the given values (any case)
    %RANDOM%                                          a random number between 0 and 1
    R{Text1%OR%Text2}/R                               one of the texts, chosen at random
    $1, $2, ...                                       groups of a regex match (KI)

Values are inserted in a single pass, so a value that contains a placeholder (e.g. a %PARAM% of
"%USER%" or "R{a%OR%b}/R") is not replaced again. Values that come from the chat are HTML-escaped:
the bot may be a chat admin, whose messages can contain HTML, and must not let others send markup
through it. The configured texts themselves can contain HTML.

Nor must they let others send chat commands: a text can be a command like "/kick %PARAM%", but only if
it starts with the "/" itself. A "/" that a value brings to the start is sent as text (no_command()).
"""

import html
import random
import re
from collections.abc import Mapping

_CHOICE = re.compile(r"R\{(?P<options>.+?)\}/R", re.DOTALL)
_PLACEHOLDER = re.compile(r"%(?P<name>[A-Za-z]+)%|\$(?P<group>\d)")


def no_command(line: str) -> str:
    """The line, so that Webkicks shows a "/" at its start instead of running the line as a command.

    For lines that start with text from the chat; html.escape() leaves the "/" as it is. Webkicks passes
    entities on unchanged (docs/webkicks-protocol.md), so "&#47;" is no command, but looks like "/".
    """
    text = line.lstrip()
    return f"&#47;{text[1:]}" if text.startswith("/") else line


def render(
    template: str,
    values: Mapping[str, str | int] | None = None,
    *,
    chat_values: Mapping[str, str] | None = None,
    groups: Mapping[int, str] | None = None,
    rng: random.Random | None = None,
) -> str:
    """The template with its placeholders replaced.

    values: trusted values like %THIS%; chat_values: from chat users (escaped), like %USER%, %PARAM%;
    groups: regex groups for $1..$9 (escaped). Unknown placeholders stay as they are.
    """
    rng = rng or random.Random()
    names = {k.upper(): str(v) for k, v in (values or {}).items()}
    names |= {k.upper(): html.escape(v) for k, v in (chat_values or {}).items()}
    escaped_groups = {k: html.escape(v) for k, v in (groups or {}).items()}

    # the choices first, so a chosen text can contain placeholders
    text = _CHOICE.sub(lambda m: rng.choice(m.group("options").split("%OR%")), template)

    def replace(match: re.Match[str]) -> str:
        if (group := match.group("group")) is not None:
            return escaped_groups.get(int(group), match.group(0))
        name = match.group("name").upper()
        if name == "RANDOM":
            return str(rng.random())
        return names.get(name, match.group(0))

    rendered = _PLACEHOLDER.sub(replace, text)
    return rendered if text.lstrip().startswith("/") else no_command(rendered)
