import tkinter as tk
from tkinter import ttk
import threading
import time
import random

GRID_SIZE = 4
LAYERS = 4
ROWS = 2
COLS = 2
PADDING = 12
BOARD_SPACING = 44
LABEL_MARGIN = 16
AI_THREAD_DELAY = 60

class Game:
    def __init__(self):
        self.reset()

    def reset(self):
        self.board = [[[None for _ in range(GRID_SIZE)] for _ in range(GRID_SIZE)] for _ in range(LAYERS)]
        self.current = 'X'
        self.winner = None
        self.moves_made = 0
        self.win_line = None
        self.history = []
        self.lines = self.generate_lines()

    def generate_lines(self):
        dirs = [(dz,dy,dx) for dz in (-1,0,1) for dy in (-1,0,1) for dx in (-1,0,1) if not (dz==0 and dy==0 and dx==0)]
        lines = []
        for z in range(LAYERS):
            for y in range(GRID_SIZE):
                for x in range(GRID_SIZE):
                    for d in dirs:
                        pz = z - d[0]
                        py = y - d[1]
                        px = x - d[2]
                        if 0 <= pz < LAYERS and 0 <= py < GRID_SIZE and 0 <= px < GRID_SIZE:
                            continue
                        pts = []
                        ok = True
                        for k in range(GRID_SIZE):
                            nz = z + d[0]*k
                            ny = y + d[1]*k
                            nx = x + d[2]*k
                            if 0 <= nz < LAYERS and 0 <= ny < GRID_SIZE and 0 <= nx < GRID_SIZE:
                                pts.append((nz,ny,nx))
                            else:
                                ok = False
                                break
                        if ok:
                            lines.append(tuple(pts))
        uniq = []
        seen = set()
        for l in lines:
            key = tuple(sorted(l))
            if key not in seen:
                seen.add(key)
                uniq.append(l)
        return uniq

    def make_move(self, z, y, x, player=None):
        if self.winner:
            return False
        p = player if player else self.current
        if self.board[z][y][x] is None:
            self.board[z][y][x] = p
            self.moves_made += 1
            self.history.append((z,y,x,p))
            if self.check_win_for(p):
                self.winner = p
            elif self.moves_made == LAYERS * (GRID_SIZE**2):
                self.winner = 'Draw'
            else:
                self.current = 'O' if self.current == 'X' else 'X'
            return True
        return False

    def check_win_for(self, player):
        for line in self.lines:
            win = True
            for (z,y,x) in line:
                if self.board[z][y][x] != player:
                    win = False
                    break
            if win:
                self.win_line = line
                return True
        return False

    def get_valid_moves(self):
        moves = []
        for z in range(LAYERS):
            for y in range(GRID_SIZE):
                for x in range(GRID_SIZE):
                    if self.board[z][y][x] is None:
                        moves.append((z,y,x))
        return moves

    def board_tuple(self):
        t = []
        for z in range(LAYERS):
            for y in range(GRID_SIZE):
                for x in range(GRID_SIZE):
                    t.append(self.board[z][y][x] if self.board[z][y][x] is not None else '.')
        return tuple(t)

    def undo_last(self, n=1):
        if n <= 0:
            return
        for _ in range(n):
            if not self.history:
                break
            z,y,x,p = self.history.pop()
            self.board[z][y][x] = None
            self.moves_made -= 1
        self.winner = None
        self.win_line = None
        self.current = 'X' if (self.moves_made % 2 == 0) else 'O'
        for player in ('X','O'):
            if self.check_win_for(player):
                self.winner = player
                break
        if self.moves_made == LAYERS * (GRID_SIZE**2) and not self.winner:
            self.winner = 'Draw'

import copy
import random
import threading
import time

class AI:
    def __init__(self, game, ai_player='O', human_player='X'):
        self.game = game
        self.ai = ai_player
        self.human = human_player
        self.cache = {}
        self._stop = False

    def stop(self):
        self._stop = True

    def choose_move_blocking(self, difficulty):
        moves = self.game.get_valid_moves()
        if not moves:
            return None
        if difficulty == 'Easy':
            return random.choice(moves)
        depth = 2 if difficulty == 'Medium' else 4
        best = None
        best_score = -10**9
        random.shuffle(moves)
        for m in moves:
            if self._stop:
                break
            # work on a local copy of board and moves_made
            local_board = copy.deepcopy(self.game.board)
            local_moves = self.game.moves_made + 1
            z,y,x = m
            local_board[z][y][x] = self.ai
            score = self._minimax_local(local_board, local_moves, depth-1, -10**9, 10**9, False)
            if score > best_score:
                best_score = score
                best = m
        return best

    def choose_move_async(self, difficulty, callback):
        def worker():
            self._stop = False
            self.cache.clear()
            move = self.choose_move_blocking(difficulty)
            time.sleep(0.02)
            if not self._stop:
                callback(move)
        t = threading.Thread(target=worker, daemon=True)
        t.start()
        return t

    def _minimax_local(self, board, moves_made, depth, alpha, beta, maximizing):
        if self._stop:
            return 0
        winner = self._check_winner_local(board, moves_made)
        if winner == self.ai:
            return 1000000
        elif winner == self.human:
            return -1000000
        elif winner == 'Draw':
            return 0
        if depth == 0:
            return self._evaluate_local(board)
        key = (self._board_tuple_local(board), depth, maximizing)
        if key in self.cache:
            return self.cache[key]
        moves = self._valid_moves_local(board)
        if maximizing:
            value = -10**9
            moves_sorted = self._order_moves_local(board, moves, self.ai)
            for m in moves_sorted:
                z,y,x = m
                board[z][y][x] = self.ai
                val = self._minimax_local(board, moves_made+1, depth-1, alpha, beta, False)
                board[z][y][x] = None
                if val > value:
                    value = val
                alpha = max(alpha, value)
                if alpha >= beta:
                    break
            self.cache[key] = value
            return value
        else:
            value = 10**9
            moves_sorted = self._order_moves_local(board, moves, self.human)
            for m in moves_sorted:
                z,y,x = m
                board[z][y][x] = self.human
                val = self._minimax_local(board, moves_made+1, depth-1, alpha, beta, True)
                board[z][y][x] = None
                if val < value:
                    value = val
                beta = min(beta, value)
                if alpha >= beta:
                    break
            self.cache[key] = value
            return value

    def _valid_moves_local(self, board):
        res = []
        for z in range(len(board)):
            for y in range(len(board[z])):
                for x in range(len(board[z][y])):
                    if board[z][y][x] is None:
                        res.append((z,y,x))
        return res

    def _board_tuple_local(self, board):
        t = []
        for z in range(len(board)):
            for y in range(len(board[z])):
                for x in range(len(board[z][y])):
                    t.append(board[z][y][x] if board[z][y][x] is not None else '.')
        return tuple(t)

    def _check_winner_local(self, board, moves_made):
        # reuse lines from self.game (lines are structural, immutable)
        for p in (self.ai, self.human):
            for line in self.game.lines:
                win = True
                for (z,y,x) in line:
                    if board[z][y][x] != p:
                        win = False
                        break
                if win:
                    return p
        max_moves = LAYERS * (len(board[0]) * len(board[0][0]))
        if moves_made >= max_moves:
            return 'Draw'
        return None

    def _evaluate_local(self, board):
        score = 0
        for line in self.game.lines:
            cnt_ai = 0
            cnt_h = 0
            for (z,y,x) in line:
                v = board[z][y][x]
                if v == self.ai:
                    cnt_ai += 1
                elif v == self.human:
                    cnt_h += 1
            if cnt_ai > 0 and cnt_h > 0:
                continue
            if cnt_ai > 0:
                score += [0,1,10,100,10000][cnt_ai]
            if cnt_h > 0:
                score -= [0,1,10,100,10000][cnt_h]
        return score

    def _order_moves_local(self, board, moves, player):
        scored = []
        for m in moves:
            z,y,x = m
            val = 0
            for line in self.game.lines:
                if (z,y,x) in line:
                    cnt = 0
                    opp = 0
                    for (zz,yy,xx) in line:
                        v = board[zz][yy][xx]
                        if v == player:
                            cnt += 1
                        elif v is not None:
                            opp += 1
                    if opp == 0:
                        val += 10**cnt
            scored.append((val, m))
        scored.sort(reverse=True, key=lambda t: t[0])
        return [m for _, m in scored]

class UI:
    def __init__(self, root):
        self.root = root
        self.root.title("3D Noughts and Crosses 4x4x4")
        self.game = Game()
        self.ai = AI(self.game)
        self.mode = tk.StringVar(value='PVC')
        self.difficulty = tk.StringVar(value='Medium')
        self.turn_text = tk.StringVar(value="Turn: X")
        self.status_text = tk.StringVar(value="Ready")
        self.cell = 48
        self.board_size = self.cell * GRID_SIZE
        self.board_origins = {}
        self.cell_rects = {}
        self.last_move = None
        self.hover = None
        self.ai_thread = None
        self.canvas = tk.Canvas(root, bg='white', highlightthickness=0)
        self.canvas.pack(side=tk.LEFT, expand=True, fill=tk.BOTH)
        self.control = tk.Frame(root)
        self.control.pack(side=tk.RIGHT, fill=tk.Y)
        self.create_control_panel()
        self.canvas.bind("<Configure>", self.on_resize)
        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<Motion>", self.on_motion)
        self.redraw()

    def create_control_panel(self):
        tk.Label(self.control, text="3D Noughts & Crosses", font=('Arial',13,'bold')).pack(padx=8, pady=6)
        tk.Label(self.control, textvariable=self.turn_text, font=('Arial',11)).pack(padx=8, pady=2)
        tk.Label(self.control, textvariable=self.status_text, wraplength=220, justify='left').pack(padx=8, pady=2)
        frame = tk.Frame(self.control)
        frame.pack(padx=6, pady=6, fill=tk.X)
        tk.Label(frame, text="Mode").grid(row=0, column=0, sticky='w')
        tk.Radiobutton(frame, text="Player vs Computer", variable=self.mode, value='PVC', command=self.on_mode_change).grid(row=1, column=0, sticky='w')
        tk.Radiobutton(frame, text="Player vs Player", variable=self.mode, value='PVP', command=self.on_mode_change).grid(row=2, column=0, sticky='w')
        tk.Label(frame, text="Difficulty").grid(row=3, column=0, sticky='w', pady=(6,0))
        tk.Radiobutton(frame, text="Easy", variable=self.difficulty, value='Easy', command=self.on_mode_change).grid(row=4, column=0, sticky='w')
        tk.Radiobutton(frame, text="Medium", variable=self.difficulty, value='Medium', command=self.on_mode_change).grid(row=5, column=0, sticky='w')
        tk.Radiobutton(frame, text="Hard", variable=self.difficulty, value='Hard', command=self.on_mode_change).grid(row=6, column=0, sticky='w')
        tk.Button(self.control, text="Restart", command=self.restart).pack(fill=tk.X, padx=8, pady=8)
        self.undo_btn = tk.Button(self.control, text="Undo", command=self.undo_action, state='disabled')
        self.undo_btn.pack(fill=tk.X, padx=8, pady=2)
        rules_btn = tk.Button(self.control, text="Rules", command=self.show_rules)
        rules_btn.pack(fill=tk.X, padx=8, pady=2)

    def show_rules(self):
        w = tk.Toplevel(self.root)
        w.title("Rules")
        t = tk.Text(w, wrap='word', width=60, height=20)
        t.pack(fill=tk.BOTH, expand=True)
        rules = """Rules of 3D Noughts and Crosses (4x4x4)

Players: Two players, X and O. They take turns placing their symbol in any empty cell of a 4x4x4 cube (four 4x4 layers).

Goal: Be the first to align four of your symbols in a straight line. Lines can be:
- Horizontal or vertical inside a single layer.
- Vertical across layers (same x,y across z).
- Diagonal inside a layer.
- Diagonal across layers (two or three-dimensional diagonals).

Game modes:
- Player vs Player: players alternate turns.
- Player vs Computer: computer uses search (Minimax with alpha-beta). Three difficulties: Easy (random), Medium (shallow search), Hard (deeper search).

Controls:
- Click a cell to place your symbol.
- Restart to begin a new game.
- Undo to revert the last move (PVP) or last two moves (PVC).
"""
        t.insert('1.0', rules)
        t.config(state='disabled')

    def on_mode_change(self):
        self.restart()

    def restart(self):
        if self.ai_thread and hasattr(self.ai, '_stop'):
            self.ai.stop()
        self.game.reset()
        self.ai = AI(self.game)
        self.last_move = None
        self.hover = None
        self.turn_text.set(f"Turn: {self.game.current}")
        self.status_text.set("New game")
        self.redraw()

    def undo_action(self):
        if not self.game.history:
            self.status_text.set("Nothing to undo")
            return
        if self.ai_thread and hasattr(self.ai, '_stop'):
            self.ai.stop()
        n = 1 if self.mode.get() == 'PVP' else 2
        if len(self.game.history) < n:
            n = len(self.game.history)
        self.game.undo_last(n)
        self.last_move = self.game.history[-1][:3] if self.game.history else None
        self.turn_text.set(f"Turn: {self.game.current}")
        self.status_text.set(f"Undid {n} move(s)")
        self.redraw()

    def on_resize(self, event):
        w = max(200, self.canvas.winfo_width())
        h = max(200, self.canvas.winfo_height())
        available_w = w - 2*PADDING - (COLS-1)*BOARD_SPACING
        available_h = h - 2*PADDING - (ROWS-1)*BOARD_SPACING - LABEL_MARGIN
        board_w = available_w / COLS
        board_h = available_h / ROWS
        self.board_size = int(min(board_w, board_h))
        self.cell = max(12, int(self.board_size / GRID_SIZE))
        self.board_size = self.cell * GRID_SIZE
        self.compute_origins()
        self.redraw()

    def compute_origins(self):
        self.board_origins.clear()
        total_w = COLS * self.board_size + (COLS-1) * BOARD_SPACING
        total_h = ROWS * self.board_size + (ROWS-1) * BOARD_SPACING
        start_x = max(PADDING, (self.canvas.winfo_width() - total_w)//2)
        start_y = max(PADDING + LABEL_MARGIN, (self.canvas.winfo_height() - total_h)//2 + LABEL_MARGIN)
        idx = 0
        for r in range(ROWS):
            for c in range(COLS):
                ox = start_x + c * (self.board_size + BOARD_SPACING)
                oy = start_y + r * (self.board_size + BOARD_SPACING)
                if idx < LAYERS:
                    self.board_origins[idx] = (ox, oy)
                idx += 1
        self.cell_rects.clear()
        for z in range(LAYERS):
            ox, oy = self.board_origins[z]
            for y in range(GRID_SIZE):
                for x in range(GRID_SIZE):
                    x1 = ox + x*self.cell
                    y1 = oy + y*self.cell
                    x2 = x1 + self.cell
                    y2 = y1 + self.cell
                    self.cell_rects[(z,y,x)] = (x1,y1,x2,y2)

    def redraw(self):
        self.canvas.delete("all")
        for z in range(LAYERS):
            ox, oy = self.board_origins.get(z, (PADDING, PADDING))
            self.canvas.create_rectangle(ox-3, oy-3, ox+self.board_size+3, oy+self.board_size+3, fill='#f7f7f8', outline='#cccccc')
            for r in range(GRID_SIZE+1):
                y = oy + r*self.cell
                self.canvas.create_line(ox, y, ox + self.board_size, y, fill='#666')
            for c in range(GRID_SIZE+1):
                x = ox + c*self.cell
                self.canvas.create_line(x, oy, x, oy + self.board_size, fill='#666')
            lx = ox + self.board_size/2
            ly = oy - LABEL_MARGIN
            self.canvas.create_text(lx, ly, text=f"Layer {z}", anchor='s', font=('Arial',10,'bold'))
        self.draw_marks()
        if self.game.win_line:
            self.draw_win_line()
        if self.last_move:
            self.highlight_last_move()
        if self.hover:
            self.draw_hover()
        self.turn_text.set(f"Turn: {self.game.current}")
        self.update_undo_button()

    def draw_marks(self):
        for (z,y,x), rect in self.cell_rects.items():
            v = self.game.board[z][y][x]
            x1,y1,x2,y2 = rect
            cx = (x1+x2)/2
            cy = (y1+y2)/2
            if v is not None:
                move_index = None
                for i,m in enumerate(self.game.history, start=1):
                    if m[0]==z and m[1]==y and m[2]==x:
                        move_index = i
                        break
                if v == 'X':
                    s = max(6, int(self.cell*0.28))
                    self.canvas.create_line(cx-s, cy-s, cx+s, cy+s, width=max(2,int(self.cell*0.08)), fill='#1b4f9c')
                    self.canvas.create_line(cx-s, cy+s, cx+s, cy-s, width=max(2,int(self.cell*0.08)), fill='#1b4f9c')
                else:
                    r = max(6, int(self.cell*0.32))
                    self.canvas.create_oval(cx-r, cy-r, cx+r, cy+r, width=max(2,int(self.cell*0.08)), outline='#a12b2b')
                if move_index is not None:
                    self.canvas.create_text(x2-6, y1+6, text=str(move_index), anchor='ne', font=('Arial', max(8, int(self.cell*0.18))), fill='#333')

    def draw_win_line(self):
        pts = []
        for (z,y,x) in self.game.win_line:
            x1,y1,x2,y2 = self.cell_rects[(z,y,x)]
            pts.append(((x1+x2)/2, (y1+y2)/2))
        x0,y0 = pts[0]
        x1,y1 = pts[-1]
        self.canvas.create_line(x0,y0,x1,y1, width=max(4,int(self.cell*0.12)), fill='gold')
        for (cx,cy) in pts:
            r = max(6, int(self.cell*0.18))
            self.canvas.create_oval(cx-r, cy-r, cx+r, cy+r, outline='gold', width=2)

    def highlight_last_move(self):
        z,y,x = self.last_move
        x1,y1,x2,y2 = self.cell_rects[(z,y,x)]
        self.canvas.create_rectangle(x1+2, y1+2, x2-2, y2-2, outline='green', width=3)

    def draw_hover(self):
        z,y,x = self.hover
        if (z,y,x) not in self.cell_rects:
            return
        if self.game.board[z][y][x] is not None:
            return
        x1,y1,x2,y2 = self.cell_rects[(z,y,x)]
        self.canvas.create_rectangle(x1+2, y1+2, x2-2, y2-2, outline='#2a9d8f', dash=(4,3), width=2)

    def on_motion(self, event):
        pos = self.point_to_cell(event.x, event.y)
        if pos != self.hover:
            self.hover = pos
            self.redraw()

    def on_click(self, event):
        if self.game.winner:
            return
        pos = self.point_to_cell(event.x, event.y)
        if not pos:
            return
        z,y,x = pos
        if self.game.board[z][y][x] is not None:
            return
        if self.mode.get() == 'PVC' and self.game.current == 'O':
            return
        moved = self.game.make_move(z,y,x)
        if moved:
            self.last_move = (z,y,x)
            self.redraw()
            if self.game.winner:
                self.handle_game_end()
                return
            if self.mode.get() == 'PVC' and self.game.current == 'O':
                self.start_ai_move()

    def start_ai_move(self):
        diff = self.difficulty.get()
        self.status_text.set("Computer thinking...")
        if self.ai_thread and hasattr(self.ai, '_stop'):
            self.ai.stop()
        self.ai_thread = self.ai.choose_move_async(diff, self.on_ai_move_chosen)

    def on_ai_move_chosen(self, move):
        def apply_move():
            if move:
                z,y,x = move
                self.game.make_move(z,y,x)
                self.last_move = (z,y,x)
            self.status_text.set("Computer moved")
            self.redraw()
            if self.game.winner:
                self.handle_game_end()
        self.root.after(AI_THREAD_DELAY, apply_move)

    def handle_game_end(self):
        if self.game.winner == 'Draw':
            self.turn_text.set("Result: Draw")
            self.status_text.set("Game ended: Draw")
        else:
            self.turn_text.set(f"Winner: {self.game.winner}")
            self.status_text.set(f"Winner: {self.game.winner}")
        self.redraw()

    def point_to_cell(self, px, py):
        for (z,y,x), rect in self.cell_rects.items():
            x1,y1,x2,y2 = rect
            if x1 <= px <= x2 and y1 <= py <= y2:
                return (z,y,x)
        return None

    def update_undo_button(self):
        if self.game.history:
            self.undo_btn.config(state='normal')
        else:
            self.undo_btn.config(state='disabled')

def main():
    root = tk.Tk()
    app = UI(root)
    root.geometry("1200x720")
    root.mainloop()

if __name__ == "__main__":
    main()
