#!/usr/bin/env python3
"""
ui_expectimax.py

Tkinter UI for 2048 with an Expectimax bot (depth default = 4).
Single-file: UI, game logic helpers, expectimax decision code.

Usage:
    python ui_expectimax.py [--depth N] [--autogui]
"""

import argparse
try:
    # legacy compatibility from original snippet
    from Tkinter import *
    import Tkinter as tk
except Exception:
    from tkinter import *
    import tkinter as tk

import random, math, time
from threading import Thread
from pathlib import Path

# optional pyautogui for open-loop key pressing
try:
    import pyautogui as keybord
except Exception:
    keybord = None

# ==== UI / layout constants (kept like your original) ====
SIZE = 400
GRID_LEN = 4
GRID_PADDING = 10
BTN_WIDTH = 12

BACKGROUND_COLOR_GAME = "#92877d"
BACKGROUND_COLOR_CELL_EMPTY = "#9e948a"
BACKGROUND_COLOR_DICT = {   2:"#eee4da", 4:"#ede0c8", 8:"#f2b179", 16:"#f59563",
                            32:"#f67c5f", 64:"#f65e3b", 128:"#edcf72", 256:"#edcc61",
                            512:"#edc850", 1024:"#edc53f", 2048:"#edc22e" }
CELL_COLOR_DICT = { 2:"#776e65", 4:"#776e65", 8:"#f9f6f2", 16:"#f9f6f2",
                    32:"#f9f6f2", 64:"#f9f6f2", 128:"#f9f6f2", 256:"#f9f6f2",
                    512:"#f9f6f2", 1024:"#f9f6f2", 2048:"#f9f6f2" }
FONT = ("Verdana", 30, "bold")

# Keys mapping (as in your original)
KEY_UP_ALT = "\'\\uf700\'"
KEY_DOWN_ALT = "\'\\uf701\'"
KEY_LEFT_ALT = "\'\\uf702\'"
KEY_RIGHT_ALT = "\'\\uf703\'"

KEY_UP = "'w'"
KEY_DOWN = "'s'"
KEY_LEFT = "'a'"
KEY_RIGHT = "'d'"

ACTION_KEY = {0: "up", 1: "right", 2: "down", 3: "left"}

# ==== Minimal game move helpers (like logic.py / direct.py) ====
def new_game(n=4):
    return [[0]*n for _ in range(n)]

def add_two(mat):
    n = len(mat)
    empties = [(i,j) for i in range(n) for j in range(n) if mat[i][j]==0]
    if not empties:
        return mat
    i,j = random.choice(empties)
    mat[i][j] = 4 if random.random() < 0.1 else 2
    return mat

def transpose(mat):
    return [list(row) for row in zip(*mat)]

def invert(mat):
    return [row[::-1] for row in mat]

def tighten(row):
    new = [v for v in row if v!=0]
    new += [0]*(len(row)-len(new))
    return new

def merge(row):
    pair = False
    new = []
    score = 0
    i = 0
    while i < len(row):
        if i+1 < len(row) and row[i] == row[i+1] and row[i] != 0:
            new.append(row[i]*2)
            score += row[i]*2
            i += 2
        else:
            new.append(row[i])
            i += 1
    new += [0]*(len(row)-len(new))
    return new, score

def move_left(mat):
    moved = False
    new_mat = []
    score = 0
    for row in mat:
        tightened = tighten(row)
        merged, sc = merge(tightened)
        tightened2 = tighten(merged)
        new_mat.append(tightened2)
        if tightened2 != row:
            moved = True
        score += sc
    return new_mat, moved, score

def move_right(mat):
    inv = invert(mat)
    new, moved, score = move_left(inv)
    new = invert(new)
    return new, moved, score

def move_up(mat):
    trans = transpose(mat)
    new, moved, score = move_left(trans)
    new = transpose(new)
    return new, moved, score

def move_down(mat):
    trans = transpose(mat)
    new, moved, score = move_right(trans)
    new = transpose(new)
    return new, moved, score

# small wrappers for UI commands mapping
def up(mat): return move_up(mat)
def down(mat): return move_down(mat)
def left(mat): return move_left(mat)
def right(mat): return move_right(mat)

def game_state(mat):
    # return 'win' if 2048 present, 'continue' if moves possible else 'lose'
    if any(2048 in row for row in mat):
        return 'win'
    for i in range(len(mat)):
        for j in range(len(mat[0])):
            if mat[i][j]==0:
                return 'continue'
            if j+1 < len(mat[0]) and mat[i][j] == mat[i][j+1]:
                return 'continue'
            if i+1 < len(mat) and mat[i][j] == mat[i+1][j]:
                return 'continue'
    return 'lose'

# ==== Expectimax implementation ====
# We'll implement expectimax with:
# - move nodes (max over 4 actions)
# - chance nodes (spawn of 2 with p=0.9 or 4 with p=0.1 at each empty cell)
# Leaf eval: heuristic (snake weights + empty bonus + monotonicity bonus)
# Include a simple transposition cache keyed by board tuple + depth

# snake weight matrix (classic monotone snake with largest in top-left corner)
SNAKE_WEIGHTS = [
    [ 65536, 32768, 16384, 8192 ],
    [   512, 1024, 2048, 4096 ],
    [   256, 128,   64,   32 ],
    [    16,   8,    4,    2 ]
]

def heuristic(mat):
    """Heuristic combining weighted monotonic snake + empty tile bonus + monotonicity penalty.
    Returns a float (higher is better)."""
    # weighted sum of log2(tile) * weight
    val = 0.0
    for i in range(4):
        for j in range(4):
            v = mat[i][j]
            if v:
                val += math.log2(v) * SNAKE_WEIGHTS[i][j]
    # empty tile bonus
    empties = sum(1 for i in range(4) for j in range(4) if mat[i][j]==0)
    val += empties * 1000.0
    # monotonicity penalty: penalize places where row/col decreases out-of-order
    mono_penalty = 0.0
    # rows
    for i in range(4):
        for j in range(3):
            if mat[i][j] < mat[i][j+1]:
                mono_penalty += (mat[i][j+1] - mat[i][j])
    # cols
    for j in range(4):
        for i in range(3):
            if mat[i][j] < mat[i+1][j]:
                mono_penalty += (mat[i+1][j] - mat[i][j])
    val -= mono_penalty * 10.0
    return val

# helper to convert matrix to immutable tuple-of-tuples (cache key)
def mat_to_key(mat):
    return tuple(tuple(row) for row in mat)

# expectimax core
def expectimax_decision(mat, depth=4, cache=None):
    """Return best action index 0..3 using expectimax search of given depth."""
    if cache is None:
        cache = {}
    best_score = -float('inf')
    best_action = None
    # try all 4 actions: order doesn't matter but we can attempt heuristic ordering
    action_fns = [move_up, move_right, move_down, move_left]
    for a_idx, fn in enumerate(action_fns):
        new_mat, moved, _ = fn([row[:] for row in mat])
        if not moved:
            continue
        score = expectimax_value(new_mat, depth-1, is_chance=True, cache=cache)
        if score > best_score:
            best_score = score
            best_action = a_idx
    if best_action is None:
        # no legal moves -> return random (shouldn't happen if called correctly)
        return random.choice([0,1,2,3])
    return best_action

def expectimax_value(mat, depth, is_chance, cache):
    """Recursive expectimax evaluation."""
    key = (mat_to_key(mat), depth, is_chance)
    if key in cache:
        return cache[key]
    # terminal checks
    st = game_state(mat)
    if st == 'win':
        val = float('inf')  # prefer winning positions
        cache[key] = val
        return val
    if st == 'lose':
        val = -float('inf')
        cache[key] = val
        return val
    if depth == 0:
        val = heuristic(mat)
        cache[key] = val
        return val

    if is_chance:
        # chance node: sum over all empty cells and tile values
        empties = [(i,j) for i in range(4) for j in range(4) if mat[i][j]==0]
        if not empties:
            # no empty cell -> evaluate as heuristic (should be handled by terminal check)
            val = heuristic(mat)
            cache[key] = val
            return val
        expected = 0.0
        # for each empty cell, consider 2 with p=0.9 and 4 with p=0.1
        # Each placement leads to a move node (is_chance=False)
        p2 = 0.9 / len(empties)
        p4 = 0.1 / len(empties)
        # To reduce branching, we can approximate by checking only 2 placements for large number of empties,
        # but here we compute exact expectation for correctness.
        for (i,j) in empties:
            # place 2
            mat2 = [row[:] for row in mat]
            mat2[i][j] = 2
            v2 = expectimax_value(mat2, depth-1, is_chance=False, cache=cache)
            # place 4
            mat4 = [row[:] for row in mat]
            mat4[i][j] = 4
            v4 = expectimax_value(mat4, depth-1, is_chance=False, cache=cache)
            # handle infinities properly: treat inf * prob
            # if any is inf, expected might be large; we handle via float arithmetic
            expected += p2 * v2 + p4 * v4
        cache[key] = expected
        return expected
    else:
        # max node: player chooses best move
        best = -float('inf')
        moved_any = False
        move_fns = [move_up, move_right, move_down, move_left]
        for fn in move_fns:
            new_mat, moved, _ = fn([row[:] for row in mat])
            if not moved:
                continue
            moved_any = True
            v = expectimax_value(new_mat, depth-1, is_chance=True, cache=cache)
            if v > best:
                best = v
        if not moved_any:
            # no legal move -> lose
            best = -float('inf')
        cache[key] = best
        return best

# ==== UI class (based on your provided UI) ====
class GameGrid(Frame):
    def __init__(self, depth=4, autogui=False):
        Frame.__init__(self)
        self.grid()
        self.master.title('2048 - Expectimax Bot')
        self.master.bind("<Key>", self.key_down)

        # mapping for keys: these functions return (new_mat, moved_bool, score)
        self.commands = {
            KEY_UP: up, KEY_DOWN: down, KEY_LEFT: left, KEY_RIGHT: right,
            KEY_UP_ALT: up, KEY_DOWN_ALT: down, KEY_LEFT_ALT: left, KEY_RIGHT_ALT: right
        }

        self.grid_cells = []
        self.totalScore = 0
        self.init_grid()
        self.init_matrix()

        self.depth = depth
        self.autogui_enabled = autogui and (keybord is not None)
        if autogui and keybord is None:
            print("[autogui] pyautogui not available; autogui disabled.")

        # start UI update thread to mimic original
        t = Thread(target=self.update_grid_cells, args=(0,))
        t.start()
        t.join(0.05)
        self.mainloop()

    def init_grid(self):
        background = Frame(self, bg=BACKGROUND_COLOR_GAME,
                width=SIZE + GRID_LEN * 2 * GRID_PADDING,
                height=SIZE * (GRID_LEN + 1) / GRID_LEN \
                        + (GRID_LEN + 1) * 2 * GRID_PADDING + BTN_WIDTH
            )
        background.grid_propagate(0)
        background.grid()

        for i in range(GRID_LEN):
            grid_row = []
            for j in range(GRID_LEN):
                cell = Frame(background, bg=BACKGROUND_COLOR_CELL_EMPTY, width=SIZE/GRID_LEN, height=SIZE/GRID_LEN)
                cell.grid_columnconfigure(0, weight=1)
                cell.grid_rowconfigure(0, weight=1)
                cell.grid_propagate(0)
                cell.grid(row=i + 1, column=j, padx=GRID_PADDING, pady=GRID_PADDING)
                t = Label(master=cell, text="", bg=BACKGROUND_COLOR_CELL_EMPTY, font=FONT)
                t.grid_propagate(0)
                t.grid(sticky="NESW")
                grid_row.append(t)
            self.grid_cells.append(grid_row)

        scoreCell = Frame(background, bg=BACKGROUND_COLOR_CELL_EMPTY, width=SIZE / GRID_LEN, height=SIZE / GRID_LEN)
        scoreCell.grid_columnconfigure(0, weight=1)
        scoreCell.grid_rowconfigure(0, weight=1)
        scoreCell.grid_propagate(0)
        scoreCell.grid(row=0, column=0, columnspan=4, padx=GRID_PADDING, pady=GRID_PADDING, sticky='news')
        scoreText = Label(master=scoreCell, text="Score: " + str(self.totalScore), bg="#3C3738", fg="#BDC0BA", font=FONT)
        scoreText.grid_propagate(0)
        scoreText.grid(sticky='news')
        self.mode_btn = tk.Button(text="Bot Play", width=BTN_WIDTH, command=self.toggle, font=("Verdana", 15, "bold"), bg="#3C3738",
                             fg="#BDC0BA")
        self.mode_btn.grid_propagate(0)
        self.mode_btn.grid(sticky=E + W, padx=GRID_PADDING, pady=GRID_PADDING)
        self.mode = True
        self.grid_cells.append(scoreText)

    def gen(self):
        return random.randint(0, GRID_LEN - 1)

    def init_matrix(self):
        self.matrix = new_game(GRID_LEN)
        self.matrix = add_two(self.matrix)
        self.matrix = add_two(self.matrix)

    def update_grid_cells(self, score):
        # score is added from move
        self.totalScore += score
        try:
            self.grid_cells[-1].configure(text="Score: " + str(self.totalScore))
        except Exception:
            pass
        for i in range(GRID_LEN):
            for j in range(GRID_LEN):
                new_number = self.matrix[i][j]
                if new_number == 0:
                    self.grid_cells[i][j].configure(text="", bg=BACKGROUND_COLOR_CELL_EMPTY)
                else:
                    color = BACKGROUND_COLOR_DICT.get(new_number, "#3c3a32")
                    fg = CELL_COLOR_DICT.get(new_number, "#f9f6f2")
                    self.grid_cells[i][j].configure(text=str(new_number), bg=color, fg=fg)
        self.update_idletasks()

        # check win/lose
        ll = True
        st = game_state(self.matrix)
        if st == 'win':
            ll = False
            self.grid_cells[1][1].configure(text="You", bg=BACKGROUND_COLOR_CELL_EMPTY)
            self.grid_cells[1][2].configure(text="Win!", bg=BACKGROUND_COLOR_CELL_EMPTY)
        if st == 'lose':
            ll = False
            self.grid_cells[1][1].configure(text="You", bg=BACKGROUND_COLOR_CELL_EMPTY)
            self.grid_cells[1][2].configure(text="You", bg=BACKGROUND_COLOR_CELL_EMPTY)

        if ll and self.mode:
            # run bot move in a separate thread so UI doesn't freeze
            t = Thread(target=self.takeBotTurn)
            t.start()

    def takeBotTurn(self):
        # build a local transposition cache to speed up expectimax across this call
        cache = {}
        # run expectimax decision
        a_idx = expectimax_decision(self.matrix, depth=self.depth, cache=cache)
        # map index to direction name and to the key constants we use
        idx_to_key = {0: KEY_UP, 1: KEY_RIGHT, 2: KEY_DOWN, 3: KEY_LEFT}
        dir_name = {0:'up',1:'right',2:'down',3:'left'}[a_idx]

        # optionally send a real key (open-loop)
        if self.autogui_enabled:
            try:
                key_name = {'left':'left','right':'right','up':'up','down':'down'}[dir_name]
                keybord.press(key_name)
            except Exception as e:
                print("[autogui] error:", e)
                self.autogui_enabled = False

        # apply move to internal board
        self.virtual_key_down(idx_to_key[a_idx])

    def update_state(self, score, done):
        if done:
            self.matrix = add_two(self.matrix)
            t = Thread(target=self.update_grid_cells, args=(score,))
            t.start()
            t.join(0.05)
            done = False
            self.evaluate_game_state()

    def evaluate_game_state(self):
        st = game_state(self.matrix)
        if st == 'win':
            self.grid_cells[1][1].configure(text="You", bg=BACKGROUND_COLOR_CELL_EMPTY)
            self.grid_cells[1][2].configure(text="Win!", bg=BACKGROUND_COLOR_CELL_EMPTY)
        if st == 'lose':
            self.grid_cells[1][1].configure(text="You", bg=BACKGROUND_COLOR_CELL_EMPTY)
            self.grid_cells[1][2].configure(text="Lose!", bg=BACKGROUND_COLOR_CELL_EMPTY)

    def virtual_key_down(self, key):
        fn = self.commands.get(key, None)
        if fn is None:
            return
        new_mat, done, score = fn([row[:] for row in self.matrix])
        if done:
            self.matrix = new_mat
            self.update_state(score, done)
        else:
            # move had no effect: update UI to reflect nothing changed (no spawned tile)
            self.update_grid_cells(0)

    def key_down(self, event):
        key = repr(event.char)
        if key in self.commands:
            new_mat, done, score = self.commands[key]([row[:] for row in self.matrix])
            if done:
                self.matrix = new_mat
                self.update_state(score, done)
            else:
                self.update_grid_cells(0)

    def generate_next(self):
        index = (self.gen(), self.gen())
        while self.matrix[index[0]][index[1]] != 0:
            index = (self.gen(), self.gen())
        self.matrix[index[0]][index[1]] = 2

    def toggle(self):
        if self.mode_btn.config('text')[-1] == 'Bot Play':
            self.mode_btn.config(text='Human Play')
            self.mode = False
        else:
            self.mode_btn.config(text='Bot Play')
            self.mode = True
            # kick off a bot turn
            t = Thread(target=self.takeBotTurn)
            t.start()

# ==== CLI / entrypoint ====
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--depth", type=int, default=4, help="Expectimax depth (default 4)")
    parser.add_argument("--autogui", action="store_true", help="Send open-loop keypresses to external game window")
    args = parser.parse_args()
    GameGrid(depth=args.depth, autogui=args.autogui)

if __name__ == "__main__":
    main()
