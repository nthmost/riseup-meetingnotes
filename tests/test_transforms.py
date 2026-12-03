"""
Unit tests for org_pipeline/transforms.py.

These run in milliseconds — no network, no AI, no subprocess.
"""
from transforms import (
    should_remove_line,
    clean_inline,
    strip_html_comments,
    fix_ordered_lists,
    fix_topic_headers,
    fix_nav_links,
    fix_date_metadata,
    fix_metadata_table,
    fix_discussion_item_blocks,
    strip_angle_bracket_placeholders,
    insert_summary,
    link_summary_discussion_items,
    ensure_bullets,
    _ordinal,
    strip_artifacts,
    format_speaker_attributions,
)


# ── should_remove_line ────────────────────────────────────────────────────────

def test_removes_exact_artifact():
    assert should_remove_line('</div>') is True
    assert should_remove_line('  </div>  ') is True

def test_keeps_real_content():
    assert should_remove_line('* Naomi: hello everyone') is False
    assert should_remove_line('== Discussion Items ==') is False

def test_removes_startswith_artifact():
    assert should_remove_line('* Click here to edit') is True
    assert should_remove_line('---') is True

def test_removes_update_meeting_links():
    assert should_remove_line('** Update last meeting: https://example.com') is True
    assert should_remove_line('** Update next meeting: https://example.com') is True

def test_removes_remove_me_line():
    assert should_remove_line(
        '<code>Only after finishing notes, writing summary, uploading summary to discord/email. REMOVE ME (and above).</code></div>'
    ) is True

def test_removes_empty_summary_bullet():
    assert should_remove_line('* Fundraising Update:') is True
    assert should_remove_line('* Fundraising Update: $500 raised') is False


# ── clean_inline ──────────────────────────────────────────────────────────────

def test_clean_inline_removes_two_minutes_max():
    assert clean_inline('* Item) TWO MINUTES MAX') == '* Item'


# ── strip_html_comments ───────────────────────────────────────────────────────

def test_strips_single_line_comment():
    assert strip_html_comments('hello <!-- world --> there') == 'hello  there'

def test_strips_multiline_comment():
    # Multi-line mode triggers when <!-- appears AFTER real content on a line
    text = 'real content <!-- start\nmiddle\nend -->\nafter'
    result = strip_html_comments(text)
    assert 'real content' in result
    assert 'middle' not in result
    assert 'after' in result

def test_line_only_comment_does_not_swallow_next_line():
    # A line that IS the comment (starts with <!--, unclosed) is removed,
    # but multi-line mode is NOT entered — the following lines are preserved.
    text = 'before\n<!-- orphan comment\nmiddle\nafter'
    result = strip_html_comments(text)
    assert 'before' in result
    assert 'middle' in result  # preserved — multi-line mode not triggered
    assert 'after' in result

def test_removes_comment_only_line():
    result = strip_html_comments('<!-- only comment -->')
    assert result.strip() == ''


# ── _ordinal ──────────────────────────────────────────────────────────────────

def test_ordinal():
    assert _ordinal(1)   == '1st'
    assert _ordinal(2)   == '2nd'
    assert _ordinal(3)   == '3rd'
    assert _ordinal(4)   == '4th'
    assert _ordinal(11)  == '11th'
    assert _ordinal(12)  == '12th'
    assert _ordinal(13)  == '13th'
    assert _ordinal(21)  == '21st'
    assert _ordinal(859) == '859th'


# ── fix_ordered_lists ─────────────────────────────────────────────────────────

def test_converts_numbered_list():
    text = '1. First\n2. Second\n3. Third'
    result = fix_ordered_lists(text)
    assert '# First' in result
    assert '# Second' in result
    assert '# Third' in result

def test_ignores_lone_item():
    text = '1. Only item'
    result = fix_ordered_lists(text)
    assert '1. Only item' in result  # not converted — needs at least 2

def test_converts_paren_style():
    text = '1) Alpha\n2) Beta'
    result = fix_ordered_lists(text)
    assert '# Alpha' in result
    assert '# Beta' in result


# ── fix_topic_headers ─────────────────────────────────────────────────────────

def test_resolves_topic_placeholder():
    lines = [
        '== 1: [topic] ==',
        'On topic: Wheezy ATL',
        'Some content',
    ]
    result = fix_topic_headers(lines)
    assert result[0] == '== 1: Wheezy ATL =='


# ── fix_nav_links ─────────────────────────────────────────────────────────────

def test_replaces_prev_next_links():
    text = (
        '[[Meeting_Notes_2026 MONTH DAY|Previous Meeting]]\n'
        '[[Meeting_Notes_2026 MONTH DAY|Next Meeting]]'
    )
    result = fix_nav_links(text, '2026_04_08')
    assert 'Meeting_Notes_2026_04_01|Previous Meeting' in result
    assert 'Meeting_Notes_2026_04_15|Next Meeting' in result


# ── insert_summary ────────────────────────────────────────────────────────────

def test_inserts_summary():
    text = '== Meeting Summary ==\n\nold content\n\n== Next Section ==\n'
    result = insert_summary(text, 'New summary text')
    assert 'New summary text' in result
    assert 'old content' not in result
    assert '== Next Section ==' in result


# ── ensure_bullets ────────────────────────────────────────────────────────────

def test_ensure_bullets_adds_bullet():
    text = '= Introductions =\nHello I am Naomi\n= Next Section =\n'
    result = ensure_bullets(text, ['Introductions'])
    assert '* Hello I am Naomi' in result

def test_ensure_bullets_leaves_existing():
    text = '= Introductions =\n* Already a bullet\n= Next =\n'
    result = ensure_bullets(text, ['Introductions'])
    assert '* Already a bullet' in result
    assert '* * ' not in result  # no double-bullet


# ── strip_artifacts (integration of all the above) ────────────────────────────

def test_strip_artifacts_removes_div_wrapper():
    text = '<div style="background-color:#ddd8;border:3px dashed #3338;padding:3px;">\ncontent\n</div>'
    result = strip_artifacts(text)
    assert '<div' not in result
    assert 'content' in result

def test_strip_artifacts_collapses_blank_lines():
    text = 'line one\n\n\n\nline two'
    result = strip_artifacts(text)
    assert '\n\n\n' not in result

# ── strip_angle_bracket_placeholders ─────────────────────────────────────────

def test_strips_angle_brackets_from_param_value():
    text = '| topic = <Music Room Etiquette/Cleanup >\n| raised_by = <Lucifer>\n'
    result = strip_angle_bracket_placeholders(text)
    assert '| topic = Music Room Etiquette/Cleanup' in result
    assert '| raised_by = Lucifer' in result
    assert '<' not in result

def test_leaves_partial_angle_brackets_alone():
    # Only strips when <...> is the entire value — not inline URLs or partial wraps
    text = '| seeking = decision/outcome/advice/[?]\n'
    result = strip_angle_bracket_placeholders(text)
    assert result == text

def test_fix_topic_headers_strips_angle_brackets_from_topic():
    lines = [
        '== [num]: [topic-short] ==',
        '{{DiscussionItem|',
        '| topic = <Music Room Etiquette/Cleanup >',
        '| raised_by = <Lucifer>',
        '}}',
    ]
    result = fix_topic_headers(lines)
    assert result[0] == '== 1: Music Room Etiquette/Cleanup =='


# ─────────────────────────────────────────────────────────────────────────────

def test_strip_artifacts_strips_leading_whitespace():
    # Both spaces and tabs must be stripped — Riseup pads often produce tab-indented output.
    # A leading tab before * or = breaks MediaWiki bullet/header markup entirely.
    space_text = '    == Discussion Items ==\n    * Naomi: hello\n'
    tab_text = '\t== Discussion Items ==\n\t* Naomi: hello\n\t| param = value\n'
    for text in (space_text, tab_text):
        result = strip_artifacts(text)
        for line in result.splitlines():
            assert not line[0:1] in (' ', '\t'), f'leading whitespace left in: {line!r}'


# ── format_speaker_attributions ───────────────────────────────────────────────

def test_indented_notes_attributions_and_discussion_block():
    # Simulate a pad where the notetaker indented everything with spaces.
    # After strip_artifacts the spaces are gone, so attributions and
    # DiscussionItem params must be handled correctly by later transforms.
    raw = (
        '    == 3: NFC tags ==\n'
        '    Naomi: i have a stack of NFC tags you can scan\n'
        '\n'
        '    Newman: definitely, ok let\'s close this one down.\n'
        '\n'
        '    == 4: elevator / ADA ==\n'
        '    {{DiscussionItem|\n'
        '     | topic = elevator / ADA\n'
        '     | raised_by = Khalila\n'
        '     | seeking = consensus\n'
        '    }}\n'
    )
    cleaned = strip_artifacts(raw)
    # No leading spaces remain
    for line in cleaned.splitlines():
        assert not line.startswith(' '), f'leading space left in: {line!r}'

    # Attributions format correctly after de-indentation
    attributed = format_speaker_attributions(cleaned)
    assert "'''Naomi:'''" in attributed
    assert "'''Newman:'''" in attributed

    # DiscussionItem block closes properly after de-indentation
    fixed = fix_discussion_item_blocks(cleaned)
    assert '{{DiscussionItem|' in fixed
    assert '}}' in fixed
    assert '| topic = elevator / ADA' in fixed


def test_formats_colon_attribution():
    text = '= Discussion Items =\n* Alice: said something\n'
    result = format_speaker_attributions(text)
    assert "'''Alice:'''" in result

def test_formats_dash_attribution():
    text = '= Discussion Items =\n* Bob - did a thing\n'
    result = format_speaker_attributions(text)
    assert "'''Bob:'''" in result

def test_formats_lowercase_colon_attribution():
    text = '= Discussion Items =\n* naomi: said something\n'
    result = format_speaker_attributions(text)
    assert "'''naomi:'''" in result

def test_formats_lowercase_dash_attribution():
    text = '= Discussion Items =\n* jc - did a thing\n'
    result = format_speaker_attributions(text)
    assert "'''jc:'''" in result

def test_lowercase_multiword_label_not_attributed():
    # Multi-word lowercase labels are NOT speaker names — the capitalized
    # continuation requirement keeps "action item:" from being captured.
    text = '= Discussion Items =\n* action item: fix the laser\n'
    result = format_speaker_attributions(text)
    assert "'''action item:'''" not in result
    assert "'''action:'''" not in result

def test_lowercase_label_words_not_attributed():
    # Common single-word labels must not be treated as speaker names,
    # in either colon or dash form.
    for line in ('* note: remember to lock up',
                 '* todo - fix the laser',
                 '* fyi: parking changed'):
        text = f'= Discussion Items =\n{line}\n'
        result = format_speaker_attributions(text)
        assert "'''" not in result, f'label wrongly attributed: {line!r} -> {result!r}'

def test_name_starting_with_label_letters_still_attributed():
    # A real name that merely starts with a denylisted word is unaffected.
    text = '= Discussion Items =\n* Noteworthy: said something\n'
    result = format_speaker_attributions(text)
    assert "'''Noteworthy:'''" in result

def test_skips_introductions_section():
    text = '= Introductions =\n* Carol: intro blurb\n= Discussion Items =\n'
    result = format_speaker_attributions(text)
    # Carol's line is in Introductions — should NOT be reformatted
    assert "* Carol: intro blurb" in result

def test_formats_bare_dash_space_before_no_space_after():
    # "Heather -equipment" pattern — space before dash, no space after
    text = '= Discussion Items =\nHeather -equipment damage\n'
    result = format_speaker_attributions(text)
    assert "'''Heather:'''" in result

def test_formats_bare_dash_no_space_before():
    # "Name- text" pattern — no space before dash, space after
    text = '= Discussion Items =\nNixxy- In the wood shop\n'
    result = format_speaker_attributions(text)
    assert "'''Nixxy:'''" in result

def test_multiword_dash_not_attributed():
    # Multi-word + dash must NOT be treated as attribution
    text = '= Discussion Items =\nMusic Room - needs cleanup\n'
    result = format_speaker_attributions(text)
    assert "'''" not in result
    assert 'Music Room - needs cleanup' in result

def test_blank_lines_inserted_between_unspaced_attributions():
    # Notetakers who don't double-space between attributions should still get
    # blank lines inserted so MediaWiki renders each as a separate paragraph.
    text = '= Discussion Items =\nHeather -equipment damage\nNixxy - In the wood shop\nJulius - We should exercise\n'
    result = format_speaker_attributions(text)
    assert "'''Heather:'''" in result
    assert "'''Nixxy:'''" in result
    assert "'''Julius:'''" in result
    # Each attribution must be separated by a blank line
    assert "'''Heather:''' equipment damage\n\n'''Nixxy:'''" in result
    assert "'''Nixxy:''' In the wood shop\n\n'''Julius:'''" in result

def test_blank_lines_between_attributions_any_section():
    # Attributions in any section (e.g. Kudos) should be separated by blank lines
    text = '= Brief Kudos =\n* Alice: fixed the laser\n* Bob: helped a new person\n'
    result = format_speaker_attributions(text)
    assert "'''Alice:''' fixed the laser\n\n'''Bob:''' helped a new person" in result


# ── fix_date_metadata ─────────────────────────────────────────────────────────

def test_date_numeric_with_update_date():
    text = '| 2026 4 14  UPDATE DATE'
    result = fix_date_metadata(text, '2026_04_14')
    assert result == '| 2026-04-14'

def test_date_placeholder_mm_dd():
    text = '| 2026 mm dd  UPDATE DATE'
    result = fix_date_metadata(text, '2026_04_14')
    assert result == '| 2026-04-14'

def test_date_already_correct():
    # A correctly-filled date should be normalised but not broken
    text = '| 2026 04 14'
    result = fix_date_metadata(text, '2026_04_14')
    assert result == '| 2026-04-14'


# ── fix_metadata_table ────────────────────────────────────────────────────────

def test_fix_metadata_table_joins_notetakers():
    text = (
        '! Note-taker[s]\n'
        '| Alice\n'
        '| Bob\n'
        '| Carol\n'
        '! Moderator[s]\n'
        '| Dave\n'
    )
    result = fix_metadata_table(text)
    assert '| Alice, Bob, Carol' in result
    assert '|-' in result
    assert '! Moderator[s]' in result

def test_fix_metadata_table_adds_row_separator():
    text = (
        '! Note-taker[s]\n'
        '| Alice\n'
        '| Bob\n'
        '! Moderator[s]\n'
        '| Carol\n'
    )
    result = fix_metadata_table(text)
    lines = result.splitlines()
    notetaker_idx = next(i for i, l in enumerate(lines) if 'Note-taker' in l)
    moderator_idx = next(i for i, l in enumerate(lines) if 'Moderator' in l)
    separator_idx = next(i for i, l in enumerate(lines) if l.strip() == '|-')
    assert notetaker_idx < separator_idx < moderator_idx

def test_fix_metadata_table_single_notetaker_unchanged_content():
    text = (
        '! Note-taker[s]\n'
        '| Alice\n'
        '! Moderator[s]\n'
        '| Bob\n'
    )
    result = fix_metadata_table(text)
    assert '| Alice' in result
    assert '|-' in result

def test_fix_metadata_table_ignores_row_separator_cell():
    # A pre-existing |- row separator between Note-taker and Moderator must not
    # be joined in as a spurious "-" name (issue #9).
    text = (
        '! Note-taker[s]\n'
        '| NEWMAN \n'
        '|-\n'
        '! Moderator[s]\n'
        '| Jet\n'
    )
    result = fix_metadata_table(text)
    assert '| NEWMAN\n' in result
    assert ', -' not in result
    assert 'NEWMAN, -' not in result

def test_fix_metadata_table_skips_dash_placeholder_cell():
    text = (
        '! Note-taker[s]\n'
        '| Alice\n'
        '| -\n'
        '! Moderator[s]\n'
        '| Bob\n'
    )
    result = fix_metadata_table(text)
    assert '| Alice\n' in result
    assert ', -' not in result

def test_fix_metadata_table_ignores_styled_row_separator():
    # Row separators may carry attributes (|- style="…"); they must not leak
    # into the joined note-taker cell (issue #9).
    text = (
        '! Note-taker[s]\n'
        '| Alice\n'
        '|- style="background:#eee"\n'
        '! Moderator[s]\n'
        '| Bob\n'
    )
    result = fix_metadata_table(text)
    assert '| Alice\n' in result
    assert 'style' not in result.split('! Moderator')[0]

def test_fix_metadata_table_preserves_hyphenated_name():
    text = (
        '! Note-taker[s]\n'
        '| Jean-Luc\n'
        '! Moderator[s]\n'
        '| Bob\n'
    )
    result = fix_metadata_table(text)
    assert '| Jean-Luc' in result


# ── link_summary_discussion_items ──────────────────────────────────────────────

def _summary_doc(*items):
    """Build a minimal page: a Meeting Summary list + two detailed sections."""
    bullets = '\n'.join(f'*# {it}' for it in items)
    return (
        '== Meeting Summary ==\n'
        "'''The meeting covered a few topics.'''\n"
        "* '''Discussion Items:'''\n"
        f'{bullets}\n'
        '\n'
        '= Discussion Items =\n'
        '== 1: Budget for laser cutter ==\n'
        'Full write-up about the laser cutter.\n'
        '== 2: Front door lock replacement ==\n'
        'Full write-up about the lock.\n'
    )


def test_link_summary_fuzzy_match():
    doc = _summary_doc('Laser cutter: $500 approved', 'Door lock: deferred')
    out = link_summary_discussion_items(doc)
    # fuzzy word-overlap routes each bullet to the right section regardless of order
    assert '*# [[#1: Budget for laser cutter|Laser cutter: $500 approved]]' in out
    assert '*# [[#2: Front door lock replacement|Door lock: deferred]]' in out


def test_link_summary_positional_fallback():
    # no shared words with either heading → fall back to position (k-th section)
    doc = _summary_doc('Mystery topic one: ok', 'Mystery topic two: ok')
    out = link_summary_discussion_items(doc)
    assert '*# [[#1: Budget for laser cutter|Mystery topic one: ok]]' in out
    assert '*# [[#2: Front door lock replacement|Mystery topic two: ok]]' in out


def test_link_summary_more_bullets_than_sections_left_plain():
    doc = _summary_doc('Laser cutter: approved', 'Door lock: deferred', 'Bonus unrelated item: noted')
    out = link_summary_discussion_items(doc)
    lines = out.split('\n')
    # the third bullet has no section to point at — stays unlinked
    assert any(l == '*# Bonus unrelated item: noted' for l in lines)


def test_link_summary_idempotent():
    doc = _summary_doc('Laser cutter: approved', 'Door lock: deferred')
    once = link_summary_discussion_items(doc)
    twice = link_summary_discussion_items(once)
    assert once == twice  # already-linked bullets are skipped


def test_link_summary_no_sections_noop():
    doc = (
        '== Meeting Summary ==\n'
        "* '''Discussion Items:'''\n"
        '*# Something happened: ok\n'
    )
    assert link_summary_discussion_items(doc) == doc
