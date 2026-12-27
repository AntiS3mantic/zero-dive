# Learning a game by playing it

ZeroDive can work out a game by itself, write a skill for it, and get better round by round. This is separate from the voice bar for now: it is started from a terminal.

```powershell
.venv\Scripts\python.exe -m zerodive.learn "dino game" --window Chrome --rounds 10
```

- `--window` is a part of the title of the game's window. Without it, click the game within 5 seconds.
- `--rounds` is how many rounds it practises, 1 to 50.
- `--play` plays one round with what it knows, without the AI model.
- `--list` shows what it has learned.

Press Esc to stop. The best version so far is kept.

## What it does

1. It looks at the game once and works out the rules, the goal and where the score is.
2. The AI model writes a skill. The PC then plays with it by itself, many times a second.
3. After each round it reads the score and looks at the last moments, to see where points were lost.
4. It changes one thing and plays up to three rounds with it. The change stays only when it scored better by more than luck. Otherwise it goes back.
5. The best skill is saved in the folder `skills` on this PC. The next practice starts from there.

## What a skill can do

A skill is a list of rules made of fixed blocks: find things by colour, size, place and movement, then tap or hold a key, click, point or steer. It is not a program. It cannot open anything, use Esc, Alt, Ctrl or the Windows key, or act outside the window of the game. For aim trainers it chooses between the ways to aim that ZeroDive already has.

## Limits

- Single-player and offline games only. It refuses when the AI model sees other players or a ranked mode, or when a game with anti-cheat is running. Do not rely on that alone.
- It needs a score on the screen after each round, and a way to start again.
- It finds things by colour. Games where everything looks alike, or that need planning, such as Tetris or chess, are beyond these blocks.
- Every change needs the AI model, so practice costs a little. Screenshots of the game go to that model and are not saved.
