"""Tests for the blank-vs-filled pad guard (pipeline/content_guard.py)."""
from pipeline import content_guard as cg

# A reset pad: section headers and the Introductions prompt, but no attendees
# and empty bodies — what the pad looks like before a meeting is written up.
BLANK = """\
{{meetings2026}}

{|class="wikitable"
! Date
| 2026 mm dd  UPDATE DATE
|}

== Meeting Summary ==
<!-- FILL OUT AT END OF MEETING -->

= Introductions =

Question: Favorite pie??

= Short announcements and events =

= Discussion Items =

== 1: [topic] ==

= End of Meeting =
"""

# A real, held meeting: Introductions has a roll of attendees.
FILLED = """\
{{meetings2026}}

== Meeting Summary ==

= Introductions =

Question: Favorite pie??

* Barbie - she/her - honey pecan pie w/ vanilla ice cream
* Victoria - she/her - apple pie
* Nthmost - she/her - pumpkin pie
* Miko -
* Heather - pumpkin pie

= Short announcements and events =

* Zack - potential flooding and big rains coming.

= End of Meeting =
"""


def test_blank_template_is_not_filled():
    assert not cg.is_meeting_filled(BLANK)
    assert cg.count_attendees(BLANK) == 0


def test_real_meeting_is_filled():
    assert cg.is_meeting_filled(FILLED)
    # Five attendee bullets, including Miko's empty-answer line; the "Question:"
    # prompt is not counted.
    assert cg.count_attendees(FILLED) == 5


def test_question_prompt_not_counted_as_attendee():
    only_prompt = "= Introductions =\n\nQuestion: Favorite pie??\n\n= Next =\n"
    assert cg.count_attendees(only_prompt) == 0


def test_single_attendee_below_threshold():
    one = "= Introductions =\n\n* Solo - they/them - pie\n\n= Next =\n"
    assert cg.count_attendees(one) == 1
    assert not cg.is_meeting_filled(one)


def test_missing_introductions_section_is_not_filled():
    assert not cg.is_meeting_filled("= Some Other Section =\n* a\n* b\n* c\n")


def test_blank_reason_mentions_attendee_count():
    assert "0 attendee" in cg.blank_reason(BLANK)


# Dec 2026: note-takers wrote the roll as plain "Name pronouns: answer" lines
# with no bullets, under a bare prompt line. Must still count as filled.
PLAIN_ROLL = """\
= Introductions =
<!-- * Ask people to share their name, pronouns -->
Favorite Blinkenlights
Trey: He/Him, Vape Blinkenlights
Jonathan, He/Him: Sk6803
Chaz He/Whatever: Dream Productivity Lights
SolderFumes: ...
Heather: she/her. FlashenTashen

= Short announcements and events =
"""


def test_plain_unbulleted_roll_counts():
    assert cg.count_attendees(PLAIN_ROLL) == 5
    assert cg.is_meeting_filled(PLAIN_ROLL)


def test_bare_prompt_and_comment_not_counted():
    blank = ("= Introductions =\n<!-- * Ask: name, pronouns -->\n"
             "Favorite Blinkenlights\n\n= Next =\n")
    assert cg.count_attendees(blank) == 0
