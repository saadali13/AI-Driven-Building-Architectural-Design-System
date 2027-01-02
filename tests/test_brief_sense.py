"""Wrong, impossible and contradictory briefs (test of 2 January 2027): refused in one sentence, or followed by a sentence
that says what was done instead. Nothing is changed silently."""
import pytest

from generation.brief_sense import notes, refusal, storeys_named


@pytest.mark.parametrize("brief,word", [
    ("build a 50 storey hospital on 5 marla", "hospital"),
    ("design an airport on 2 kanal plot", "airport"),
    ("10 marla house 35x65, 50 storey", "50 storeys"),
    ("house -25x45 ft LDA Lahore 3 bedrooms", "minus"),
    ("house 5x5 ft in LDA Lahore 2 bedrooms", "too small"),
    ("house 9000x9000 ft LDA Lahore 3 bedrooms", "999 ft"),
])
def test_a_request_that_is_no_house_is_refused_in_words(brief, word):
    assert word in refusal(brief)


@pytest.mark.parametrize("brief", [
    "10 marla house 35x65 in LDA Lahore, 2 storey, 4 bedrooms near the hospital",
    "5 marla house 25x45 behind a mosque, prayer room", "1 kanal plaza 50x90 with shops, 4 storey",
    "house 35x65, kitchen 10x12 ft, bedroom 12x14", "10 marla house, 9 storey", "45-25x45 ft house in Lahore",
    "7 marla ka ghar 30x55, 2 manzil, 3 kamre", "two houses on a plot of 100x200 ft",
])
def test_ordinary_briefs_are_not_refused(brief):
    assert refusal(brief) is None


@pytest.mark.parametrize("brief,word", [
    ("10 marla house, zero setbacks, cover the whole plot", "open space"),
    ("10 marla house, no windows", "no windows"), ("house with no doors and no windows", "no doors"),
    ("10 marla house, no kitchen", "no kitchen"), ("10 marla house, 0 bedrooms", "no bedroom"),
    ("single storey and 3 storey house", "two numbers"), ("make kitchen 40x50 ft", "larger than"),
])
def test_a_wish_that_is_not_followed_is_named(brief, word):
    assert any(word in n for n in notes(brief)), notes(brief)


def test_an_ordinary_brief_gets_no_such_note():
    assert notes("10 marla house 35x65 in LDA Lahore, 2 storey, 4 bedrooms, kitchen 10x12, no car porch, front setback 10 ft") == []
    assert storeys_named("2 storey house, ground floor and first floor") == [2]


def test_the_note_reaches_the_finished_design():
    from generation.program_solver import solve
    b = "5 marla house 25x45 in LDA Lahore, 2 storey, 3 bedrooms, no windows, zero setbacks"
    r = solve(b, 25, 45, storeys=2, authority="LDA", explore_alternatives=False)
    assert r["success"] and sum(a.startswith("You asked") for a in r["assumptions"]) == 2
    assert r["front_setback_ft"] >= 5.0          # the rule table's value is kept
