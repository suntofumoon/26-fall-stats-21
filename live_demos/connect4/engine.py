"""Core Connect 4 game rules, board state, move history, and win detection."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

ROWS = 6
COLS = 7
WIN_LENGTH = 4


class Player(IntEnum):
    EMPTY = 0
    RED = 1
    YELLOW = 2

    @property
    def opponent(self) -> Player:
        if self == Player.RED:
            return Player.YELLOW
        if self == Player.YELLOW:
            return Player.RED
        raise ValueError("EMPTY has no opponent.")

    @property
    def color_name(self) -> str:
        if self == Player.RED:
            return "Red"
        if self == Player.YELLOW:
            return "Yellow"
        return "Empty"


@dataclass(frozen=True)
class Move:
    row: int
    col: int
    player: Player


class Connect4Engine:
    """Manages classic 7x6 Connect 4 state independent of any UI."""

    def __init__(self, starting_player: Player = Player.RED) -> None:
        self.board: list[list[Player]] = []
        self.current_player: Player = starting_player
        self.history: list[Move] = []
        self.winner: Player | None = None
        self.winning_cells: list[tuple[int, int]] = []
        self.is_draw: bool = False
        self.reset(starting_player)

    @property
    def game_over(self) -> bool:
        return self.winner is not None or self.is_draw

    def reset(self, starting_player: Player = Player.RED) -> None:
        self.board = [[Player.EMPTY for _ in range(COLS)] for _ in range(ROWS)]
        self.current_player = starting_player
        self.history.clear()
        self.winner = None
        self.winning_cells = []
        self.is_draw = False

    def clone(self) -> Connect4Engine:
        copy = Connect4Engine(self.current_player)
        copy.board = [row[:] for row in self.board]
        copy.history = self.history[:]
        copy.winner = self.winner
        copy.winning_cells = self.winning_cells[:]
        copy.is_draw = self.is_draw
        return copy

    def is_valid_column(self, col: int) -> bool:
        return 0 <= col < COLS and self.board[0][col] == Player.EMPTY

    def get_valid_columns(self) -> list[int]:
        return [col for col in range(COLS) if self.is_valid_column(col)]

    def get_landing_row(self, col: int) -> int | None:
        if not self.is_valid_column(col):
            return None
        for row in range(ROWS - 1, -1, -1):
            if self.board[row][col] == Player.EMPTY:
                return row
        return None

    def drop_piece(self, col: int) -> Move:
        if self.game_over:
            raise ValueError("Cannot drop a piece after the game has ended.")
        row = self.get_landing_row(col)
        if row is None:
            raise ValueError(f"Column {col} is full or out of bounds.")

        player = self.current_player
        self.board[row][col] = player
        move = Move(row=row, col=col, player=player)
        self.history.append(move)

        winning_cells = self._find_winning_cells(row, col, player)
        if winning_cells:
            self.winner = player
            self.winning_cells = winning_cells
        elif len(self.history) == ROWS * COLS:
            self.is_draw = True
        else:
            self.current_player = player.opponent

        return move

    def undo_moves(self, count: int = 1) -> list[Move]:
        """Undo the last `count` moves. Locked once the game is over."""
        if self.game_over:
            raise ValueError("Cannot undo moves after the game has ended.")
        if count < 1 or count > len(self.history):
            raise ValueError(f"Cannot undo {count} move(s) with {len(self.history)} in history.")

        undone: list[Move] = []
        for _ in range(count):
            move = self.history.pop()
            self.board[move.row][move.col] = Player.EMPTY
            undone.append(move)

        self.current_player = undone[-1].player
        return undone

    def would_win(self, col: int, player: Player) -> bool:
        """Non-mutating check for whether `player` wins immediately by playing `col`."""
        row = self.get_landing_row(col)
        if row is None:
            return False
        return bool(self._find_winning_cells(row, col, player, hypothetical=True))

    def _find_winning_cells(
        self,
        row: int,
        col: int,
        player: Player,
        *,
        hypothetical: bool = False,
    ) -> list[tuple[int, int]]:
        directions = ((0, 1), (1, 0), (1, 1), (-1, 1))
        winning: list[tuple[int, int]] = []
        seen: set[tuple[int, int]] = set()

        for dr, dc in directions:
            line: list[tuple[int, int]] = [(row, col)]

            for sign in (-1, 1):
                r, c = row + dr * sign, col + dc * sign
                while 0 <= r < ROWS and 0 <= c < COLS and self.board[r][c] == player:
                    line.append((r, c))
                    r += dr * sign
                    c += dc * sign

            if len(line) >= WIN_LENGTH:
                for cell in line:
                    if cell not in seen:
                        seen.add(cell)
                        winning.append(cell)
                if hypothetical:
                    return winning

        return winning