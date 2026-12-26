<h1 align="center"><img src="launcher/logo.png" width="460" alt="ZeroDive"></h1>

<p align="center"><b>Talk to your Windows PC or Mac. It does the task, or shows you where to click.</b></p>

<p align="center">
  <img src="https://img.shields.io/badge/Windows-0078D4" alt="Windows">
  <img src="https://img.shields.io/badge/macOS-new-000000?logo=apple&logoColor=white" alt="macOS, new">
  <img src="https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white" alt="Python 3.13">
  <img src="https://img.shields.io/badge/unit_tests-381%2F381-2ea44f" alt="381 of 381 unit tests pass">
  <img src="https://img.shields.io/badge/OpenDive_tasks-56%2F56-2ea44f" alt="56 of 56 OpenDive tasks in the latest run">
</p>

<p align="center"><a href="#quick-start">Quick start</a> · <a href="#what-you-can-say">What you can say</a> · <a href="#test-results">Test results</a> · <a href="#how-it-works">How it works</a> · <a href="#safety-and-privacy">Safety</a> · <a href="docs/guide.md">Full guide</a></p>

<p align="center"><a href="docs/chimp.mp4"><img src="docs/chimp.gif" width="860" alt="ZeroDive plays the chimp test: it reads the numbers, then clicks the hidden squares in order, from 7 numbers up to 10, without a strike."></a><br><sub>It plays the <a href="https://humanbenchmark.com/tests/chimp">chimp test</a>, where the numbers hide after the first click. This is 7 to 10 numbers without a strike, at real speed. <a href="docs/chimp.mp4">Watch as video</a></sub></p>

<p align="center"><img src="docs/screenshots/guide.png" width="860" alt="Asked how to download the code of a GitHub project, ZeroDive circles the green Code button and says to choose Download ZIP."></p>

ZeroDive is an open-source alternative to [OpenAI Skydive](https://openai.com/blog/meet-skydive) for Windows and macOS. A small bar listens, clicks and types with your real mouse and keyboard, checks every step, and draws on the screen to point things out. It runs on the AI model you choose, including cheap, fast ones.

**We believe it is the closest thing to a real Skydive built as open source so far.** You talk, it acts in the apps you already have open, you can interrupt or correct it at any moment, and it does not say "done" without checking. That is our opinion, not a ranking: we have not run every project side by side. The [test results](#test-results) are there so you can judge.

> **This fork** keeps ZeroDive as a computer-use tool first and adds two opt-in things on top: an **OpenCode Go** provider through the local OpenCode Go bridge (the fast, non-thinking DeepSeek V4.1 Flash, no API key) and a **Generalist bridge** in the bar's settings (off by default) that hands writing, research, code and general questions to **Hermes** or **Codex**. See [Fork additions](#fork-additions).

## See it

| It does the task with real clicks | It asks before risky steps |
|---|---|
| <img src="docs/screenshots/calculate.png" width="430" alt="Asked for 18 percent of 2450, ZeroDive works it out in Windows Calculator and answers 441."> | <img src="docs/screenshots/permission.png" width="430" alt="ZeroDive shows the winget command that would install VLC and asks before typing it."> |

<p align="center"><img src="docs/screenshots/settings.png" width="330" alt="The settings card, with provider, model, thinking effort and transcription."><br><sub>Right-click the bar to change the model, the thinking effort or the transcription</sub></p>

<p align="center"><a href="docs/demo.mp4"><img src="docs/demo.gif" width="860" alt="ZeroDive works by voice in Calculator, Wikipedia, a calendar, a web search and Gmail, where it asks before it sends a mail."></a><br><b><a href="docs/demo.mp4">▶ Watch with sound</a></b> (39 seconds)<br><sub>Real app, real programs. Both voices are generated: your ZeroDive speaks with a natural voice you can choose, not heard in this older video. The picture is sped up to 2x in places, and the mail account is covered.</sub></p>

The screenshots show the real app working in real programs, with DeepSeek V4.1 Flash 1214 as the model.

## What it does

- **Does the task.** Opens apps, clicks, types, fills in forms, and handles windows and tabs, by voice or by typing.
- **Shows you instead.** Circles the button, draws arrows, underlines and writes on the screen, without pressing anything.
- **Checks itself.** Each step is checked, and "done" needs a passed check or a fresh look at the screen.
- **Ignores what is not for it.** Talk to someone else or play a video, and the AI leaves it alone and goes on with its task.
- **Gives way to you.** Touch the mouse and it lets go, then carries on when you stop.
- **Remembers the goal.** "Faster" or "not there, further north" continues the same task.
- **Works with a screen reader, if you switch that on.** `Ctrl+Alt+Shift+G` turns on spoken settings and answers, all from the keyboard. New, and [feedback is welcome](docs/guide.md).
- **Works with your model.** DeepSeek, OpenRouter, OpenAI, Anthropic, Google Gemini, Moonshot, Fireworks, Groq, OpenCode Go (local bridge), Ollama, LM Studio, or any other OpenAI-compatible address.
- **Fork: optional generalist bridge.** Off by default. When switched on, bigger non-desktop requests can go to Hermes or Codex while computer use stays with ZeroDive.

## Fork additions

### 1. OpenCode Go provider (keyless local bridge)

- New provider `opencodego` in `zerodive/models.py`. It talks to the local OpenCode Go bridge at
  `http://127.0.0.1:8791/v1` (override with `ZERODIVE_OPENCODEGO_URL`), which already holds the OpenCode login,
  so there is **no API key to paste**.
- Its default model is `deepseek-v4.1-flash-fast` — DeepSeek V4.1 Flash 1214 **Fast** — with
  `reasoning_effort: none`: the quickest, non-thinking configuration for computer use. This is what
  `.env` selects on this fork (`ZERODIVE_MODEL=opencodego:deepseek-v4.1-flash-fast`), and with no key configured
  anywhere ZeroDive falls back to the bridge automatically when it is answering.
- The model picker lists the bridge's `/models` plus the known fast OpenCode Go models (Fast and base Flash,
  GPT-6 Luna, GLM-5.4, GLM-5.3 Fast, Kimi K3.1 Pro Fast, Kimi K3.2 Flash, MiniMax M4). Thinking efforts for
  DeepSeek V4.1 Flash are `none`, `low`, `high`, `max`; as upstream, ZeroDive acts at once with no thinking and
  only uses the chosen effort after two failures in a row.
- Other providers from upstream (DeepSeek, OpenRouter, OpenAI, Anthropic, Gemini, …) are unchanged and still win
  over the bridge when one of their keys is set.

### 2. Generalist bridge (opt-in, off by default)

Right-click the bar → **Generalist bridge** (the row sits right below the two plates in the settings, showing
`Off · Hermes` or `On · Codex` at a glance). Its page holds everything for this feature:

- **Delegate bigger tasks** — `On` / `Off`. Off by default. With it off ZeroDive behaves exactly like upstream:
  it only controls this computer.
- **Hermes** and **Codex** — each shows whether it is installed on this PC; clicking one makes it the agent,
  marked with a tick.

How requests are routed (`zerodive/generalist.py`):

| Request | Bridge off | Bridge on |
| --- | --- | --- |
| "open Notepad", "click Save", "type hello", "scroll down", "close this tab" | ZeroDive | ZeroDive |
| "what's on my screen?", "which button gives me the square root?", "is Notepad open?" | ZeroDive | ZeroDive |
| "write a cover letter…", "explain…", "summarise…", "compare…", "fix this function…", "what is…?" | ZeroDive | chosen generalist agent |
| "ask Hermes to …" / "ask Codex to …" | ZeroDive says the bridge is off | that named agent |

- Anything that looks like clicking, typing, opening, drawing, searching the web or asking about the screen always
  stays with ZeroDive, so the computer-use path never loses work to a generalist. When unsure, ZeroDive handles it.
- **Hermes** runs as `hermes chat -Q --format stream-json --query-file <tmp>`; **Codex** runs as
  `codex exec --skip-git-repo-check --json --ephemeral --sandbox read-only -C <tmp> -` (prompt on stdin). Both run in
  a throw-away folder, not in your documents. Locations are found automatically; override with `ZERODIVE_HERMES` or
  `ZERODIVE_CODEX`.
- While a delegate works the bar shows `Hermes is answering… Esc to stop` (or `Codex …`), streams its answer when
  subtitles are on, and speaks a shortened, markdown-free version. The full answer stays in the chat card.
  **Esc**, "stop", new words and "new chat" end the delegate's process tree cleanly.
- A delegated turn is added to ZeroDive's chat memory so the computer-use agent still has context afterwards.
  Each delegate call starts fresh (no Hermes/Codex session is resumed).
- Timeouts: 240 s for Hermes, 300 s for Codex. A missing agent, timeout or non-zero exit is shown as ZeroDive's
  usual red failure notice.
- Privacy: with the bridge on, the request text goes to Hermes/Codex and whichever model provider they use. With the
  bridge off (the default), nothing is sent to either.

### 3. Shortcuts: the global summon shortcut (changeable)

- **Default: `Ctrl + Alt + Space`.** Press it from any program to bring ZeroDive up: the bar returns to the top
  centre, takes the keyboard (its typing field is focused, so you can type at once) and the microphone turns on if it
  was off. During a task or a pending question it only brings the bar and keyboard up — it never turns the microphone
  off (that is still `Ctrl + Alt + G`), and never cancels work.
- **Change it:** right-click the bar → **Shortcuts** (first row in the settings) → **click the big shortcut box**,
  then press the new combination. The box itself is the button (hand cursor and hover highlight); there is no
  separate "change" row. While the box says `Press the keys…` the global shortcuts are paused, so the old shortcut
  does not close the settings and `Ctrl + Alt + G` does not toggle the mic. `Escape` cancels.
- **Reset:** once the shortcut differs from the default, a small round **reset arrow** appears to the right of the
  box; clicking it puts `Ctrl + Alt + Space` back and the arrow disappears again.
- Allowed: Ctrl, Alt, Shift or Win with a letter, digit, `F1`–`F24`, Space, Tab, Enter, arrows or punctuation; a
  function key also works on its own. The fixed shortcuts (`Ctrl+Alt+G` microphone, `Ctrl+Alt+Shift+G` keyboard bar)
  and combinations Windows reserves (`Win+L`, `Alt+Tab`, …) are refused with the reason.
- A combination that another program already owns cannot be registered; the page says so and the previous shortcut
  stays active. A successful change is saved as `"hotkey"` in `window.json` and applies immediately, no restart.
- Code: `zerodive/shortcuts.py` (new: parsing, checks, keysym mapping, held modifiers), the `hotkey` listener in
  `zerodive/win32.py` (RegisterHotKey, stoppable and restartable) and `zerodive/mac.py` (Quartz polling),
  `App._summon` / `set_hotkey` in `zerodive/app.py`, and the shortcuts page in `zerodive/panel.py`.
- The settings main page was tidied at the same time: the generalist plate became one row, the thinking-effort note is
  one line, and the whole main page now fits without scrolling (660 px view cap, no scrollbar on the default layout).
  The painted rounded backdrop behind the card (`ink.Canvas` in `zerodive/app.py`) was made tall enough for any page
  (710 units plus margins), so a fully expanded main page stays inside its rounded box and shadow.

### 4. First-action benchmark (triggered from the settings)

- **What it measures:** "work → first action": from the moment a task starts to the moment the first acting line of the
  model's reply is complete and understood (`open`, `click`, `type`, `scroll`, `press`, …). Lines that only steer the
  loop or talk to the user (`look`, `say`, `ask`, `goal`, `ignore`, `done`) do not count; a `press escape` before the
  work does count, exactly as in a real task.
- **Protocol `first-action-v1`:** 4 standard tasks on fixed synthetic Windows screens — open Notepad, click Save,
  type "hello world" into a Name field, scroll a message list — 3 rounds, plus 1 uncounted warm-up request that fills
  the connection and the provider's prompt cache.
- **Each request is the real first turn:** the same system prompt as the agent (`agent.system_prompt`), the screen as
  text built by `agent.describe(...)` and the same user message as `agent.prompt_for`; `think=False` like the agent's
  quick first step. No mouse or keyboard input is sent and nothing is opened, so it is safe on every PC and repeatable
  after a change.
- **Two screen profiles** (the pill beside *Benchmark*, `Screen: Built-in` / `Screen: This desktop`): **Built-in**
  reads `agent.describe(..., others=False)` on the fixed synthetic scenes (a pure model+provider measurement, fully
  repeatable). **This desktop** reads the real front window through UI Automation before every task, exactly like the
  real agent (control-list text of whatever window is in front, no screenshot), and counts that read in the result:
  the summary then shows `screen 0.25 s · TTFT 0.66 s · …`. The four task names stay the same, so on a real window
  that lacks, say, a Name field those rows honestly show `no action`.
- **In the GUI:** right-click the bar → **Benchmark** row (shows `Not run`, `Running… 4/13`, or the last median and
  round count) → the Benchmark page shows the median first action in large type with p90, median time-to-first-token,
  cached prompt share and how many runs produced an action. One blue button runs it (`Run 3 rounds` / `Run again`).
  Every round and task appears live as it finishes; the run continues in the background if you go back to the main
  page, the last finished run is saved to `logs/benchmark.json` and restored at startup. While a real task is running
  the button waits until it is finished.
- **Measured on the development PC (26 Dec 2026, OpenCode Go, thinking Off, 3 rounds):**

  | Model | Median first action | Per round | p90 | TTFT | Valid | Prompt cached |
  | --- | --- | --- | --- | --- | --- | --- |
  | DeepSeek V4.1 Flash (saved choice) | 1.52 s | 1.63 / 1.33 / 1.52 s | 2.44 s | 1.42 s | 12/12 | 95% (46.8k of 49.1k) |
  | DeepSeek V4.1 Flash Fast | 0.67 s | 0.67 / 0.73 / 0.58 s | 0.75 s | 0.67 s | 12/12 | 97% (47.9k of 49.2k) |

  Three live GUI runs of the saved base model gave medians of 1.27 s, 1.35 s and 1.52 s (the last is in the
  screenshots); the Fast run was one live run through the same protocol. Run-to-run spread on one PC is a few
  tenths of a second, so compare medians of whole runs, not single tasks.

- **Desktop profile, measured on the same PC (Fast, 3 rounds, this desktop's front window in Firefox):** scene read
  median **0.25 s**, TTFT **0.66 s**, model part **0.67 s**, total first action median **0.91 s** (p90 0.98 s, 9/12
  actions — the three misses are the "Type in a field" task: the real window has no Name field), prompt cached 76%.
- **Code:** `zerodive/benchmark.py` (new: protocol, profiles, scenes, timing, summary, save/load),
  `App.start_benchmark(rounds, profile)` in `zerodive/app.py`, the Benchmark row, profile pill and page in
  `zerodive/panel.py`, `tests/test_benchmark.py` (17 tests).

### 5. Provider handling and system-prompt caching

- **One system prompt, built in one place.** `agent.system_prompt(model, screen_reader)` is the single source used by
  the agent loop, the cache warmer and the benchmark. Its text depends only on the calibrated coordinate scale,
  swapped axes and screen-reader mode, and it is always the first message; nothing volatile (clock, session, task,
  screen) is put into it. The user message with the task and the screen follows, so the system prompt stays the same
  bytes request after request and remains a cacheable prefix.
- **Cache breakpoints only where they are needed.** `Model._system_message` adds OpenRouter's explicit
  `cache_control: {"type": "ephemeral"}` breakpoint to the system message for `anthropic/*` and `google/gemini*`
  models. OpenAI, DeepSeek, OpenCode Go, Groq and local servers get the plain string (they cache a repeated prefix by
  themselves). If an endpoint refuses the content-part form (HTTP 400/422 mentioning cache/content/system/text),
  `_drop_unsupported` retries once with the plain text, so a picky gateway cannot break a task.
- **Cache warming before the first request.** `Model.prime(system, ttl=240 s)` sends one tiny non-streaming request
  (32 tokens, user message `ok`) whose first message is that exact system prompt, on a background thread: at startup
  after the connection warm-up, after switching the model in the settings, and when the microphone starts while no
  task is running. It is skipped when the same prompt was primed or used within `CACHE_TTL`; a real `stream()` request
  also marks the prompt as warm; a cold cache after the TTL is refilled by the next `prime()`. Network failures are
  swallowed and the agent's timing/thinking state is never touched. Effect: the provider writes the prompt prefix
  into its cache before the first task, and a warm cache that would expire is kept alive.
- **Cached tokens are read from every provider's field.** `prompt_tokens_details.cached_tokens` (OpenRouter, OpenAI),
  `prompt_cache_hit_tokens` (DeepSeek) and `cache_read_input_tokens` (Anthropic-style gateways); the count shows in the
  Benchmark page and in the run logs (`"cached"`).
- **Provider handling on every PC.** The model comes from the saved settings (`window.json` → `brain`), else `.env`,
  else the first configured key, else the keyless local OpenCode Go bridge (short-timeout health check, clean
  fallback when it is down). Saved model capabilities (title, thinking levels, vision, token room) are passed into
  `Model` so switching and startup work without a lookup; a model that rejects the thinking switch or another
  optional field has just that field dropped and is retried (`_drop_unsupported`). The benchmark builds its own
  `Model` from the same captured spec/capabilities, so it runs with the current provider and model without sharing
  the agent's request state.

### 6. Codex subscription through a local bridge (Quick bridge)

- **What it is:** a second brain for ZeroDive that uses the **Codex CLI's ChatGPT login** (your Codex subscription)
  instead of an API key. A local OpenAI-compatible bridge bundled with this fork (`zerodive/codex_bridge.py`, stdlib
  only) listens on `http://127.0.0.1:8792/v1`; it keeps one `codex app-server` child alive and runs each chat
  completion as a fresh ephemeral, read-only, tool-free Codex thread (`isolatedDynamicTools`, no shell, no files, no
  inherited tools), streaming its text back as ordinary OpenAI SSE chunks. It is separate from the Generalist bridge:
  that one still hands non-desktop requests to the Codex CLI; this one lets Codex be ZeroDive's own model.
- **First install is one button:** right-click the bar → **Provider** → **Codex subscription** → the Codex bridge page
  shows *Not connected yet* and a blue **Quick bridge** button. Clicking it checks that the Codex CLI is installed
  (`npm install -g @openai/codex`) and signed in (`codex login`), starts the bridge if it is not running, loads the
  models your subscription offers (9 on this PC: GPT-6.1 Terra, GPT-6.2 Sol, GPT-6.3 Astra, …) and turns into
  **Choose a Codex model**. The page names the exact command to run when something is missing. Once a Codex model is
  chosen it is saved like any other model (`window.json` → `brain`), the bridge starts automatically at the next
  launch, and the effort buttons come from the model's own levels (low … max; there is no "none", so Codex models
  always think a little and quick mode is not used).
- **What was verified live:** Quick bridge → ready → models list → choose GPT-6.1 Terra → answer + vision
  calibration (12 synthetic pictures, data-URL JPEGs) → saved model. Through the same bridge, `Model.stream` works
  unchanged (SSE, usage, cached-token fields), and a 1-round synthetic benchmark gave 4/4 valid actions, median
  1.44 s (GPT-6.1 Terra, low effort); the desktop profile gave 10/12 valid, median 1.80 s.
- **Limits:** Codex via app-server is slower than the Fast DeepSeek variant (about 1.3–1.8 s to the first token,
  warm-up ~3 s) and bursts of requests can make the Codex backend reconnect (the app-server retries by itself;
  "Reconnecting… 1/5" notices are ignored by the bridge, and a long burst showed rare ~53 s outliers in the
  benchmark). It is a good quality/subscription option, not the fastest brain for rapid automation. Remote image URLs
  and non-chat roles are rejected with a clear 400.
- **Run it as a general local bridge** (for any OpenAI-compatible client): `.venv\Scripts\python -m zerodive.codex_bridge`
  prints the URL and serves `/health`, `/v1/models`, `/v1/chat/completions` until Ctrl+C. Port/address overrides:
  `ZERODIVE_CODEX_BRIDGE_PORT`, `ZERODIVE_CODEX_URL`, `ZERODIVE_CODEX` (CLI path). Code: `zerodive/codex_bridge.py`,
  the `"codex"` provider row and model list in `zerodive/models.py`, the bridge page and Quick bridge check in
  `zerodive/panel.py`, startup auto-start and shutdown in `zerodive/app.py`, `tests/test_codex_bridge.py` (14 tests),
  `tests/test_codex_provider.py` (10 tests).

### 7. Faster first actions without a live model (observer, proof reuse, prompt)

This is the "Skydive-style harness" step that works with ordinary stateless chat models; a realtime model session
would be the next step. Everything here is safe by construction: the observer never sends input, and the runner's
own checks stay in charge.

- **Live screen observer (`zerodive/live.py`, `SceneStream`).** While a task runs, a background reader reads the
  front window's controls at a few hertz on its own control-only reader (no screen capture), independent of the
  agent's reader. Every snapshot records when its read began and ended. The loop calls `invalidate()` whenever an
  action starts or ends (and after settling), and `latest()` hands out a snapshot only if its read *began after* that
  point and ended recently (`MAX_AGE` 0.9 s); otherwise the loop falls back to its normal fresh read, so the observer
  can only save time, never feed a stale or mid-input screen. It pauses between tasks and resumes with a fresh
  epoch. Enabled by default in the app (`ZERODIVE_LIVE=0` in `.env` turns it off); direct `Agent(...)` constructions
  in tests keep it off unless `live=True`.
- **Proof-scene reuse in the runner.** The runner already reads the screen to prove an action (reaction polling,
  waits, typing read-back). It now remembers that read (`Runner.proof`) and `Runner.look(prefetched=…)` reuses it
  (or the observer's newer snapshot) for the next model turn when it is fresh (≤ 1.2 s), readable, still the window
  in front, not a never-warmed browser tree, and the user did not touch mouse or keyboard (`hands.meddled`). In the
  common "action was just proven" case this removes a second, identical UI Automation read (about **0.35 s** per
  turn measured on Firefox here, 57 controls; some windows read in ~0.25 s or take up to the 1 s timeout).
- **No extra read for `expect` proof.** `Runner.is_news(action, scene)` uses the scene that proved the expectation
  instead of reading the screen a second time, and `Result.scene` carries it.
- **Prompt: start with the action, plan by name.** `SYSTEM` now says: begin with the first action the task needs;
  never open with `press escape` or `look` unless a dialog/menu/window is in the way, the user asks, or pixels are
  needed; put every step you are sure of in the same reply when names and keys are enough; use `expect` to prove a
  known outcome. A refused `look` ("look brings nothing new" / no vision) now also clears the image intent, so it
  cannot trigger a pixel settle or another screenshot by itself.
- **Measured here (Fast, this PC):** observer cycle on a 57-control Firefox window ≈ 0.45 s (read 0.35 s + 0.10 s
  pause), first snapshot ~0.55 s after a task starts; after an invalidation the next valid snapshot is ready in
  ~0.45 s, and when it is not ready the loop reads directly. Desktop-profile benchmark: 0.25 s scene + 0.66 s TTFT =
  **0.91 s median** first action (synthetic profile: 0.67 s). The remaining lower bound with stateless chat models
  is one inference per new screen state: a state Skydive-class 0.2–0.4 s reaction needs a live/realtime model session
  that is fed the screen continuously; `SceneStream` is the piece a later `LiveBrain` would plug into.
- **Tests:** `tests/test_live.py` (17 tests: observer staleness/pause/error isolation/own-reader cleanup, proof and
  stream reuse rules, refusal handling, prompt rules, agent wiring). Code: `zerodive/live.py`, `zerodive/runner.py`
  (`_noted`, `look(prefetched)`, `is_news`), `zerodive/agent.py` (`_start_live`, `_do`, `_loop`, `SYSTEM`),
  `zerodive/eyes.py` (`Eyes(screen=False)`), `zerodive/app.py` (passes `live=` to the agent).

### Fork layout

- `git remote -v`: `upstream` is `https://github.com/ZeroTheGOAT/zero-dive.git`. This working copy is a local fork;
  add your own GitHub repository as `origin` when you want to push it.
- Added/changed files: `zerodive/generalist.py`, `zerodive/shortcuts.py`, `zerodive/benchmark.py`, `zerodive/live.py`,
  `zerodive/codex_bridge.py` (new), `zerodive/models.py` (OpenCode Go + Codex subscription providers,
  `_system_message`, `prime`, cached-token parsing, `_drop_unsupported` fallback), `zerodive/agent.py`
  (`system_prompt`, `describe(..., others=)`, live observer session, prompt speed rules), `zerodive/runner.py`
  (proof-scene reuse, `is_news` scene), `zerodive/eyes.py` (`Eyes(screen=False)`), `zerodive/panel.py` (single-row
  bridge entry + bridge page, shortcut page, Benchmark row + page + profile pill, Codex bridge page + Quick bridge,
  keyless provider rows), `zerodive/app.py` (routing/hand-off, summon shortcut, hotkey re-registration,
  `start_benchmark`, `_prime_prompt`, Codex bridge auto-start/stop, `live=` agent flag), `zerodive/win32.py` +
  `zerodive/mac.py` (configurable, stoppable hotkey listener), `tests/test_generalist.py` (63 tests),
  `tests/test_shortcuts.py` (74 tests), `tests/test_benchmark.py` (17 tests), `tests/test_prompt_cache.py`
  (14 tests), `tests/test_live.py` (17 tests), `tests/test_codex_bridge.py` (14 tests),
  `tests/test_codex_provider.py` (10 tests), `.env.example`, `README.md`, `docs/guide.md`.
- Tests: `.venv\Scripts\python -m pytest -q tests` (643 tests: 434 upstream + 209 fork).

## Quick start

### On a Mac

Paste this into Terminal, then follow [the short Mac guide](docs/mac.md):

```bash
curl -fsSL https://raw.githubusercontent.com/ZeroTheGOAT/zero-dive/main/mac/install.sh | bash
```

### On Windows

You need Windows, [Python 3.13](https://www.python.org/downloads/) and an API key from one provider, or a local model.

```powershell
git clone https://github.com/ZeroTheGOAT/zero-dive.git
cd zero-dive
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env
```

1. Put one key in `.env`. DeepSeek or OpenRouter is the cheapest start. Voice works without a key: a small free model then writes down your speech on your PC (32 MB, downloaded once). A transcription service, chosen by right-clicking the bar, hears names and accents better.
2. Check everything: `.venv\Scripts\python -m zerodive doctor`
3. Only for a model set in `.env`: `.venv\Scripts\python -m zerodive calibrate`. Models chosen in the window are checked by themselves.
4. Double-click `ZeroDive.exe`. Keep it in this folder; for the desktop or taskbar, make a shortcut to it or pin it. `launcher\build.cmd` builds it again from [its source](launcher/ZeroDive.cs).

> [!WARNING]
> Close ZeroDive before playing Valorant or any other game with anti-cheat.

## What you can say

| Say | What happens |
|---|---|
| "What is 47 times 12?" | Works it out and tells you |
| "Which button gives me the square root?" | Circles it, and does not press it |
| "Okay, press it for me" | Presses it |
| "Draw a circle around the dog", "make it blue and thicker" | Draws on the screen, then changes the drawing |
| "Close this tab", "minimize Notepad" | Clicks the window's own button |
| "You can reset as many times as you want" | Stops asking about that step for this task |
| "Don't reset, continue" | Skips that step and goes on |
| "Stop", or press Esc | Stops |

`Ctrl+Alt+G` turns the microphone on and off. The [full guide](docs/guide.md) has everything else.

## Test results

Measured on one Windows PC on 24 December 2026; the unit tests ran again on 26 December. ZeroDive passes nearly all of its tests, and the misses are shown too.

| Test | Result |
|---|---|
| Unit tests | 381/381 |
| [OpenDive](https://github.com/elreco/opendive)'s 56 published desktop tasks, real model | 55/56, then 56/56; median 4.8 s |
| [Opensky](https://github.com/saadkamal/opensky/blob/main/docs/desktop-benchmarks.md)'s 23 everyday tasks, real model | 17/22, then after fixes 20/23 and 19/23 |
| Clicking 100 web buttons by name | 100/100 |
| Typing into 20 fields, with Hindi, Japanese and emoji | 20/20 |
| Giving way when someone takes the mouse | 14/14 |
| Closing and arranging windows and tabs with real clicks | 23/23 |
| Drawing on a picture, real model | 7/7 |
| Whole voice path, synthetic Indian voices | 86/96 sentences exact |

The OpenDive and Opensky tasks were also used to find and fix mistakes in ZeroDive, so expect a little less on new ones. ZeroDive has not been run on OSWorld, the test OpenAI uses for Skydive. [All results, how they were measured, and how to run them](docs/benchmarks.md).

## How it works

Skydive streams video so the model notices changes. ZeroDive lets the PC notice them instead, and sends a picture only when the PC's own answer is not enough:

1. Windows tells ZeroDive the name and exact position of each button and field. That goes to the model as text, without a screenshot. A screenshot is only the fallback: when the app reports nothing, steps keep failing, the model asks to look, or you repeat a request or say it went wrong. The next request starts with the text again. `ZERODIVE_VISION=always` in `.env` sends one at every step.
2. The model writes the whole plan in one reply, using names, even for buttons that are not on screen yet.
3. Each line runs as soon as it is written. ZeroDive waits for the button, acts, and checks the result itself.
4. The first failed line stops the plan, and the model gets the new screen and the reason.
5. "Done" is accepted only after a passed check or a fresh look at the screen.

## Safety and privacy

- It asks before things like Send, Delete, Pay, Install or Submit, and before typing into a command window. It recognises these by words and app names, so it can miss some.
- Names and contents of controls in the front window, titles of other open windows and sometimes a screenshot of the front window go to the model provider you choose. Your speech goes to the transcription service you choose, or stays on your PC when you choose none.
- Screenshots and sound are never saved on your PC. `logs/` does keep a text record of what you said and what it did.
- Keys you add are kept in `.env` on your PC.

[The full list](docs/safety.md#safety-and-privacy)

## Limits

- Windows only, and tested on one PC with one screen.
- Slower than Skydive at things that move, such as games and video: each look and decision takes about 2 seconds.
- Voice is English only, and has not been tested with real people, accents or a noisy room.
- It cannot control programs running as administrator.

[More limits](docs/safety.md#limits)

## Contributing

Bug reports and pull requests are welcome. The most useful reports say what you asked, which app and model you used, and what happened. `logs/` can help, but it holds what you said and typed, so read it before sharing.

```powershell
.venv\Scripts\python -m pytest -q tests
```

The tests in `bench/` use the real mouse and keyboard; see [how to run them](docs/benchmarks.md). [DESIGN.md](DESIGN.md) has the research behind ZeroDive.

## License

[MIT](LICENSE)

---

ZeroDive is an independent project and is not affiliated with OpenAI.
