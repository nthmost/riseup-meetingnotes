"""
pipeline/content_guard.py — tell a real, filled-in meeting apart from the
blank/reset pad template.

The Riseup pad is reused every week: before each meeting it gets reset to a
blank template (section headers, an Introductions prompt, empty bodies) and is
filled in during the meeting. If a fetch lands on the reset template it must
NOT be recorded as a capture — a blank capture masquerades as the meeting and
permanently blocks the real notes from ever being captured (the fetch is
idempotent per date, so "already captured" would short-circuit every retry).

We bias hard toward "blank": only content carrying clear positive evidence of a
held meeting counts as filled. The cost of a false "blank" is one skipped fetch
(the daily window retries, and a persistent miss is alerted); the cost of a
false "filled" is a silently wrong archive — so we take the former every time.
"""
import re

# A real NB meeting always opens with an Introductions round — one line per
# attendee. Note-takers write these either as bullets ("* Name - pronouns - ...")
# or as plain lines ("Name He/Him: answer", "Name, she/her: ..."). The reset
# template has none. Requiring at least two real attendees makes a false
# "filled" essentially impossible (quorum is far higher) while a stray example
# line can't trip it.
MIN_ATTENDEES = 2


def _introductions_block(content: str) -> str:
    """Text between the Introductions header and the next section header."""
    m = re.search(r'^=+\s*Introductions\s*=+\s*$', content,
                  re.IGNORECASE | re.MULTILINE)
    if not m:
        return ''
    start = m.end()
    nxt = re.search(r'^=+\s*\S.*?=+\s*$', content[start:], re.MULTILINE)
    return content[start:start + nxt.start()] if nxt else content[start:]


# A plain (non-bullet) attendee line: a short name-ish lead followed by a
# separator — "Trey: ...", "Jonathan, He/Him: ...", "Heather - pie". A bare
# prompt like "Favorite Blinkenlights" has no separator and is not counted.
_PLAIN_ATTENDEE = re.compile(r'^[^\s:,\-–—][^:,\-–—]{0,40}?\s*[:,\-–—]')


def count_attendees(content: str) -> int:
    """Number of attendee lines in the Introductions section."""
    block = re.sub(r'<!--.*?-->', '', _introductions_block(content), flags=re.DOTALL)
    n = 0
    for line in block.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith('*'):
            item = s.lstrip('*').strip()
        elif _PLAIN_ATTENDEE.match(s):
            item = s
        else:
            continue
        # Skip the "Question: ...?" prompt and empty bullets.
        if not item or item.lower().startswith('question'):
            continue
        n += 1
    return n


def is_meeting_filled(content: str) -> bool:
    """True when content shows positive evidence of a real, held meeting."""
    return count_attendees(content) >= MIN_ATTENDEES


def blank_reason(content: str) -> str:
    """Human-readable explanation for why content was judged blank."""
    return (f"Introductions lists {count_attendees(content)} attendee(s) "
            f"(need >= {MIN_ATTENDEES}) — looks like the blank/reset pad template, "
            f"not a filled-in meeting")
