# 🏓 PONG Tribute

**A just-for-fun project for that old Raspberry Pi in my drawer.**

No startup, no roadmap, no microtransactions. Just two paddles, a square ball and respect for the people who started it all.

![Menu](screenshots/menu.png)

| Classic | Super Pong |
|---|---|
| ![Classic](screenshots/classic.png) | ![Super Pong](screenshots/super-pong.png) |
| **Soccer** | **Basketball** |
| ![Soccer](screenshots/soccer.png) | ![Basketball](screenshots/basketball.png) |

## Features

- 7 variants: Classic, Pong Doubles, Super Pong, Squash, Pelota/Practice, Soccer (Hockey), Basketball
- Play against the computer (Easy, Medium, Hard) or with a friend on one keyboard
- Keyboard or mouse wheel controls (paddle feeling for player 1)
- Windowed or fullscreen, 4:3 or widescreen
- Sounds and window icon are generated in code, no asset files needed

## Installation

Requires Python 3 and **pygame 2.0 or newer** (for the mouse wheel events).

```bash
git clone https://github.com/Gloomsen-SD/PONGtribute.git
cd PONGtribute
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 PONGtribute.py
```

On Windows, activate with `.venv\Scripts\activate` and use `python` instead of `python3`.

### Old Raspberry Pi

On Raspberry Pi OS, the distribution package is often the easiest way:

```bash
sudo apt update
sudo apt install python3-pygame
python3 -c "import pygame; print(pygame.version.ver)"
python3 PONGtribute.py
```

If the version check shows 1.9.x, your system is too old for this script. A newer Raspberry Pi OS will help. Start the game from the desktop.

## Controls

| Key | Action |
|---|---|
| `W` / `S` | Player 1 |
| `↑` / `↓` | Player 2 |
| Mouse wheel | Player 1 (selectable in the menu) |
| `1` to `7` | Toggle menu options |
| `Space` | Start / play again |
| `F` / `F11` | Fullscreen |
| `B` | Widescreen (visible in fullscreen on wide displays) |
| `M` | Sound on/off |
| `Esc` | Back to menu, in the menu: quit |
| `E` | Quit (in the menu) |

Games go to 11. In Practice mode, your wall hits are counted.

## History

The people who made this game possible are honored in [HISTORY.md](HISTORY.md).

## License and notice

The code is released under the [MIT License](LICENSE).

This is an unofficial, non-commercial fan project with no affiliation with Atari. "Pong" and "Atari" are trademarks of their respective owners.
