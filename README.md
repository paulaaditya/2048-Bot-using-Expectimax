# 2048 - Expectimax Bot (Tkinter)


Single-file Tkinter UI + Expectimax bot for 2048.


## Features
- Tkinter UI to play or watch the bot
- Expectimax implementation with chance nodes (2 with p=0.9, 4 with p=0.1)
- Heuristic: snake weighting + empty bonus + monotonicity penalty
- Optional open-loop `pyautogui` keypresses to control an external window


## Quickstart


1. Create a virtualenv (recommended):


```bash
python -m venv .venv
source .venv/bin/activate # on Windows use: .venv\Scripts\activate
pip install -r requirements.txt

2. Run the python file:

```bash
python 2048_expectimax.py
