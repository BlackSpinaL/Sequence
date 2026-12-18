"""Testes das regras. Rode com:  pytest -q"""
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game_logic import BOARD, CARD_CELLS, CORNERS, Game, build_deck  # noqa: E402


def test_board_layout():
    cells = [BOARD[r][c] for r in range(10) for c in range(10)]
    assert len(cells) == 100
    for corner in CORNERS:
        assert BOARD[corner[0]][corner[1]] is None
    counts = Counter(c for c in cells if c is not None)
    assert len(counts) == 48  # 52 cartas - 4 Valetes
    assert all(n == 2 for n in counts.values())
    assert not any(c[0] == "J" for c in counts)


def test_deck_has_104_cards():
    assert len(build_deck()) == 104


def test_initial_deal():
    g = Game(seed=1)
    assert len(g.hands[0]) == len(g.hands[1]) == 7
    assert len(g.deck) == 104 - 14


def test_two_eyed_jack_targets_any_free_non_corner():
    g = Game(seed=1)
    t = g.targets(("J", "♣"), 0)
    assert len(t) == 96 and not (t & CORNERS)


def test_one_eyed_cannot_remove_locked_chip():
    g = Game(seed=1)
    for c in range(1, 6):
        g.board[5][c] = 1
    g._update_sequences(1, (5, 3))
    g.board[7][7] = 1  # ficha solta
    t = g.targets(("J", "♠"), 0)
    assert t == {(7, 7)}


def test_sequence_with_corner_wild():
    g = Game(seed=1)
    for c in range(1, 5):
        g.board[0][c] = 0
    g._update_sequences(0, (0, 4))
    assert len(g.sequences[0]) == 1


def test_two_sequences_can_share_one_chip():
    g = Game(seed=1)
    for c in range(1, 6):
        g.board[5][c] = 0
    g._update_sequences(0, (5, 3))
    for r in range(6, 10):
        g.board[r][5] = 0
    g._update_sequences(0, (9, 5))
    assert len(g.sequences[0]) == 2


def test_six_in_a_row_is_one_sequence():
    g = Game(seed=1)
    for c in range(1, 6):
        g.board[5][c] = 0
    g._update_sequences(0, (5, 3))
    g.board[5][0] = 0
    g._update_sequences(0, (5, 0))
    assert len(g.sequences[0]) == 1


def test_dead_card_exchange_once_per_turn():
    g = Game(seed=1)
    card = g.hands[0][0]
    if card[0] == "J":
        card = ("5", "♠")
        g.hands[0][0] = card
    for r, c in CARD_CELLS[card]:
        g.board[r][c] = 1
    assert g.is_dead(card, 0)
    ok, _ = g.exchange_dead(0, 0)
    assert ok
    ok, _ = g.exchange_dead(0, 0)
    assert not ok


def test_cpu_vs_cpu_finishes():
    for seed in range(5):
        g = Game(vs_cpu=True, seed=seed)
        for _ in range(600):
            if g.winner is not None:
                break
            g.bot_move()
        assert g.winner is not None
