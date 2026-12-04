"""Rule-based AI opponent for Connect 4."""

from __future__ import annotations

import random

from engine import Connect4Engine, Player

# Higher weights favor central columns when no tactical move is forced.
COLUMN_WEIGHTS = (1, 2, 3, 5, 3, 2, 1)


def choose_move(engine: Connect4Engine, ai_player: Player = Player.YELLOW) -> int:
    """
    Pick a column using rule-based priorities:
    1. Take an immediate winning move.
    2. Block the opponent's immediate winning move.
    3. Avoid moves that hand the opponent a winning slot directly above.
    4. Otherwise choose randomly with a slight center-column bias.
    """
    valid_cols = engine.get_valid_columns()
    if not valid_cols:
        raise ValueError("No valid columns available for AI move.")

    opponent = ai_player.opponent

    # 1. Immediate win
    winning_cols = [col for col in valid_cols if engine.would_win(col, ai_player)]
    if winning_cols:
        return _weighted_choice(winning_cols)

    # 2. Block opponent's immediate win
    blocking_cols = [col for col in valid_cols if engine.would_win(col, opponent)]
    if blocking_cols:
        return _weighted_choice(blocking_cols)

    # 3. Avoid giving the opponent an immediate winning spot directly above
    safe_cols: list[int] = []
    for col in valid_cols:
        sim = engine.clone()
        sim.drop_piece(col)
        if not sim.is_valid_column(col) or not sim.would_win(col, opponent):
            safe_cols.append(col)

    candidates = safe_cols if safe_cols else valid_cols

    # 4. Random choice with slight center bias
    return _weighted_choice(candidates)


def _weighted_choice(columns: list[int]) -> int:
    weights = [COLUMN_WEIGHTS[col] for col in columns]
    return random.choices(columns, weights=weights, k=1)[0]