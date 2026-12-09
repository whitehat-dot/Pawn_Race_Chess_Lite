"""
test_rules.py – Unit tests for Pawn Race Chess Lite game logic.
Run: python -m pytest test_rules.py  OR  python test_rules.py
"""

import unittest
from main import Board, Move, AI, WHITE, BLACK, EMPTY


class TestMoveGeneration(unittest.TestCase):
    """Basic move generation for both colours."""

    def test_white_forward_one(self):
        b = Board(6)
        # White pawns start on row 4; should be able to move to row 3
        moves = b.legal_moves_from(4, 0)
        self.assertTrue(any(m.tr == 3 and m.tc == 0 for m in moves),
                        "White pawn at (4,0) should move forward to (3,0)")

    def test_black_forward_one(self):
        b = Board(6)
        # Black pawns start on row 1; should be able to move to row 2
        moves = b.legal_moves_from(1, 0)
        self.assertTrue(any(m.tr == 2 and m.tc == 0 for m in moves),
                        "Black pawn at (1,0) should move forward to (2,0)")

    def test_no_backward_move(self):
        b = Board(6)
        moves_w = b.legal_moves_from(4, 0)
        self.assertFalse(any(m.tr > 4 for m in moves_w),
                         "White pawn must not move backward")
        b.turn = BLACK
        moves_b = b.legal_moves_from(1, 0)
        self.assertFalse(any(m.tr < 1 for m in moves_b),
                         "Black pawn must not move backward")

    def test_cannot_move_sideways(self):
        b = Board(6)
        moves = b.legal_moves_from(4, 2)
        for m in moves:
            self.assertEqual(m.fc, m.tc,
                             "Non-capture move must not change column")

    def test_correct_move_count_start(self):
        """Each pawn should have exactly 2 moves at start (1 + double step)."""
        b = Board(6, double_step=True)
        total = sum(len(b.legal_moves_from(4, c)) for c in range(6))
        self.assertEqual(total, 12,
                         "6 white pawns × 2 moves each = 12 at start")


class TestDoubleStep(unittest.TestCase):

    def test_double_step_enabled(self):
        b = Board(6, double_step=True)
        moves = b.legal_moves_from(4, 2)
        self.assertTrue(any(m.is_double for m in moves),
                        "Double step should be available from starting rank")

    def test_double_step_disabled(self):
        b = Board(6, double_step=False)
        moves = b.legal_moves_from(4, 2)
        self.assertFalse(any(m.is_double for m in moves),
                         "Double step should be unavailable when disabled")

    def test_double_step_not_available_off_start(self):
        b = Board(6, double_step=True)
        # Move white pawn forward first
        b.apply_move(Move(4, 2, 3, 2))
        b.turn = WHITE   # force turn back
        moves = b.legal_moves_from(3, 2)
        self.assertFalse(any(m.is_double for m in moves),
                         "Double step should not be available after leaving start row")

    def test_double_step_blocked_by_piece_in_between(self):
        b = Board(6, double_step=True)
        # Place a black pawn directly in front of white pawn at (4,0)
        b.grid[3][0] = BLACK
        moves = b.legal_moves_from(4, 0)
        self.assertFalse(any(m.tr == 2 for m in moves),
                         "Double step must be blocked when intermediate square is occupied")
        self.assertFalse(any(m.tr == 3 for m in moves),
                         "Single forward must also be blocked by piece directly ahead")


class TestCaptures(unittest.TestCase):

    def test_diagonal_capture(self):
        b = Board(6)
        # Place black pawn diagonally ahead of white pawn at (4, 2)
        b.grid[3][3] = BLACK
        moves = b.legal_moves_from(4, 2)
        captures = [m for m in moves if m.capture]
        self.assertTrue(any(m.tr == 3 and m.tc == 3 for m in captures),
                        "White pawn should capture diagonally to (3,3)")

    def test_no_straight_capture(self):
        b = Board(6)
        # Place black pawn directly in front of white pawn
        b.grid[3][2] = BLACK
        moves = b.legal_moves_from(4, 2)
        # Should NOT see a capture move to (3,2)
        self.assertFalse(any(m.capture and m.tr == 3 and m.tc == 2 for m in moves),
                         "White pawn must not capture straight ahead")

    def test_capture_removes_opponent(self):
        b = Board(6)
        b.grid[3][3] = BLACK
        move = Move(4, 2, 3, 3, capture=True, captured_piece=BLACK)
        b.apply_move(move)
        self.assertEqual(b.grid[3][3], WHITE,
                         "Destination should now hold white pawn after capture")

    def test_cannot_capture_own_pawn(self):
        b = Board(6)
        # Place another white pawn diagonally ahead
        b.grid[3][3] = WHITE
        moves = b.legal_moves_from(4, 2)
        self.assertFalse(any(m.tc == 3 and m.tr == 3 for m in moves),
                         "White pawn must not capture its own piece")

    def test_black_captures_white(self):
        b = Board(6)
        b.turn = BLACK
        # Place white pawn diagonally ahead of black pawn at (1, 2)
        b.grid[2][3] = WHITE
        moves = b.legal_moves_from(1, 2)
        self.assertTrue(any(m.capture and m.tr == 2 and m.tc == 3 for m in moves),
                        "Black pawn should capture white pawn at (2,3)")


class TestBlockedPawns(unittest.TestCase):

    def test_forward_blocked_by_own(self):
        b = Board(6)
        # Stack two white pawns
        b.grid[3][2] = WHITE
        moves = b.legal_moves_from(4, 2)
        self.assertFalse(any(m.tr == 3 for m in moves),
                         "Pawn must not move forward into own pawn")

    def test_forward_blocked_by_opponent(self):
        b = Board(6)
        b.grid[3][2] = BLACK
        moves = b.legal_moves_from(4, 2)
        self.assertFalse(any(m.tr == 3 and not m.capture for m in moves),
                         "Pawn must not move forward into opponent pawn (non-capture)")

    def test_completely_blocked_pawn_has_no_moves(self):
        b = Board(6)
        # Block both forward and diagonal capture squares
        b.grid[3][2] = BLACK   # directly ahead
        b.grid[3][1] = WHITE   # left diagonal (own)
        b.grid[3][3] = WHITE   # right diagonal (own)
        moves = b.legal_moves_from(4, 2)
        self.assertEqual(moves, [],
                         "Completely blocked pawn should have no legal moves")


class TestApplyAndUndo(unittest.TestCase):

    def test_apply_changes_grid(self):
        b = Board(6)
        b.apply_move(Move(4, 0, 3, 0))
        self.assertEqual(b.grid[3][0], WHITE)
        self.assertEqual(b.grid[4][0], EMPTY)

    def test_apply_flips_turn(self):
        b = Board(6)
        self.assertEqual(b.turn, WHITE)
        b.apply_move(Move(4, 0, 3, 0))
        self.assertEqual(b.turn, BLACK)

    def test_undo_restores_state(self):
        b = Board(6)
        original = b.copy_grid()
        b.apply_move(Move(4, 0, 3, 0))
        b.undo_move()
        self.assertEqual(b.grid, original)
        self.assertEqual(b.turn, WHITE)

    def test_undo_restores_captured_piece(self):
        b = Board(6)
        b.grid[3][3] = BLACK
        move = Move(4, 2, 3, 3, capture=True, captured_piece=BLACK)
        b.apply_move(move)
        b.undo_move()
        self.assertEqual(b.grid[3][3], BLACK,
                         "Undo should restore captured black pawn")
        self.assertEqual(b.grid[4][2], WHITE,
                         "Undo should restore white pawn to origin")

    def test_undo_empty_history(self):
        b = Board(6)
        result = b.undo_move()
        self.assertIsNone(result, "Undo on empty history should return None")


class TestWinConditions(unittest.TestCase):

    def _make_board_with_grid(self, grid_rows, size=6) -> Board:
        b = Board(size, double_step=True)
        b.grid = [list(row) for row in grid_rows]
        return b

    def test_white_reaches_back_rank(self):
        """White pawn at row 1 moves to row 0 → win."""
        b = Board(6)
        b.grid = [[EMPTY] * 6 for _ in range(6)]
        b.grid[0][3] = WHITE    # already at back rank
        b.grid[4][2] = BLACK    # keep a black pawn alive
        # Simulate "last mover was white": turn = BLACK after move
        b.turn = BLACK
        result = b.check_win()
        self.assertIsNotNone(result)
        self.assertEqual(result[0], WHITE)
        self.assertIn("back rank", result[1])

    def test_black_reaches_back_rank(self):
        b = Board(6)
        b.grid = [[EMPTY] * 6 for _ in range(6)]
        b.grid[5][2] = BLACK    # black pawn at white's back rank
        b.grid[1][3] = WHITE
        b.turn = WHITE          # after black moved → white's turn
        result = b.check_win()
        self.assertIsNotNone(result)
        self.assertEqual(result[0], BLACK)

    def test_capture_all_enemy_pawns(self):
        b = Board(6)
        b.grid = [[EMPTY] * 6 for _ in range(6)]
        b.grid[3][2] = WHITE    # only white pawn remaining
        # No black pawns
        b.turn = BLACK          # last mover was white
        result = b.check_win()
        self.assertIsNotNone(result)
        self.assertEqual(result[0], WHITE)
        self.assertIn("pawn", result[1])

    def test_no_legal_move_loses(self):
        """Black has no legal moves → white wins."""
        b = Board(6)
        b.grid = [[EMPTY] * 6 for _ in range(6)]
        # White pawn somewhere
        b.grid[3][0] = WHITE
        # Black pawn completely blocked (at row 5, end of board – can't move forward)
        b.grid[5][0] = BLACK
        # Block diagonal capture squares too (no white pawns diagonally)
        b.turn = BLACK  # last mover was white; it's now black's turn
        # White just moved, so check_win should detect black has no moves
        result = b.check_win()
        self.assertIsNotNone(result)
        self.assertEqual(result[0], WHITE)
        self.assertIn("no legal move", result[1])

    def test_no_win_at_start(self):
        b = Board(6)
        # Force turn to BLACK (as if white just moved)
        b.turn = BLACK
        result = b.check_win()
        self.assertIsNone(result, "No win condition should exist at start of game")

    def test_full_game_white_wins_by_advancement(self):
        """White pawn races to rank 0; win detected after final move."""
        b = Board(6, double_step=True)
        # Clear col 5 of any obstructing pieces so white can race freely
        for r in range(6):
            b.grid[r][5] = EMPTY
        b.grid[4][5] = WHITE   # place white pawn at start col 5

        # Alternate white racing / harmless black moves in col 0
        # White: row4→row3, row3→row2, row2→row1, row1→row0 (back rank!)
        black_col = 0  # black pawn in col 0, rows 1→2→3→4 (harmless)
        white_rows = [4, 3, 2, 1]
        for i, wr in enumerate(white_rows):
            # White move: advance in col 5
            b.apply_move(Move(wr, 5, wr - 1, 5))
            if wr - 1 == 0:  # reached back rank
                break
            # Black move: advance in col 0 (no collision with white in col 5)
            bk_r = 1 + i
            if bk_r < 5:
                b.apply_move(Move(bk_r, black_col, bk_r + 1, black_col))

        result = b.check_win()
        self.assertIsNotNone(result)
        self.assertEqual(result[0], WHITE)


class TestEightByEightBoard(unittest.TestCase):

    def test_8x8_setup(self):
        b = Board(8)
        whites = b.pieces(WHITE)
        blacks = b.pieces(BLACK)
        self.assertEqual(len(whites), 8)
        self.assertEqual(len(blacks), 8)
        # White should be on row 6, black on row 1
        self.assertTrue(all(r == 6 for r, c in whites))
        self.assertTrue(all(r == 1 for r, c in blacks))

    def test_8x8_move_generation(self):
        b = Board(8, double_step=True)
        total = sum(len(b.legal_moves_from(6, c)) for c in range(8))
        self.assertEqual(total, 16,
                         "8 white pawns × 2 moves each = 16 at start on 8×8")


class TestAI(unittest.TestCase):

    def test_ai_easy_returns_move(self):
        b = Board(6)
        b.turn = BLACK
        ai = AI(BLACK, "easy")
        move = ai.choose_move(b)
        self.assertIsNotNone(move)
        self.assertEqual(move.fr, 1)  # black starts on row 1

    def test_ai_prefers_capture(self):
        """Easy AI should pick a capture when available."""
        b = Board(6)
        b.grid = [[EMPTY] * 6 for _ in range(6)]
        b.grid[1][2] = BLACK
        b.grid[2][3] = WHITE   # capturable!
        b.grid[2][1] = WHITE   # capturable!
        b.turn = BLACK
        ai = AI(BLACK, "easy")
        # Run 20 times to overcome randomness
        for _ in range(20):
            move = ai.choose_move(b)
            self.assertTrue(move.capture,
                            "Easy AI should prefer capture over plain move")

    def test_ai_hard_returns_move(self):
        b = Board(6)
        b.turn = BLACK
        ai = AI(BLACK, "hard")
        move = ai.choose_move(b)
        self.assertIsNotNone(move)

    def test_ai_no_move_when_blocked(self):
        b = Board(6)
        b.grid = [[EMPTY] * 6 for _ in range(6)]
        b.grid[5][0] = BLACK  # black pawn at bottom – can't move forward
        b.turn = BLACK
        ai = AI(BLACK, "easy")
        move = ai.choose_move(b)
        self.assertIsNone(move)


class TestAlgebraicNotation(unittest.TestCase):

    def test_plain_move_notation(self):
        m = Move(4, 2, 3, 2)
        self.assertEqual(m.algebraic(6), "c2-c3")

    def test_capture_notation(self):
        m = Move(4, 2, 3, 3, capture=True, captured_piece=BLACK)
        self.assertEqual(m.algebraic(6), "c2xd3")

    def test_double_step_notation(self):
        m = Move(4, 0, 2, 0, is_double=True)
        self.assertEqual(m.algebraic(6), "a2-a4")

    def test_8x8_notation(self):
        m = Move(6, 0, 5, 0)   # a2-a3 on 8×8
        self.assertEqual(m.algebraic(8), "a2-a3")


if __name__ == "__main__":
    unittest.main(verbosity=2)
