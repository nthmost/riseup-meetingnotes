"""Tests for the blank-vs-filled pad guard (pipeline/content_guard.py).

The guard must not depend on how the notes are formatted: different note-takers
write the roll and items as bullets, dashes, "Name: answer", bare "name, answer"
lines, or prose — sometimes mixed within one meeting.
"""
from pipeline import content_guard as cg

TEMPLATE = """\
{{template/meeting}}
<!-- Things to update before uploading the meeting notes: -->
{{meetings2026}}

These are the notes from the XXXth Meeting of Noisebridge.

{|class="wikitable"
! Date
| 2026 mm dd  UPDATE DATE
|-
! Note-taker[s]
|
|}

== Meeting Summary ==
* Announcements:
* Consensus Items:

= Introductions =
<!-- * Ask people to share their name, pronouns, and an answer -->

= Short announcements and events =
<!-- 60-second description per item -->

= Excellence =
'''Our One Rule is to Be Excellent to Each Other.'''
What does that mean? Please see our page on [[Excellence]] !

== Brief Kudos ==

= Discussion Items =

= End of Meeting =
"""

# The reset pad: the template, with whitespace jiggled by the copy-paste.
BLANK = TEMPLATE.replace("= Introductions =", "=  Introductions  =\n\n")


def _meeting(roll: list[str]) -> str:
    """The template with a roll and some ordinary meeting content filled in."""
    body = "\n".join(roll)
    return TEMPLATE.replace(
        "= Introductions =\n",
        "= Introductions =\nFavorite pie?\n" + body + "\n",
    ).replace(
        "= Short announcements and events =\n",
        "= Short announcements and events =\n"
        "Julius: talked with an attorney\nNB 18 is this weekend\n",
    ).replace(
        "== Brief Kudos ==\n",
        "== Brief Kudos ==\nkudos to the cafe hosts\nmarcy for cleaning the toaster\n",
    )


NAMES = ["barbie", "victoria", "naomi", "miko", "heather", "jet", "daniel",
         "sam", "abbey", "chris", "eric", "carl", "alex"]


def test_template_itself_is_blank():
    assert cg.novel_lines(TEMPLATE, [TEMPLATE]) == []
    assert not cg.is_meeting_filled(TEMPLATE, [TEMPLATE])


def test_reset_pad_with_whitespace_noise_is_blank():
    assert not cg.is_meeting_filled(BLANK, [TEMPLATE])


def test_bulleted_roll_is_filled():
    assert cg.is_meeting_filled(_meeting([f"* {n} - she/her - pie" for n in NAMES]), [TEMPLATE])


def test_plain_colon_roll_is_filled():
    assert cg.is_meeting_filled(_meeting([f"{n} He/Him: pie" for n in NAMES]), [TEMPLATE])


def test_mixed_messy_roll_is_filled():
    # Real 2026-10-13 style: dashes, no-space dashes, bare commas, all mixed.
    roll = ["(name + dream vehicle)", "- jet, fighter jet / f22", "-abbey, telepathic birds",
            "blue, bike that never needs maintenance", "chris, car with 4+ wheels",
            "heather, mech or powersuit", "eric, (public?) transit", "carl, sailboat etc",
            "alex, something cool", "sam high-speed rail", "daniel bmw"]
    assert cg.is_meeting_filled(_meeting(roll), [TEMPLATE])


def test_no_introductions_section_at_all_still_filled():
    # Someone deleted the headers and just typed notes: still a meeting.
    prose = "\n".join(f"{n} said something about item {i}" for i, n in enumerate(NAMES * 2))
    assert cg.is_meeting_filled(prose, [TEMPLATE])


def test_prefilled_date_and_a_few_preannouncements_still_blank():
    pre = BLANK.replace("| 2026 mm dd  UPDATE DATE", "| 2026 12 15") + (
        "\nNote-Taker: Chaz\nYegor: FULU meeting tomorrow\nTrey: GDC party later\n")
    assert not cg.is_meeting_filled(pre, [TEMPLATE])


def test_older_template_copy_also_diffs_clean():
    old_tpl = TEMPLATE + "\n= Old Section Nobody Uses =\nsome old boilerplate text here\n"
    assert not cg.is_meeting_filled(old_tpl, [TEMPLATE, old_tpl])


def test_no_template_means_blank():
    assert not cg.is_meeting_filled(_meeting([f"* {n}" for n in NAMES]), [])
    assert "no meeting template" in cg.blank_reason("x", [])


def test_blank_reason_reports_count():
    assert "0 line(s)" in cg.blank_reason(TEMPLATE, [TEMPLATE])


def test_load_templates_caches_and_falls_back(tmp_path):
    cache = tmp_path / "meeting_template.txt"
    assert cg.load_templates("T", lambda t: ("TPL v1", 1), cache) == ["TPL v1"]
    assert cache.read_text() == "TPL v1"

    def down(_):
        raise OSError("wiki down")
    assert cg.load_templates("T", down, cache) == ["TPL v1"]

    # Template changed on the wiki: use both the new and the cached old copy.
    assert cg.load_templates("T", lambda t: ("TPL v2", 2), cache) == ["TPL v2", "TPL v1"]
    assert cache.read_text() == "TPL v2"


def test_load_templates_no_title_uses_cache_only(tmp_path):
    cache = tmp_path / "meeting_template.txt"
    assert cg.load_templates("", lambda t: ("X", 1), cache) == []
    cache.write_text("cached")
    assert cg.load_templates("", lambda t: ("X", 1), cache) == ["cached"]
