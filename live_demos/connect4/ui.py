"""Classic arcade Tkinter + Pillow interface for Connect 4."""

from __future__ import annotations

import time
import tkinter as tk
from enum import Enum

from PIL import Image, ImageDraw, ImageTk

from ai import choose_move
from engine import COLS, ROWS, Connect4Engine, Player

# Fixed layout geometry
WINDOW_W = 700
WINDOW_H = 770
CELL_SIZE = 84
BOARD_PAD = 16
TRAY_H = 88
BOARD_W = COLS * CELL_SIZE + 2 * BOARD_PAD
BOARD_H = ROWS * CELL_SIZE + 2 * BOARD_PAD
CANVAS_W = BOARD_W + 40
CANVAS_H = TRAY_H + BOARD_H + 16
BOARD_X = (CANVAS_W - BOARD_W) // 2
BOARD_Y = TRAY_H
GRID_LEFT = BOARD_X + BOARD_PAD
GRID_TOP = BOARD_Y + BOARD_PAD
HOLE_RADIUS = 33
DISC_RADIUS = 34

# Animation & AI pacing
GRAVITY_PX_S2 = 5200.0
BOUNCE_DAMPING = 0.24
MAX_BOUNCE_VY = -310.0
MIN_BOUNCE_VY = 85.0
FRAME_MS = 16
AI_DELAY_MS = 350
PULSE_MS = 420

# Classic arcade palette
BG_DARK = "#0f172a"
PANEL_BG = "#1e293b"
PANEL_BORDER = "#334155"
HOVER_SHAFT = "#1b2845"
TEXT_LIGHT = "#f8fafc"
TEXT_MUTED = "#94a3b8"
BTN_BG = "#2563eb"
BTN_HOVER = "#1d4ed8"
BTN_SEC_BG = "#334155"
BTN_SEC_HOVER = "#475569"
RED_HEX = "#e53935"
YELLOW_HEX = "#fdd835"


class GameMode(str, Enum):
    PVAI = "pvai"
    PVP = "pvp"


class ArcadeAssets:
    """Generates anti-aliased RGBA sprites in memory using Pillow."""

    def __init__(self) -> None:
        self.board_overlay = self._create_board_overlay()
        self.discs = {
            Player.RED: self._create_disc(
                base=(229, 57, 53),
                rim=(183, 28, 28),
                inner=(205, 42, 38),
                highlight=(244, 114, 110),
                alpha=255,
            ),
            Player.YELLOW: self._create_disc(
                base=(253, 216, 53),
                rim=(196, 152, 0),
                inner=(242, 192, 24),
                highlight=(255, 243, 140),
                alpha=255,
            ),
        }
        self.dim_discs = {
            Player.RED: self._create_disc(
                base=(229, 57, 53),
                rim=(183, 28, 28),
                inner=(205, 42, 38),
                highlight=(244, 114, 110),
                alpha=95,
            ),
            Player.YELLOW: self._create_disc(
                base=(253, 216, 53),
                rim=(196, 152, 0),
                inner=(242, 192, 24),
                highlight=(255, 243, 140),
                alpha=95,
            ),
        }
        self.ghosts = {
            Player.RED: self._create_ghost((229, 57, 53)),
            Player.YELLOW: self._create_ghost((253, 216, 53)),
        }
        self.win_rings = [
            self._create_win_ring(color=(255, 255, 255, 255), glow=(254, 240, 138, 175)),
            self._create_win_ring(color=(254, 240, 138, 215), glow=(255, 255, 255, 95)),
        ]

    @staticmethod
    def _create_board_overlay() -> ImageTk.PhotoImage:
        scale = 2
        w, h = BOARD_W * scale, BOARD_H * scale
        pad = BOARD_PAD * scale
        cell = CELL_SIZE * scale
        hole_r = HOLE_RADIUS * scale

        # Keep RGB royal blue across the whole layer so downsampling has no dark fringes.
        color_layer = Image.new("RGBA", (w, h), (29, 78, 216, 255))
        draw = ImageDraw.Draw(color_layer)

        # Subtle arcade bezel around outer border
        draw.rounded_rectangle(
            (0, 0, w - 1, h - 1),
            radius=18 * scale,
            fill=(29, 78, 216, 255),
            outline=(59, 130, 246, 255),
            width=3 * scale,
        )
        draw.rounded_rectangle(
            (3 * scale, 3 * scale, w - 3 * scale, h - 3 * scale),
            radius=15 * scale,
            outline=(23, 58, 168, 255),
            width=2 * scale,
        )

        # Recessed darker rim around each slot
        for row in range(ROWS):
            for col in range(COLS):
                cx = pad + col * cell + cell // 2
                cy = pad + row * cell + cell // 2
                rim_r = hole_r + 3 * scale
                draw.ellipse(
                    (cx - rim_r, cy - rim_r, cx + rim_r, cy + rim_r),
                    fill=(20, 54, 158, 255),
                )

        # Punch out rounded outer corners and 42 circular holes in the alpha mask
        alpha_mask = Image.new("L", (w, h), 0)
        mask_draw = ImageDraw.Draw(alpha_mask)
        mask_draw.rounded_rectangle((0, 0, w - 1, h - 1), radius=18 * scale, fill=255)

        for row in range(ROWS):
            for col in range(COLS):
                cx = pad + col * cell + cell // 2
                cy = pad + row * cell + cell // 2
                mask_draw.ellipse(
                    (cx - hole_r, cy - hole_r, cx + hole_r, cy + hole_r),
                    fill=0,
                )

        color_layer.putalpha(alpha_mask)
        final_img = color_layer.resize((BOARD_W, BOARD_H), Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(final_img)

    @staticmethod
    def _create_disc(
        base: tuple[int, int, int],
        rim: tuple[int, int, int],
        inner: tuple[int, int, int],
        highlight: tuple[int, int, int],
        alpha: int,
    ) -> ImageTk.PhotoImage:
        scale = 3
        size = CELL_SIZE * scale
        center = size // 2
        r = DISC_RADIUS * scale

        img = Image.new("RGBA", (size, size), (*rim, 255))
        draw = ImageDraw.Draw(img)

        # Outer disc body
        draw.ellipse((center - r, center - r, center + r, center + r), fill=(*rim, 255))
        r_body = r - 3 * scale
        draw.ellipse(
            (center - r_body, center - r_body, center + r_body, center + r_body),
            fill=(*base, 255),
        )

        # Classic molded inner ring
        r_ring = int(r * 0.72)
        draw.ellipse(
            (center - r_ring, center - r_ring, center + r_ring, center + r_ring),
            outline=(*highlight, 255),
            width=2 * scale,
        )
        r_inner = int(r * 0.66)
        draw.ellipse(
            (center - r_inner, center - r_inner, center + r_inner, center + r_inner),
            fill=(*inner, 255),
            outline=(*rim, 255),
            width=1 * scale,
        )

        mask = Image.new("L", (size, size), 0)
        mask_draw = ImageDraw.Draw(mask)
        mask_draw.ellipse((center - r, center - r, center + r, center + r), fill=alpha)
        img.putalpha(mask)

        final_img = img.resize((CELL_SIZE, CELL_SIZE), Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(final_img)

    @staticmethod
    def _create_ghost(rgb: tuple[int, int, int]) -> ImageTk.PhotoImage:
        scale = 3
        size = CELL_SIZE * scale
        center = size // 2
        r = (HOLE_RADIUS - 2) * scale

        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse(
            (center - r, center - r, center + r, center + r),
            fill=(*rgb, 55),
            outline=(*rgb, 185),
            width=3 * scale,
        )

        final_img = img.resize((CELL_SIZE, CELL_SIZE), Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(final_img)

    @staticmethod
    def _create_win_ring(
        color: tuple[int, int, int, int],
        glow: tuple[int, int, int, int],
    ) -> ImageTk.PhotoImage:
        scale = 3
        size = CELL_SIZE * scale
        center = size // 2
        r_outer = (HOLE_RADIUS + 3) * scale
        r_main = (HOLE_RADIUS + 1) * scale

        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse(
            (center - r_outer, center - r_outer, center + r_outer, center + r_outer),
            outline=glow,
            width=5 * scale,
        )
        draw.ellipse(
            (center - r_main, center - r_main, center + r_main, center + r_main),
            outline=color,
            width=3 * scale,
        )

        final_img = img.resize((CELL_SIZE, CELL_SIZE), Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(final_img)


class Connect4App:
    """Main fixed-size Connect 4 desktop application."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Connect 4")
        self.root.configure(bg=BG_DARK)
        self.root.geometry(f"{WINDOW_W}x{WINDOW_H}")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.assets = ArcadeAssets()
        self.engine = Connect4Engine()

        self.mode: GameMode = GameMode.PVAI
        self.starting_player: Player = Player.RED
        self.scores: dict[str, int] = {"red": 0, "yellow": 0, "draws": 0}

        # Interactive state & animation handles
        self.input_locked: bool = False
        self.hovered_col: int | None = None
        self.piece_items: dict[tuple[int, int], int] = {}
        self.win_ring_items: list[int] = []
        self._pulse_frame: int = 0

        self._anim_after_id: str | None = None
        self._ai_after_id: str | None = None
        self._pulse_after_id: str | None = None

        # Container holding either the menu frame or the game frame
        self.container = tk.Frame(self.root, bg=BG_DARK)
        self.container.pack(fill="both", expand=True)

        self.menu_frame = self._build_menu_frame()
        self.game_frame = self._build_game_frame()

        self._show_menu()

    # ------------------------------------------------------------------
    # View Construction
    # ------------------------------------------------------------------

    def _build_menu_frame(self) -> tk.Frame:
        frame = tk.Frame(self.container, bg=BG_DARK)

        center = tk.Frame(frame, bg=BG_DARK)
        center.place(relx=0.5, rely=0.47, anchor="center")

        # Classic arcade disc emblem
        emblem = tk.Canvas(center, width=260, height=74, bg=BG_DARK, highlightthickness=0)
        emblem.pack(pady=(0, 12))
        emblem_colors = (RED_HEX, YELLOW_HEX, RED_HEX, YELLOW_HEX)
        for idx, color in enumerate(emblem_colors):
            x0 = 20 + idx * 58
            emblem.create_oval(x0, 12, x0 + 48, 60, fill=color, outline="#0b1120", width=3)

        tk.Label(
            center,
            text="CONNECT 4",
            font=("Segoe UI", 42, "bold"),
            fg=TEXT_LIGHT,
            bg=BG_DARK,
        ).pack()

        tk.Label(
            center,
            text="Classic 7×6 Arcade Edition",
            font=("Segoe UI", 13),
            fg=TEXT_MUTED,
            bg=BG_DARK,
        ).pack(pady=(2, 34))

        # Mode selection buttons
        self._make_menu_card(
            parent=center,
            title="Player vs. AI",
            subtitle="You play Red  •  AI plays Yellow",
            command=lambda: self._start_session(GameMode.PVAI),
        ).pack(fill="x", pady=8)

        self._make_menu_card(
            parent=center,
            title="Local 2-Player",
            subtitle="Player 1 (Red)  •  Player 2 (Yellow)",
            command=lambda: self._start_session(GameMode.PVP),
        ).pack(fill="x", pady=8)

        tk.Label(
            center,
            text="Click any column to drop a piece  •  Starting player alternates on rematch",
            font=("Segoe UI", 10),
            fg=TEXT_MUTED,
            bg=BG_DARK,
        ).pack(pady=(28, 0))

        return frame

    def _make_menu_card(
        self,
        parent: tk.Widget,
        title: str,
        subtitle: str,
        command,
    ) -> tk.Frame:
        card = tk.Frame(
            parent,
            bg=PANEL_BG,
            highlightbackground=PANEL_BORDER,
            highlightthickness=2,
            padx=28,
            pady=16,
            cursor="hand2",
        )
        title_lbl = tk.Label(
            card,
            text=title,
            font=("Segoe UI", 17, "bold"),
            fg=TEXT_LIGHT,
            bg=PANEL_BG,
            cursor="hand2",
        )
        title_lbl.pack()

        sub_lbl = tk.Label(
            card,
            text=subtitle,
            font=("Segoe UI", 11),
            fg=TEXT_MUTED,
            bg=PANEL_BG,
            cursor="hand2",
        )
        sub_lbl.pack(pady=(3, 0))

        def on_enter(_event):
            card.configure(bg="#26354d", highlightbackground="#3b82f6")
            title_lbl.configure(bg="#26354d")
            sub_lbl.configure(bg="#26354d")

        def on_leave(_event):
            card.configure(bg=PANEL_BG, highlightbackground=PANEL_BORDER)
            title_lbl.configure(bg=PANEL_BG)
            sub_lbl.configure(bg=PANEL_BG)

        def on_click(_event):
            command()

        for widget in (card, title_lbl, sub_lbl):
            widget.bind("<Enter>", on_enter)
            widget.bind("<Leave>", on_leave)
            widget.bind("<Button-1>", on_click)

        return card

    def _build_game_frame(self) -> tk.Frame:
        frame = tk.Frame(self.container, bg=BG_DARK)

        # --- Top Bar: Navigation, Live Scoreboard, Undo ---
        top_bar = tk.Frame(frame, bg=PANEL_BG, height=58, padx=16)
        top_bar.pack(fill="x")
        top_bar.pack_propagate(False)

        self.menu_btn = tk.Button(
            top_bar,
            text="← Menu",
            font=("Segoe UI", 10, "bold"),
            fg=TEXT_LIGHT,
            bg=BTN_SEC_BG,
            activebackground=BTN_SEC_HOVER,
            activeforeground=TEXT_LIGHT,
            relief="flat",
            padx=12,
            pady=6,
            cursor="hand2",
            command=self._show_menu,
        )
        self.menu_btn.pack(side="left", pady=10)

        # Scoreboard in center
        score_frame = tk.Frame(top_bar, bg=PANEL_BG)
        score_frame.place(relx=0.5, rely=0.5, anchor="center")

        self.red_score_lbl = tk.Label(
            score_frame,
            text="You: 0",
            font=("Segoe UI", 12, "bold"),
            fg=RED_HEX,
            bg=PANEL_BG,
        )
        self.red_score_lbl.pack(side="left", padx=10)

        self.draw_score_lbl = tk.Label(
            score_frame,
            text="Draws: 0",
            font=("Segoe UI", 11, "bold"),
            fg=TEXT_MUTED,
            bg=PANEL_BG,
        )
        self.draw_score_lbl.pack(side="left", padx=10)

        self.yellow_score_lbl = tk.Label(
            score_frame,
            text="AI: 0",
            font=("Segoe UI", 12, "bold"),
            fg=YELLOW_HEX,
            bg=PANEL_BG,
        )
        self.yellow_score_lbl.pack(side="left", padx=10)

        # Right-side action buttons
        self.undo_btn = tk.Button(
            top_bar,
            text="Undo",
            font=("Segoe UI", 10, "bold"),
            fg=TEXT_LIGHT,
            bg=BTN_SEC_BG,
            activebackground=BTN_SEC_HOVER,
            activeforeground=TEXT_LIGHT,
            disabledforeground="#64748b",
            relief="flat",
            padx=14,
            pady=6,
            cursor="hand2",
            command=self._on_undo,
        )
        self.undo_btn.pack(side="right", pady=10)

        # --- Status & Game-Over Banner (always visible, never covers board) ---
        self.banner_frame = tk.Frame(frame, bg=BG_DARK, height=52, padx=20)
        self.banner_frame.pack(fill="x", pady=(8, 0))
        self.banner_frame.pack_propagate(False)

        banner_inner = tk.Frame(self.banner_frame, bg=BG_DARK)
        banner_inner.pack(expand=True, fill="both")

        self.turn_indicator = tk.Canvas(
            banner_inner,
            width=20,
            height=20,
            bg=BG_DARK,
            highlightthickness=0,
        )
        self.turn_indicator.pack(side="left", padx=(6, 8))
        self.turn_dot_id = self.turn_indicator.create_oval(2, 2, 18, 18, fill=RED_HEX, outline="")

        self.status_lbl = tk.Label(
            banner_inner,
            text="",
            font=("Segoe UI", 14, "bold"),
            fg=TEXT_LIGHT,
            bg=BG_DARK,
        )
        self.status_lbl.pack(side="left")

        # End-of-game controls inside banner (shown only on game over)
        self.end_controls = tk.Frame(banner_inner, bg=BG_DARK)

        self.play_again_btn = tk.Button(
            self.end_controls,
            text="Play Again",
            font=("Segoe UI", 10, "bold"),
            fg=TEXT_LIGHT,
            bg=BTN_BG,
            activebackground=BTN_HOVER,
            activeforeground=TEXT_LIGHT,
            relief="flat",
            padx=14,
            pady=5,
            cursor="hand2",
            command=self._on_play_again,
        )
        self.play_again_btn.pack(side="left", padx=(0, 8))

        self.banner_menu_btn = tk.Button(
            self.end_controls,
            text="Menu",
            font=("Segoe UI", 10, "bold"),
            fg=TEXT_LIGHT,
            bg=BTN_SEC_BG,
            activebackground=BTN_SEC_HOVER,
            activeforeground=TEXT_LIGHT,
            relief="flat",
            padx=12,
            pady=5,
            cursor="hand2",
            command=self._show_menu,
        )
        self.banner_menu_btn.pack(side="left")

        # --- Interactive Game Canvas ---
        self.canvas = tk.Canvas(
            frame,
            width=CANVAS_W,
            height=CANVAS_H,
            bg=BG_DARK,
            highlightthickness=0,
        )
        self.canvas.pack(pady=(2, 6))

        # Persistent canvas layers (ordered bottom-to-top)
        self.col_highlight_id = self.canvas.create_rectangle(
            0, 0, 0, 0, fill=HOVER_SHAFT, outline="", state="hidden"
        )
        self.ghost_id = self.canvas.create_image(0, 0, state="hidden")
        self.hover_piece_id = self.canvas.create_image(0, 0, state="hidden")
        self.board_overlay_id = self.canvas.create_image(
            BOARD_X,
            BOARD_Y,
            anchor="nw",
            image=self.assets.board_overlay,
        )

        self.canvas.bind("<Motion>", self._on_mouse_move)
        self.canvas.bind("<Leave>", self._on_mouse_leave)
        self.canvas.bind("<Button-1>", self._on_canvas_click)

        return frame

    # ------------------------------------------------------------------
    # Navigation & Session Lifecycle
    # ------------------------------------------------------------------

    def _show_menu(self) -> None:
        self._cancel_timers()
        self.input_locked = False
        self.hovered_col = None
        self.game_frame.pack_forget()
        self.menu_frame.pack(fill="both", expand=True)

    def _start_session(self, mode: GameMode) -> None:
        self._cancel_timers()
        self.mode = mode
        self.starting_player = Player.RED
        self.scores = {"red": 0, "yellow": 0, "draws": 0}

        self.menu_frame.pack_forget()
        self.game_frame.pack(fill="both", expand=True)

        self._update_scoreboard()
        self._start_round(self.starting_player)

    def _on_play_again(self) -> None:
        self.starting_player = self.starting_player.opponent
        self._start_round(self.starting_player)

    def _start_round(self, starting_player: Player) -> None:
        self._cancel_timers()
        self.engine.reset(starting_player)
        self._clear_board_visuals()
        self.input_locked = False

        self._hide_end_banner()
        self._update_status()
        self._update_undo_button()

        if self._is_ai_turn():
            self._schedule_ai_turn()
        else:
            self._refresh_hover()

    def _clear_board_visuals(self) -> None:
        for item_id in self.piece_items.values():
            self.canvas.delete(item_id)
        self.piece_items.clear()

        for ring_id in self.win_ring_items:
            self.canvas.delete(ring_id)
        self.win_ring_items.clear()

        self._hide_hover_visuals()

    # ------------------------------------------------------------------
    # Player Names, Scoreboard & Banner Updates
    # ------------------------------------------------------------------

    def _player_name(self, player: Player) -> str:
        if self.mode == GameMode.PVAI:
            return "You" if player == Player.RED else "AI"
        return "Player 1" if player == Player.RED else "Player 2"

    def _is_ai_turn(self) -> bool:
        return (
            self.mode == GameMode.PVAI
            and not self.engine.game_over
            and self.engine.current_player == Player.YELLOW
        )

    def _update_scoreboard(self) -> None:
        red_label = "You (Red)" if self.mode == GameMode.PVAI else "P1 (Red)"
        yellow_label = "AI (Yellow)" if self.mode == GameMode.PVAI else "P2 (Yellow)"
        self.red_score_lbl.configure(text=f"{red_label}: {self.scores['red']}")
        self.draw_score_lbl.configure(text=f"Draws: {self.scores['draws']}")
        self.yellow_score_lbl.configure(text=f"{yellow_label}: {self.scores['yellow']}")

    def _set_banner_bg(self, color: str) -> None:
        self.banner_frame.configure(bg=color)
        for child in self.banner_frame.winfo_children():
            child.configure(bg=color)
            for grand in child.winfo_children():
                if isinstance(grand, (tk.Label, tk.Canvas, tk.Frame)):
                    grand.configure(bg=color)

    def _hide_end_banner(self) -> None:
        self.end_controls.pack_forget()
        self._set_banner_bg(BG_DARK)

    def _update_status(self) -> None:
        if self.engine.winner is not None:
            winner = self.engine.winner
            dot_color = RED_HEX if winner == Player.RED else YELLOW_HEX
            self.turn_indicator.itemconfigure(self.turn_dot_id, fill=dot_color)
            if self.mode == GameMode.PVAI:
                msg = "You Win!" if winner == Player.RED else "AI Wins!"
            else:
                msg = f"{self._player_name(winner)} ({winner.color_name}) Wins!"
            self.status_lbl.configure(text=msg, fg=TEXT_LIGHT)
            self._set_banner_bg("#1e293b")
            self.end_controls.pack(side="right")
            return

        if self.engine.is_draw:
            self.turn_indicator.itemconfigure(self.turn_dot_id, fill=TEXT_MUTED)
            self.status_lbl.configure(text="It's a Draw!", fg=TEXT_LIGHT)
            self._set_banner_bg("#1e293b")
            self.end_controls.pack(side="right")
            return

        current = self.engine.current_player
        dot_color = RED_HEX if current == Player.RED else YELLOW_HEX
        self.turn_indicator.itemconfigure(self.turn_dot_id, fill=dot_color)

        if self._is_ai_turn():
            msg = "AI is thinking..."
        elif self.mode == GameMode.PVAI:
            msg = "Your Turn (Red)"
        else:
            msg = f"{self._player_name(current)}'s Turn ({current.color_name})"
        self.status_lbl.configure(text=msg, fg=TEXT_LIGHT)

    def _can_undo(self) -> bool:
        if self.input_locked or self.engine.game_over:
            return False
        if self.mode == GameMode.PVAI:
            return self.engine.current_player == Player.RED and len(self.engine.history) >= 2
        return len(self.engine.history) >= 1

    def _update_undo_button(self) -> None:
        state = "normal" if self._can_undo() else "disabled"
        cursor = "hand2" if state == "normal" else "arrow"
        self.undo_btn.configure(state=state, cursor=cursor)

    # ------------------------------------------------------------------
    # Mouse Input & Hover Previews
    # ------------------------------------------------------------------

    @staticmethod
    def _col_center_x(col: int) -> float:
        return GRID_LEFT + col * CELL_SIZE + CELL_SIZE / 2

    @staticmethod
    def _row_center_y(row: int) -> float:
        return GRID_TOP + row * CELL_SIZE + CELL_SIZE / 2

    @staticmethod
    def _x_to_col(x: int, y: int) -> int | None:
        if not (BOARD_X <= x < BOARD_X + BOARD_W and 0 <= y < BOARD_Y + BOARD_H):
            return None
        raw = int((x - GRID_LEFT) // CELL_SIZE)
        return max(0, min(COLS - 1, raw))

    def _on_mouse_move(self, event: tk.Event) -> None:
        self.hovered_col = self._x_to_col(event.x, event.y)
        self._refresh_hover()

    def _on_mouse_leave(self, _event: tk.Event) -> None:
        self.hovered_col = None
        self._hide_hover_visuals()

    def _hide_hover_visuals(self) -> None:
        self.canvas.itemconfigure(self.col_highlight_id, state="hidden")
        self.canvas.itemconfigure(self.ghost_id, state="hidden")
        self.canvas.itemconfigure(self.hover_piece_id, state="hidden")

    def _refresh_hover(self) -> None:
        if (
            self.input_locked
            or self.engine.game_over
            or self._is_ai_turn()
            or self.hovered_col is None
        ):
            self._hide_hover_visuals()
            return

        col = self.hovered_col
        player = self.engine.current_player
        cx = self._col_center_x(col)
        tray_y = TRAY_H / 2
        landing_row = self.engine.get_landing_row(col)

        if landing_row is None:
            # Column is full: show subtle dimmed floating disc and no ghost slot
            self.canvas.itemconfigure(self.col_highlight_id, state="hidden")
            self.canvas.itemconfigure(self.ghost_id, state="hidden")
            self.canvas.coords(self.hover_piece_id, cx, tray_y)
            self.canvas.itemconfigure(
                self.hover_piece_id,
                image=self.assets.dim_discs[player],
                state="normal",
            )
            return

        # Subtle column shaft behind board overlay
        x0 = GRID_LEFT + col * CELL_SIZE + 4
        x1 = x0 + CELL_SIZE - 8
        self.canvas.coords(self.col_highlight_id, x0, 6, x1, BOARD_Y + BOARD_H - 6)
        self.canvas.itemconfigure(self.col_highlight_id, state="normal")
        self.canvas.tag_lower(self.col_highlight_id)

        # Floating disc above the column
        self.canvas.coords(self.hover_piece_id, cx, tray_y)
        self.canvas.itemconfigure(
            self.hover_piece_id,
            image=self.assets.discs[player],
            state="normal",
        )

        # Ghost preview in the exact landing slot (behind board frame)
        cy = self._row_center_y(landing_row)
        self.canvas.coords(self.ghost_id, cx, cy)
        self.canvas.itemconfigure(
            self.ghost_id,
            image=self.assets.ghosts[player],
            state="normal",
        )
        self.canvas.tag_lower(self.ghost_id, self.board_overlay_id)

    def _on_canvas_click(self, event: tk.Event) -> None:
        if self.input_locked or self.engine.game_over or self._is_ai_turn():
            return
        col = self._x_to_col(event.x, event.y)
        if col is None or not self.engine.is_valid_column(col):
            return
        self._begin_move(col)

    def _on_undo(self) -> None:
        if not self._can_undo():
            return
        steps = 2 if self.mode == GameMode.PVAI else 1
        undone_moves = self.engine.undo_moves(steps)
        for move in undone_moves:
            item_id = self.piece_items.pop((move.row, move.col), None)
            if item_id is not None:
                self.canvas.delete(item_id)

        self._update_status()
        self._update_undo_button()
        self._refresh_hover()

    # ------------------------------------------------------------------
    # Move Execution, Gravity-Bounce Drop Animation & AI Turn
    # ------------------------------------------------------------------

    def _begin_move(self, col: int) -> None:
        player = self.engine.current_player
        target_row = self.engine.get_landing_row(col)
        if target_row is None:
            return

        self.input_locked = True
        self._hide_hover_visuals()
        self._update_undo_button()

        # Create the falling disc behind the royal blue arcade frame
        cx = self._col_center_x(col)
        start_y = TRAY_H / 2
        target_y = self._row_center_y(target_row)

        disc_id = self.canvas.create_image(cx, start_y, image=self.assets.discs[player])
        self.canvas.tag_lower(disc_id, self.board_overlay_id)

        self._animate_drop(
            disc_id=disc_id,
            col=col,
            target_row=target_row,
            cx=cx,
            y=start_y,
            target_y=target_y,
            vy=0.0,
            bounces=0,
            last_time=time.perf_counter(),
        )

    def _animate_drop(
        self,
        disc_id: int,
        col: int,
        target_row: int,
        cx: float,
        y: float,
        target_y: float,
        vy: float,
        bounces: int,
        last_time: float,
    ) -> None:
        now = time.perf_counter()
        dt = min(now - last_time, 0.04)

        vy += GRAVITY_PX_S2 * dt
        y += vy * dt

        if y >= target_y:
            y = target_y
            rebound_vy = max(MAX_BOUNCE_VY, -vy * BOUNCE_DAMPING)
            if bounces < 2 and abs(rebound_vy) >= MIN_BOUNCE_VY:
                vy = rebound_vy
                bounces += 1
            else:
                self.canvas.coords(disc_id, cx, target_y)
                self._anim_after_id = None
                self._finish_move(disc_id, col)
                return

        self.canvas.coords(disc_id, cx, y)
        self._anim_after_id = self.root.after(
            FRAME_MS,
            lambda: self._animate_drop(
                disc_id, col, target_row, cx, y, target_y, vy, bounces, now
            ),
        )

    def _finish_move(self, disc_id: int, col: int) -> None:
        move = self.engine.drop_piece(col)
        self.piece_items[(move.row, move.col)] = disc_id

        if self.engine.game_over:
            if self.engine.winner == Player.RED:
                self.scores["red"] += 1
            elif self.engine.winner == Player.YELLOW:
                self.scores["yellow"] += 1
            else:
                self.scores["draws"] += 1

            self._update_scoreboard()
            self._update_status()
            self.input_locked = False
            self._update_undo_button()

            if self.engine.winning_cells:
                self._show_winning_rings()
            return

        self._update_status()

        if self._is_ai_turn():
            self._schedule_ai_turn()
        else:
            self.input_locked = False
            self._update_undo_button()
            self._refresh_hover()

    def _schedule_ai_turn(self) -> None:
        self.input_locked = True
        self._hide_hover_visuals()
        self._update_status()
        self._update_undo_button()
        self._ai_after_id = self.root.after(AI_DELAY_MS, self._execute_ai_turn)

    def _execute_ai_turn(self) -> None:
        self._ai_after_id = None
        if not self._is_ai_turn():
            return
        col = choose_move(self.engine, ai_player=Player.YELLOW)
        self._begin_move(col)

    # ------------------------------------------------------------------
    # Winning Ring Highlight Pulse & Cleanup
    # ------------------------------------------------------------------

    def _show_winning_rings(self) -> None:
        self._pulse_frame = 0
        for row, col in self.engine.winning_cells:
            cx = self._col_center_x(col)
            cy = self._row_center_y(row)
            ring_id = self.canvas.create_image(cx, cy, image=self.assets.win_rings[0])
            self.canvas.tag_raise(ring_id, self.board_overlay_id)
            self.win_ring_items.append(ring_id)

        self._pulse_after_id = self.root.after(PULSE_MS, self._pulse_winning_rings)

    def _pulse_winning_rings(self) -> None:
        if not self.win_ring_items:
            self._pulse_after_id = None
            return
        self._pulse_frame = 1 - self._pulse_frame
        img = self.assets.win_rings[self._pulse_frame]
        for ring_id in self.win_ring_items:
            self.canvas.itemconfigure(ring_id, image=img)
        self._pulse_after_id = self.root.after(PULSE_MS, self._pulse_winning_rings)

    def _cancel_timers(self) -> None:
        for attr in ("_anim_after_id", "_ai_after_id", "_pulse_after_id"):
            after_id = getattr(self, attr)
            if after_id is not None:
                try:
                    self.root.after_cancel(after_id)
                except tk.TclError:
                    pass
                setattr(self, attr, None)

    def _on_close(self) -> None:
        self._cancel_timers()
        self.root.destroy()