from nhtsa_tools.text import clean_text


def test_lowercases_and_trims_spaces():
    assert clean_text('  The BRAKES Failed  ') == 'the brakes failed'


def test_symbols_become_spaces_so_words_stay_apart():
    # The bug from lecture 1.4: deleting symbols glued words together.
    assert clean_text('ELECTRICAL SYSTEM,ENGINE') == 'electrical system engine'


def test_empty_text_stays_empty():
    assert clean_text('') == ''