"""
Pawn Race Chess Lite
====================
A two-player (plus optional AI) pawn-only chess variant.
First player to reach the opposite back rank wins.

Run:  python main.py
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
import random
import time
from dataclasses import dataclass, field
from typing import Optional
import unittest

# ─────────────────────────────────────────────
#  CONSTANTS
# ─────────────────────────────────────────────

LIGHT_SQ   = "#F0D9B5"
DARK_SQ    = "#B58863"
HIGHLIGHT  = "#AAD450"      # selected square
LAST_MOVE  = "#CDD16E"      # last-move tint (origin / destination)
LEGAL_DOT  = "#4CAF50"      # green dot – normal move
CAPTURE_RING = "#E53935"    # red ring  – capture move
WHITE_PAWN = "#FFFFFF"
BLACK_PAWN = "#1A1A1A"
PAWN_OUTLINE = "#333333"
TURN_WHITE_BG = "#F5F5F5"
TURN_BLACK_BG = "#2B2B2B"
TURN_WHITE_FG = "#1A1A1A"
TURN_BLACK_FG = "#FFFFFF"

SQ_SIZE_6  = 90             # square size for 6×6 board
SQ_SIZE_8  = 72             # square size for 8×8 board
ANIM_MS    = 150            # slide animation duration (ms)
ANIM_STEPS = 12             # animation frame count
FLASH_MS   = 180            # capture-flash duration
AI_DELAY   = 420            # ms before AI plays
AI_HARD_DEPTH = 4

WHITE = "W"
BLACK = "B"
EMPTY = "."


# ─────────────────────────────────────────────
#  MOVE DATACLASS
# ─────────────────────────────────────────────

@dataclass
class Move:
    """Represents a single pawn move."""
    fr: int                        # from row
    fc: int                        # from col
    tr: int                        # to row
    tc: int                        # to col
    capture: bool = False          # is this a capture?
    captured_piece: str = EMPTY    # piece captured (for undo)
    is_double: bool = False        # double-step pawn push
    wins: bool = False             # move ends the game

    def algebraic(self, size: int) -> str:
        """Return move in algebraic style, e.g. c2-c3 or d3xe4."""
        cols = "abcdefgh"
        rows_w = [str(i) for i in range(1, size + 1)]  # rank labels (1=bottom)
        # row 0 is top (rank size), row size-1 is bottom (rank 1)
        fr_label = rows_w[size - 1 - self.fr]
        tr_label = rows_w[size - 1 - self.tr]
        sep = "x" if self.capture else "-"
        return f"{cols[self.fc]}{fr_label}{sep}{cols[self.tc]}{tr_label}"


# ─────────────────────────────────────────────
#  BOARD – game state and rules
# ─────────────────────────────────────────────

class Board:
    """
    Encapsulates board state and all game rules.
    Independent of Tkinter.
    """

    def __init__(self, size: int = 6, double_step: bool = True) -> None:
        self.size = size
        self.double_step = double_step
        self.grid: list[list[str]] = [[EMPTY] * size for _ in range(size)]
        self.turn: str = WHITE
        self.history: list[tuple[list[list[str]], str, Optional[Move]]] = []
        self.last_move: Optional[Move] = None
        self._setup()

    # ── setup ──────────────────────────────────

    def _setup(self) -> None:
        """Place pawns in starting positions."""
        s = self.size
        # Black pawns on row 1 (second from top)
        for c in range(s):
            self.grid[1][c] = BLACK
        # White pawns on row s-2 (second from bottom)
        for c in range(s):
            self.grid[s - 2][c] = WHITE

    # ── state helpers ──────────────────────────

    def copy_grid(self) -> list[list[str]]:
        return [row[:] for row in self.grid]

    def pieces(self, colour: str) -> list[tuple[int, int]]:
        """Return all (row, col) positions for *colour*."""
        return [
            (r, c)
            for r in range(self.size)
            for c in range(self.size)
            if self.grid[r][c] == colour
        ]

    # ── move generation ───────────────────────

    def legal_moves_for(self, colour: str) -> list[Move]:
        """Return all legal moves for *colour*."""
        moves: list[Move] = []
        direction = -1 if colour == WHITE else 1   # White moves up (decreasing row)
        start_row = self.size - 2 if colour == WHITE else 1

        for r, c in self.pieces(colour):
            # --- forward one ---
            nr = r + direction
            if 0 <= nr < self.size and self.grid[nr][c] == EMPTY:
                moves.append(Move(r, c, nr, c))
                # --- double step from start ---
                if self.double_step and r == start_row:
                    nr2 = nr + direction
                    if 0 <= nr2 < self.size and self.grid[nr2][c] == EMPTY:
                        moves.append(Move(r, c, nr2, c, is_double=True))

            # --- diagonal captures ---
            for dc in (-1, 1):
                nc = c + dc
                nr2 = r + direction
                if 0 <= nr2 < self.size and 0 <= nc < self.size:
                    if self.grid[nr2][nc] not in (EMPTY, colour):
                        moves.append(
                            Move(r, c, nr2, nc,
                                 capture=True,
                                 captured_piece=self.grid[nr2][nc])
                        )
        return moves

    def legal_moves_from(self, r: int, c: int) -> list[Move]:
        """All legal moves from a specific square."""
        colour = self.grid[r][c]
        if colour == EMPTY:
            return []
        return [m for m in self.legal_moves_for(colour) if m.fr == r and m.fc == c]

    # ── apply / undo ──────────────────────────

    def apply_move(self, move: Move) -> None:
        """Apply move; push undo snapshot onto history."""
        self.history.append((self.copy_grid(), self.turn, self.last_move))
        # execute
        self.grid[move.tr][move.tc] = self.grid[move.fr][move.fc]
        self.grid[move.fr][move.fc] = EMPTY
        self.last_move = move
        self.turn = BLACK if self.turn == WHITE else WHITE

    def undo_move(self) -> Optional[Move]:
        """Pop one ply from history. Returns the undone move or None."""
        if not self.history:
            return None
        grid_snap, turn_snap, last_snap = self.history.pop()
        undone = self.last_move
        self.grid = grid_snap
        self.turn = turn_snap
        self.last_move = last_snap
        return undone

    # ── win detection ─────────────────────────

    def check_win(self) -> Optional[tuple[str, str]]:
        """
        Return (winner_colour, reason) or None.
        Called AFTER a move is applied (so turn has already flipped).
        We check the *last mover* (opposite of current turn).
        """
        last_mover = BLACK if self.turn == WHITE else WHITE
        opponent   = self.turn            # the side about to move

        # 1. Reached back rank
        back_rank = 0 if last_mover == WHITE else self.size - 1
        direction = -1 if last_mover == WHITE else 1
        for c in range(self.size):
            if self.grid[back_rank][c] == last_mover:
                return (last_mover, "reached the back rank")

        # 2. Captured all opponent pawns
        if not self.pieces(opponent):
            return (last_mover, "captured all pawns")

        # 3. Opponent has no legal move
        if not self.legal_moves_for(opponent):
            return (last_mover, "opponent has no legal move")

        return None

    # ── evaluation (for AI) ───────────────────

    def evaluate(self, colour: str) -> float:
        """
        Heuristic score from *colour*'s perspective.
        Higher is better.
        """
        opponent = BLACK if colour == WHITE else WHITE
        score = 0.0

        # Pawn count advantage
        mine   = self.pieces(colour)
        theirs = self.pieces(opponent)
        score += 3.0 * (len(mine) - len(theirs))

        # Advancement bonus
        for r, c in mine:
            adv = (self.size - 1 - r) if colour == WHITE else r
            score += adv * 0.4
        for r, c in theirs:
            adv = (self.size - 1 - r) if opponent == WHITE else r
            score -= adv * 0.4

        # Mobility
        score += 0.1 * len(self.legal_moves_for(colour))
        score -= 0.1 * len(self.legal_moves_for(opponent))

        return score


# ─────────────────────────────────────────────
#  AI
# ─────────────────────────────────────────────

class AI:
    """
    AI move selector.
    mode='easy'  → random legal move, preferring captures
    mode='hard'  → minimax with alpha-beta pruning at depth 4
    """

    def __init__(self, colour: str = BLACK, mode: str = "easy") -> None:
        self.colour   = colour
        self.mode     = mode

    def choose_move(self, board: Board) -> Optional[Move]:
        if self.mode == "easy":
            return self._easy(board)
        return self._hard(board)

    # ── easy ──────────────────────────────────

    def _easy(self, board: Board) -> Optional[Move]:
        moves = board.legal_moves_for(self.colour)
        if not moves:
            return None
        captures = [m for m in moves if m.capture]
        pool = captures if captures else moves
        return random.choice(pool)

    # ── hard – minimax ────────────────────────

    def _hard(self, board: Board) -> Optional[Move]:
        moves = board.legal_moves_for(self.colour)
        if not moves:
            return None
        best_score = float("-inf")
        best_move  = moves[0]
        alpha, beta = float("-inf"), float("inf")
        for move in moves:
            board.apply_move(move)
            score = self._minimax(board, AI_HARD_DEPTH - 1, alpha, beta, False)
            board.undo_move()
            if score > best_score:
                best_score = score
                best_move  = move
            alpha = max(alpha, best_score)
        return best_move

    def _minimax(self, board: Board, depth: int, alpha: float, beta: float,
                 maximizing: bool) -> float:
        # Terminal / leaf
        result = board.check_win()
        if result is not None:
            winner, _ = result
            return 1000.0 if winner == self.colour else -1000.0
        if depth == 0:
            return board.evaluate(self.colour)

        current = self.colour if maximizing else (BLACK if self.colour == WHITE else WHITE)
        moves = board.legal_moves_for(current)
        if not moves:
            return board.evaluate(self.colour)

        if maximizing:
            value = float("-inf")
            for move in moves:
                board.apply_move(move)
                value = max(value, self._minimax(board, depth - 1, alpha, beta, False))
                board.undo_move()
                alpha = max(alpha, value)
                if alpha >= beta:
                    break
            return value
        else:
            value = float("inf")
            for move in moves:
                board.apply_move(move)
                value = min(value, self._minimax(board, depth - 1, alpha, beta, True))
                board.undo_move()
                beta = min(beta, value)
                if beta <= alpha:
                    break
            return value


# ─────────────────────────────────────────────
#  BOARD VIEW (Canvas)
# ─────────────────────────────────────────────

class BoardView(tk.Canvas):
    """
    Renders the board on a tk.Canvas.
    Handles click events, animations, and visual feedback.
    """

    def __init__(self, parent: tk.Widget, app: "App") -> None:
        self.app   = app
        self.sq    = SQ_SIZE_6
        board_px   = self.sq * 6
        super().__init__(parent, width=board_px, height=board_px,
                         bg=LIGHT_SQ, highlightthickness=0)
        self.bind("<Button-1>", self._on_click)
        self._selected:  Optional[tuple[int, int]] = None
        self._legal_mvs: list[Move]                = []
        self._anim_id:   Optional[str]             = None
        self._animating  = False

    # ── resize canvas when board size changes ─

    def resize(self, size: int) -> None:
        self.sq = SQ_SIZE_6 if size == 6 else SQ_SIZE_8
        px = self.sq * size
        self.config(width=px, height=px)
        self.deselect()
        self.redraw()

    # ── full redraw ───────────────────────────

    def redraw(self) -> None:
        self.delete("all")
        self._draw_squares()
        self._draw_labels()
        self._draw_last_move()
        self._draw_legal_hints()
        self._draw_all_pawns()

    def _draw_squares(self) -> None:
        s = self.app.board.size
        for r in range(s):
            for c in range(s):
                color = LIGHT_SQ if (r + c) % 2 == 0 else DARK_SQ
                x1, y1 = c * self.sq, r * self.sq
                x2, y2 = x1 + self.sq, y1 + self.sq
                self.create_rectangle(x1, y1, x2, y2, fill=color, outline="", tags="sq")
                # highlight selected square
                if self._selected and self._selected == (r, c):
                    self.create_rectangle(x1, y1, x2, y2,
                                          fill=HIGHLIGHT, outline="", tags="sel")

    def _draw_labels(self) -> None:
        s   = self.app.board.size
        sq  = self.sq
        cols = "abcdefgh"
        font = ("Segoe UI", max(8, sq // 10), "bold")
        for c in range(s):
            lbl = cols[c]
            # bottom label
            self.create_text(c * sq + sq // 2, s * sq - 4,
                             text=lbl, anchor="s", font=font,
                             fill="#666666", tags="lbl")
        for r in range(s):
            rank = str(s - r)
            self.create_text(3, r * sq + sq // 2,
                             text=rank, anchor="w", font=font,
                             fill="#666666", tags="lbl")

    def _draw_last_move(self) -> None:
        lm = self.app.board.last_move
        if lm is None:
            return
        sq = self.sq
        for r, c in [(lm.fr, lm.fc), (lm.tr, lm.tc)]:
            x1, y1 = c * sq, r * sq
            self.create_rectangle(x1, y1, x1 + sq, y1 + sq,
                                  fill=LAST_MOVE, outline="", tags="last")

    def _draw_legal_hints(self) -> None:
        sq = self.sq
        for move in self._legal_mvs:
            r, c = move.tr, move.tc
            cx = c * sq + sq // 2
            cy = r * sq + sq // 2
            if move.capture:
                # red ring
                pad = sq // 6
                self.create_oval(c * sq + pad, r * sq + pad,
                                 c * sq + sq - pad, r * sq + sq - pad,
                                 outline=CAPTURE_RING, width=3, tags="hint")
            else:
                # green dot
                r2 = sq // 8
                self.create_oval(cx - r2, cy - r2, cx + r2, cy + r2,
                                 fill=LEGAL_DOT, outline="", tags="hint")

    def _draw_all_pawns(self) -> None:
        b = self.app.board
        for r in range(b.size):
            for c in range(b.size):
                piece = b.grid[r][c]
                if piece != EMPTY:
                    self._draw_pawn(r, c, piece)

    # ── pawn drawing ──────────────────────────

    def _draw_pawn(self, r: int, c: int, colour: str,
                   offset_x: float = 0, offset_y: float = 0) -> None:
        sq  = self.sq
        x0  = c * sq + sq // 2 + offset_x
        y0  = r * sq + sq // 2 + offset_y
        fill    = WHITE_PAWN if colour == WHITE else BLACK_PAWN
        outline = PAWN_OUTLINE

        # base (rectangle)
        bw = sq * 0.38
        bh = sq * 0.13
        self.create_rectangle(x0 - bw, y0 + sq * 0.27,
                              x0 + bw, y0 + sq * 0.40,
                              fill=fill, outline=outline, width=1, tags="pawn")
        # body (oval)
        ow = sq * 0.20
        oh = sq * 0.22
        self.create_oval(x0 - ow, y0 - sq * 0.05,
                         x0 + ow, y0 + sq * 0.28,
                         fill=fill, outline=outline, width=1, tags="pawn")
        # head (circle)
        hr = sq * 0.15
        self.create_oval(x0 - hr, y0 - sq * 0.32,
                         x0 + hr, y0 - sq * 0.04,
                         fill=fill, outline=outline, width=1, tags="pawn")

    # ── click handling ────────────────────────

    def _on_click(self, event: tk.Event) -> None:
        if self._animating or self.app.game_over:
            return
        b   = self.app.board
        sq  = self.sq
        r   = event.y // sq
        c   = event.x // sq
        if not (0 <= r < b.size and 0 <= c < b.size):
            return

        # Is this a legal destination?
        if self._selected is not None:
            for move in self._legal_mvs:
                if move.tr == r and move.tc == c:
                    self.app.execute_move(move)
                    return
            # Clicked elsewhere: deselect or re-select own pawn
            if b.grid[r][c] == b.turn:
                self._select(r, c)
            else:
                self.deselect()
        else:
            if b.grid[r][c] == b.turn:
                self._select(r, c)

    def _select(self, r: int, c: int) -> None:
        self._selected  = (r, c)
        self._legal_mvs = self.app.board.legal_moves_from(r, c)
        self.redraw()

    def deselect(self) -> None:
        self._selected  = None
        self._legal_mvs = []
        self.redraw()

    # ── slide animation ───────────────────────

    def animate_move(self, move: Move, callback) -> None:
        """Animate pawn sliding from (fr, fc) to (tr, tc), then call callback."""
        if self._animating:
            callback()
            return
        self._animating = True
        sq   = self.sq
        colour = self.app.board.grid[move.tr][move.tc]
        # board already applied; temporarily redraw without destination pawn
        # so we can overlay an animated copy
        steps = ANIM_STEPS
        dx = (move.tc - move.fc) * sq / steps
        dy = (move.tr - move.fr) * sq / steps

        def step(i: int, ox: float, oy: float) -> None:
            self.redraw()
            # ghost at animated position
            self._draw_pawn(move.fr, move.fc, colour, ox, oy)
            if i < steps:
                self.after(ANIM_MS // steps, lambda: step(i + 1, ox + dx, oy + dy))
            else:
                self._animating = False
                self.redraw()
                callback()

        # hide destination pawn during animation (draw origin pawn at start)
        step(1, dx, dy)

    def flash_capture(self, r: int, c: int, callback) -> None:
        """Flash a square orange to indicate capture, then call callback."""
        sq   = self.sq
        x1, y1 = c * sq, r * sq
        rect = self.create_rectangle(x1, y1, x1 + sq, y1 + sq,
                                     fill="#FF6600", outline="", tags="flash")
        self.after(FLASH_MS, lambda: (self.delete(rect), callback()))


# ─────────────────────────────────────────────
#  SIDE PANEL
# ─────────────────────────────────────────────

class SidePanel(tk.Frame):
    """Controls and move-list panel displayed beside the board."""

    def __init__(self, parent: tk.Widget, app: "App") -> None:
        super().__init__(parent, bg="#2B2B2B", width=220)
        self.app = app
        self.pack_propagate(False)
        self._build()

    def _build(self) -> None:
        # Title
        tk.Label(self, text="Pawn Race", font=("Segoe UI", 16, "bold"),
                 bg="#2B2B2B", fg="#F0D9B5").pack(pady=(14, 2))
        tk.Label(self, text="Chess Lite", font=("Segoe UI", 11),
                 bg="#2B2B2B", fg="#B58863").pack(pady=(0, 10))

        # Turn indicator
        self.turn_frame = tk.Frame(self, bg="#2B2B2B")
        self.turn_frame.pack(fill="x", padx=10, pady=(0, 10))
        self.turn_canvas = tk.Canvas(self.turn_frame, width=28, height=28,
                                     bg="#2B2B2B", highlightthickness=0)
        self.turn_canvas.pack(side="left", padx=(4, 6))
        self.turn_label = tk.Label(self.turn_frame, text="White to move",
                                   font=("Segoe UI", 10, "bold"),
                                   bg="#2B2B2B", fg="#FFFFFF")
        self.turn_label.pack(side="left")

        # Captured counters
        cap_frame = tk.Frame(self, bg="#2B2B2B")
        cap_frame.pack(fill="x", padx=10, pady=(0, 6))
        tk.Label(cap_frame, text="Captured:", font=("Segoe UI", 9),
                 bg="#2B2B2B", fg="#AAAAAA").pack(side="left")
        self.cap_white = tk.Label(cap_frame, text="⬜ ×0",
                                  font=("Segoe UI", 9), bg="#2B2B2B", fg="#DDDDDD")
        self.cap_white.pack(side="left", padx=4)
        self.cap_black = tk.Label(cap_frame, text="⬛ ×0",
                                  font=("Segoe UI", 9), bg="#2B2B2B", fg="#DDDDDD")
        self.cap_black.pack(side="left")

        # Separator
        tk.Frame(self, bg="#555555", height=1).pack(fill="x", padx=8, pady=4)

        # Move list
        tk.Label(self, text="Moves", font=("Segoe UI", 9, "bold"),
                 bg="#2B2B2B", fg="#AAAAAA").pack(anchor="w", padx=10)
        list_frame = tk.Frame(self, bg="#1E1E1E")
        list_frame.pack(fill="both", expand=True, padx=8, pady=4)
        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side="right", fill="y")
        self.move_list = tk.Listbox(
            list_frame, yscrollcommand=scrollbar.set,
            bg="#1E1E1E", fg="#CCCCCC", font=("Courier New", 9),
            selectbackground="#3A3A3A", activestyle="none",
            relief="flat", bd=0, highlightthickness=0
        )
        self.move_list.pack(fill="both", expand=True)
        scrollbar.config(command=self.move_list.yview)

        # Separator
        tk.Frame(self, bg="#555555", height=1).pack(fill="x", padx=8, pady=4)

        # Buttons
        btn_cfg = dict(bg="#3A3A3A", fg="#EEEEEE",
                       font=("Segoe UI", 9), relief="flat",
                       activebackground="#505050", activeforeground="#FFFFFF",
                       cursor="hand2", pady=5)
        tk.Button(self, text="New Game",
                  command=self.app.new_game, **btn_cfg).pack(fill="x", padx=10, pady=2)
        tk.Button(self, text="Undo Move",
                  command=self.app.undo, **btn_cfg).pack(fill="x", padx=10, pady=2)
        tk.Button(self, text="Board Size",
                  command=self.app.toggle_size, **btn_cfg).pack(fill="x", padx=10, pady=2)

        # AI toggle
        self.ai_var = tk.BooleanVar(value=False)
        self.ai_btn = tk.Checkbutton(
            self, text="Play vs Computer",
            variable=self.ai_var, command=self.app.toggle_ai,
            bg="#3A3A3A", fg="#EEEEEE", font=("Segoe UI", 9),
            selectcolor="#505050", activebackground="#505050",
            relief="flat", pady=5, cursor="hand2",
            indicatoron=True
        )
        self.ai_btn.pack(fill="x", padx=10, pady=2)

        # Difficulty
        diff_frame = tk.Frame(self, bg="#2B2B2B")
        diff_frame.pack(fill="x", padx=10, pady=(2, 10))
        tk.Label(diff_frame, text="AI:", font=("Segoe UI", 9),
                 bg="#2B2B2B", fg="#AAAAAA").pack(side="left")
        self.diff_var = tk.StringVar(value="easy")
        for txt, val in [("Easy", "easy"), ("Hard", "hard")]:
            tk.Radiobutton(diff_frame, text=txt, variable=self.diff_var,
                           value=val, command=self.app.set_difficulty,
                           bg="#2B2B2B", fg="#CCCCCC", font=("Segoe UI", 9),
                           selectcolor="#2B2B2B", activebackground="#2B2B2B",
                           activeforeground="#FFFFFF").pack(side="left", padx=3)

    # ── updates ───────────────────────────────

    def update_turn(self, colour: str) -> None:
        text = "White to move" if colour == WHITE else "Black to move"
        self.turn_label.config(text=text, fg="#FFFFFF")
        # tiny pawn icon on canvas
        c = self.turn_canvas
        c.delete("all")
        fill = WHITE_PAWN if colour == WHITE else BLACK_PAWN
        c.create_oval(8, 2, 20, 12, fill=fill, outline=PAWN_OUTLINE, width=1)
        c.create_oval(10, 10, 18, 22, fill=fill, outline=PAWN_OUTLINE, width=1)
        c.create_rectangle(6, 22, 22, 27, fill=fill, outline=PAWN_OUTLINE, width=1)

    def add_move(self, move_str: str, move_num: int, colour: str) -> None:
        prefix = f"{move_num}." if colour == WHITE else "   "
        self.move_list.insert("end", f"{prefix} {move_str}")
        self.move_list.yview("end")

    def clear_moves(self) -> None:
        self.move_list.delete(0, "end")

    def update_captures(self, cap_white: int, cap_black: int) -> None:
        self.cap_white.config(text=f"⬜ ×{cap_white}")
        self.cap_black.config(text=f"⬛ ×{cap_black}")


# ─────────────────────────────────────────────
#  GAME-OVER OVERLAY
# ─────────────────────────────────────────────

class GameOverOverlay(tk.Frame):
    """Centered overlay displayed when the game ends."""

    def __init__(self, parent: tk.Widget, app: "App",
                 winner: str, reason: str) -> None:
        super().__init__(parent, bg="#00000099")   # semi-transparent via compound trick
        # We can't do true transparency in Tk, so use a contrasting frame
        box = tk.Frame(self, bg="#1A1A2E", bd=2, relief="groove")
        box.place(relx=0.5, rely=0.5, anchor="center")

        win_text = "White wins!" if winner == WHITE else "Black wins!"
        color    = "#F0D9B5" if winner == WHITE else "#B58863"

        tk.Label(box, text="🏆  Game Over", font=("Segoe UI", 18, "bold"),
                 bg="#1A1A2E", fg="#FFD700").pack(pady=(20, 4), padx=30)
        tk.Label(box, text=win_text, font=("Segoe UI", 22, "bold"),
                 bg="#1A1A2E", fg=color).pack(pady=4, padx=30)
        tk.Label(box, text=reason.capitalize(), font=("Segoe UI", 11),
                 bg="#1A1A2E", fg="#AAAAAA").pack(pady=(2, 14), padx=30)
        tk.Button(box, text="Play Again",
                  font=("Segoe UI", 11, "bold"),
                  bg="#3A7ADB", fg="white", relief="flat",
                  padx=16, pady=6, cursor="hand2",
                  command=app.new_game).pack(pady=(0, 20))

        self.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.lift()


# ─────────────────────────────────────────────
#  APP – main controller
# ─────────────────────────────────────────────

class App:
    """Main application controller: wires Board, BoardView, SidePanel, AI."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("Pawn Race Chess Lite")
        root.resizable(False, False)
        root.configure(bg="#2B2B2B")

        self.board_size   = 6
        self.double_step  = True
        self.ai_enabled   = False
        self.ai_difficulty = "easy"
        self.ai            = AI(BLACK, "easy")
        self.game_over     = False
        self.move_number   = 1
        self.cap_white     = 0   # black captures of white pawns
        self.cap_black     = 0   # white captures of black pawns
        self._overlay: Optional[GameOverOverlay] = None

        self.board = Board(self.board_size, self.double_step)

        # Layout: board_frame | side_panel
        outer = tk.Frame(root, bg="#2B2B2B")
        outer.pack(padx=10, pady=10)

        self.board_frame = tk.Frame(outer, bg="#2B2B2B")
        self.board_frame.pack(side="left")

        self.view = BoardView(self.board_frame, self)
        self.view.pack()

        self.panel = SidePanel(outer, self)
        self.panel.pack(side="left", fill="y", padx=(10, 0))

        self.panel.update_turn(WHITE)
        self.view.redraw()

    # ── move execution ────────────────────────

    def execute_move(self, move: Move) -> None:
        """Apply a move, animate, update UI, check win."""
        colour = self.board.turn
        captured_r = move.tr if move.capture else -1
        captured_c = move.tc if move.capture else -1

        # Apply to board state
        self.board.apply_move(move)

        # Update captures count
        if move.capture:
            if colour == WHITE:
                self.cap_black += 1
            else:
                self.cap_white += 1

        # Update move list
        alg = move.algebraic(self.board_size)
        self.panel.add_move(alg, self.move_number, colour)
        if colour == BLACK:
            self.move_number += 1
        self.panel.update_captures(self.cap_white, self.cap_black)

        # Deselect
        self.view.deselect()

        # Animate
        def after_anim():
            self.view.redraw()
            result = self.board.check_win()
            if result:
                winner, reason = result
                self.game_over = True
                self._show_overlay(winner, reason)
            else:
                self.panel.update_turn(self.board.turn)
                # AI move?
                if (self.ai_enabled and self.board.turn == BLACK
                        and not self.game_over):
                    self.root.after(AI_DELAY, self._ai_move)

        if move.capture:
            # Brief flash, then animate
            def do_anim():
                self.view.animate_move(move, after_anim)
            self.view.flash_capture(captured_r, captured_c, do_anim)
        else:
            self.view.animate_move(move, after_anim)

    # ── AI move ───────────────────────────────

    def _ai_move(self) -> None:
        if self.game_over or self.board.turn != BLACK:
            return
        move = self.ai.choose_move(self.board)
        if move:
            self.execute_move(move)

    # ── controls ──────────────────────────────

    def new_game(self) -> None:
        if self._overlay:
            self._overlay.destroy()
            self._overlay = None
        self.board       = Board(self.board_size, self.double_step)
        self.game_over   = False
        self.move_number = 1
        self.cap_white   = 0
        self.cap_black   = 0
        self.view.deselect()
        self.view.resize(self.board_size)
        self.panel.clear_moves()
        self.panel.update_captures(0, 0)
        self.panel.update_turn(WHITE)

    def undo(self) -> None:
        if self.game_over:
            return
        plies = 2 if self.ai_enabled else 1
        for _ in range(plies):
            undone = self.board.undo_move()
            if undone is None:
                break
            # Undo capture counter
            if undone.capture:
                if undone.captured_piece == BLACK:
                    self.cap_black = max(0, self.cap_black - 1)
                else:
                    self.cap_white = max(0, self.cap_white - 1)
        # Rebuild move list from history (simpler: just clear and repopulate)
        self._rebuild_move_list()
        self.view.deselect()
        self.panel.update_turn(self.board.turn)

    def _rebuild_move_list(self) -> None:
        """Recount move number and rebuild panel move list from board history."""
        self.panel.clear_moves()
        # Reconstruct from scratch: replay history snapshots (we only have snapshots)
        # Instead, track moves separately or count from history length
        # Simpler: estimate from history length
        total_plies = len(self.board.history)
        self.move_number = total_plies // 2 + 1
        # We don't store move strings in history, so we just show count info
        self.panel.move_list.insert("end",
            f"  (undone to ply {total_plies})")

    def toggle_size(self) -> None:
        self.board_size = 8 if self.board_size == 6 else 6
        self.new_game()

    def toggle_ai(self) -> None:
        self.ai_enabled = self.panel.ai_var.get()
        if self.ai_enabled and self.board.turn == BLACK and not self.game_over:
            self.root.after(AI_DELAY, self._ai_move)

    def set_difficulty(self) -> None:
        self.ai_difficulty = self.panel.diff_var.get()
        self.ai = AI(BLACK, self.ai_difficulty)

    # ── overlay ───────────────────────────────

    def _show_overlay(self, winner: str, reason: str) -> None:
        self._overlay = GameOverOverlay(self.board_frame, self, winner, reason)


# ─────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────

def main() -> None:
    root = tk.Tk()
    app  = App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
