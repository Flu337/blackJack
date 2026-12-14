import pytest

from engine.cards import Card, make_cards, normalize_rank, rank_value
from engine.hand import add_value, hand_value, hand_from_ranks, total_values


@pytest.mark.parametrize(
    "rank,value",
    [("A", 1), ("2", 2), ("9", 9), ("10", 10), ("J", 10), ("Q", 10), ("K", 10)],
)
def test_rank_values(rank, value):
    assert rank_value(rank) == value


def test_rank_aliases():
    assert normalize_rank("t") == "10"
    assert normalize_rank("ace") == "A"
    assert normalize_rank("queen") == "Q"
    with pytest.raises(ValueError):
        normalize_rank("1x")


def test_make_cards():
    cards = make_cards("A5")
    assert [c.rank for c in cards] == ["A", "5"]
    assert [c.value for c in cards] == [1, 5]
    assert [c.value for c in make_cards(["10", "K", "Q", "J"])] == [10, 10, 10, 10]


@pytest.mark.parametrize(
    "ranks,total,soft,blackjack",
    [
        (["10", "7"], 17, False, False),
        (["A", "6"], 17, True, False),
        (["A", "K"], 21, True, True),
        (["A", "A"], 12, True, False),
        (["A", "A", "9"], 21, True, False),
        (["A", "A", "A"], 13, True, False),
        (["K", "Q", "J"], 30, False, False),
        (["A", "5", "10"], 16, False, False),
        (["A", "A", "5", "10"], 17, False, False),
    ],
)
def test_hand_values(ranks, total, soft, blackjack):
    hv = hand_from_ranks(ranks)
    assert hv.total == total
    assert hv.soft is soft
    assert hv.is_blackjack is blackjack


def test_ace_reduction():
    hv = hand_value([Card("A"), Card("9"), Card("5")])
    assert hv.total == 15
    assert hv.soft is False
    assert hv.aces == 1


def test_add_value_matches_full_hand():
    sequences = [
        [1, 10],
        [1, 1, 9],
        [1, 5, 10],
        [5, 6],
        [10, 10, 2],
        [1, 1, 1, 8],
    ]
    for values in sequences:
        total, soft = 0, False
        for value in values:
            total, soft = add_value(total, soft, value)
        expected, expected_soft = total_values(values)
        assert (total, soft) == (expected, expected_soft)


def test_bust():
    hv = hand_from_ranks(["K", "Q", "5"])
    assert hv.total == 25
    assert hv.is_bust
    assert "bust" in hv.label()


def test_blackjack_requires_two_cards():
    assert hand_from_ranks(["A", "K"]).is_blackjack
    assert not hand_from_ranks(["A", "5", "5"]).is_blackjack
    assert hand_from_ranks(["A", "5", "5"]).total == 21


def test_card_suit_is_irrelevant():
    assert Card("A", "\u2660") == Card("A", "\u2665")
    assert [c.value for c in make_cards(["2", "3", "4"])] == [2, 3, 4]
