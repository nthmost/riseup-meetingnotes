"""
pipeline/content_guard.py — tell a real, filled-in meeting apart from the
blank/reset pad template.

The Riseup pad is reused every week: before each meeting it gets reset to a
blank copy of the org's meeting-notes template and is filled in during the
meeting. If a fetch lands on the reset template it must NOT be recorded as a
capture — a blank capture masquerades as the meeting and permanently blocks the
real notes from ever being captured (the fetch is idempotent per date, so
"already captured" would short-circuit every retry).

The signal is deliberately format-agnostic. Notes are taken by whoever shows up,
in whatever style they like — bullets, dashes, "Name: answer", "name, answer",
free prose, mixed within one meeting. So we never parse the notes' structure.
Instead we diff the pad against the template itself: every line that also
appears in the template is discarded, and what remains is text people actually
wrote. A reset pad has ~none; a held meeting has dozens to hundreds of lines.
"""
import logging
import re
from pathlib import Path
from typing import Callable, Iterable

log = logging.getLogger(__name__)

# Lines of written-in text needed to call a pad "filled". The blank template
# scores 0; the sparsest real meeting in the archive (2026-10-13) scores 25 and
# a typical one 80-150. 15 leaves headroom for a facilitator pre-filling a date,
# names and a few pre-announcements onto a reset pad before the meeting.
MIN_NOVEL_LINES = 15


def _norm_lines(text: str) -> list[str]:
    """Comment-free, whitespace-collapsed, lowercased lines with real content."""
    text = re.sub(r'<!--.*?-->', '', text, flags=re.DOTALL)
    out = []
    for line in text.splitlines():
        line = re.sub(r'\s+', ' ', line).strip()
        # Skip blank lines and pure markup/punctuation ("|-", "----", "|}").
        if len(re.sub(r'[\W_]', '', line)) < 3:
            continue
        out.append(line.lower())
    return out


def novel_lines(content: str, templates: Iterable[str]) -> list[str]:
    """Lines of content that don't appear in any of the template texts."""
    tpl: set[str] = set()
    for t in templates:
        tpl.update(_norm_lines(t))
    return [l for l in _norm_lines(content) if l not in tpl]


def is_meeting_filled(content: str, templates: Iterable[str]) -> bool:
    """True when the pad carries enough written-in text to be a held meeting.

    With no template to compare against we can't tell, so we say "blank": a
    false blank costs one skipped fetch (retried daily, alerted if persistent),
    a false filled silently freezes the wrong content into the archive.
    """
    templates = [t for t in templates if t]
    if not templates:
        return False
    return len(novel_lines(content, templates)) >= MIN_NOVEL_LINES


def blank_reason(content: str, templates: Iterable[str]) -> str:
    """Human-readable explanation for why content was judged blank."""
    templates = [t for t in templates if t]
    if not templates:
        return ("no meeting template available to compare against "
                "(set NB_WIKI_TEMPLATE_TITLE; wiki unreachable and no cached copy)")
    n = len(novel_lines(content, templates))
    return (f"only {n} line(s) of text beyond the template (need >= {MIN_NOVEL_LINES}) "
            f"— looks like the blank/reset pad, not a filled-in meeting")


def load_templates(title: str,
                   fetch_page: Callable[[str], tuple[str | None, object]],
                   cache_path: Path) -> list[str]:
    """Current template from the wiki plus the last cached copy.

    Both are returned (when they differ) so a pad reset from a slightly older
    template still diffs clean. A successful fetch refreshes the cache, which is
    the fallback when the wiki is unreachable.
    """
    texts: list[str] = []
    cached = None
    if cache_path.exists():
        cached = cache_path.read_text(encoding='utf-8', errors='replace')
    if title:
        try:
            fresh, _ = fetch_page(title)
        except Exception as e:  # network/wiki trouble: fall back to cache
            log.warning(f"[guard] could not fetch template {title!r}: {e}")
            fresh = None
        if fresh:
            texts.append(fresh)
            if fresh != cached:
                try:
                    cache_path.parent.mkdir(parents=True, exist_ok=True)
                    cache_path.write_text(fresh, encoding='utf-8')
                except OSError as e:
                    log.warning(f"[guard] could not cache template: {e}")
    if cached and cached not in texts:
        texts.append(cached)
    return texts
