from word_frequency import top_words


def test_counts_and_order():
    assert top_words("b a b c b a", 2) == [("b", 3), ("a", 2)]


def test_case_is_ignored_and_words_are_lower_case():
    assert top_words("Apple apple APPLE pear", 1) == [("apple", 3)]


def test_punctuation_separates_words():
    assert top_words("hi, hi! hi... bye-bye", 2) == [("hi", 3), ("bye", 2)]


def test_ties_are_alphabetical():
    assert top_words("zeta alpha mid", 3) == [("alpha", 1), ("mid", 1), ("zeta", 1)]


def test_digits_are_part_of_words():
    assert top_words("room 101 room 101 room", 2) == [("room", 3), ("101", 2)]


def test_n_larger_than_words_returns_all():
    assert top_words("one two", 10) == [("one", 1), ("two", 1)]


def test_n_zero_or_negative_returns_empty():
    assert top_words("a b c", 0) == []
    assert top_words("a b c", -1) == []


def test_empty_text():
    assert top_words("", 3) == []
    assert top_words("  ,.!  ", 3) == []
