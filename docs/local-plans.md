# Verified local actions

Say what to watch, what to do, and how to tell when each part worked. For example, “Watch both rows for 30 seconds. When each is ready, click Record for that row once and check that its confirmation appears.” Keep the relevant controls in the foreground. Press Escape to stop.

The model can prepare a short plan in advance. ZeroDive reads the foreground controls locally, tests the conditions together and sends one input at a time. It can react to the second signal while the first confirmation is pending. The model receives the result after the plan finishes or stops. This reduces model round trips for predictable actions. There is no guaranteed reaction time.

## Action language

The model can still use a single `when` command for one action. For one to eight independent events with confirmations, use the following form on one line.

```text
when all 30s #1 = "Ready" click #2 verify "A recorded" | #3 = "Ready" click #4 verify "B recorded"
```

Each clause has a condition, one action and a distinct positive check. Here `#1` and `#3` are the status readings on the original list, and `#2` and `#4` are the two buttons. The clauses can run in either order. The vertical bar separates independent clauses. A bar inside quotes is literal text.

- **Conditions** can use a new exact name, `gone "Loading"`, `#4 changes`, `#4 = "Open"`, `#4 contains "part"` or a numeric comparison such as `#4 > 64.50`. Presence and disappearance need a baseline. Equality and thresholds test the current reading, so they can fire immediately. Use a dedicated value when a row contains several numbers.
- **Inputs** can click one visible control or type a single line in an identifiable edit field or combo box. Use an exact name or a listed number. Add `by "Unit A"` to constrain the row. A plan of this kind cannot run generated code (see [quick programs](#quick-programs) for that), press arbitrary keys, use coordinates, open a different application or grant itself permission.
- **Checks** can name an exact new line, such as `verify "A recorded"`, optionally scoped with `by "Unit A"`. They can also check a control value or state using `verify #2 = "45"`. A result already on screen before the action cannot establish that it worked. Use the result that matters to the request. A typed amount alone cannot prove an order was placed.
- **Time** is bounded to 1–120 seconds per plan. The runner checks the deadline before inputs, including after an approval delay. A slow accessibility read or user prompt can delay the return to the model. Repeating the same reaction cannot extend its deadline or fire it a second time in the same task.

For example, a local fill while a form is open might look like this.

```text
when all 15s "Entry enabled" type "Quantity" "45" verify "Quantity" = "45"
```

## Quick programs

For several steps with decisions in between, the model can write a short program that runs on this PC. It reads the foreground controls many times a second, so it can act in moments that pass before another model reply would arrive.

```text
quick 40
def ready():
    b = find("Reserve", by="Room B")
    return b and b.enabled and number("Price") <= 40
if until(ready, 35):
    final("Reserve", ready, by="Room B")
end
```

- **Language:** a small part of Python, checked before anything runs. It has no imports, files, network, classes or `try`. It ends after 1 to 120 seconds, or after one second of computing without reading the screen. A program that was cut off does not start.
- **Inputs:** each click, key and entry goes through the same runner as a single step, with its permission questions and your instructions. Esc, taking over the mouse, a new request or another window in front ends the program. It cannot type or run commands in a terminal.
- **Final steps:** buttons recognized as sending, ordering, paying, confirming, cancelling or deleting need `final` with a check. The check is read again directly before the click, also after you answered a permission question. A program can press each such button once per row. A button with an unusual name may not be recognized.
- **After it:** the model gets the inputs that were sent, the program's notes and the new screen.

A program needs a window whose controls can be read. Pictures and games use other tools.

## Verification and recovery

A targeted field replacement needs a whole-value readback. Equivalent numeric formats such as `64.5` and `64.50` can agree. Signs, currency, percentage marks and leading zeros in identifiers matter. ZeroDive can reconcile an ISO date and a slash date with an unambiguous day. It avoids guessing ambiguous month and day positions. A field may also change capitals, add separators or a currency, or complete a name, such as 5551234567 to (555) 123-4567 or Kyoto to Kyoto, Japan. Password fields cannot be read back, so ZeroDive reports that and goes on. Ordinary editing in documents still supports partial insertion.

A failed `expect` stays open until a matching check succeeds or the task is replaced. If a plan stops, check the result of any possible input before doing anything else. Use `expect "A recorded"` or the corresponding field check on the same screen. If it remains uncertain, report that clearly. A repeated success claim cannot clear the failed check. The same result in more words can, such as “Changes saved” for “Saved”, and after a reminder so can other new text on the screen. A fresh user request starts a new task.

The runner also checks tracked fields again before recognized final actions and remembers attempted submissions within the task. Duplicate prevention uses the window, visible action label and row context. It cannot identify every equivalent action across different screens or custom controls. The same button works again when it is there for something else, such as the next message or the next item. Repeating exactly the same action may require a fresh request.

For work that can span a restart, use a [named workflow](workflows.md). A restart preserves a summary of progress. A new observation and decision are required before continuing a local plan.

## Watching changes

A single wait can last up to 50 seconds. It ends when something new comes up, including something that appeared while the model was still writing, and tells the model what it was. For a request that waits for an event, the model is also shown what already said so on the first look, so that a door that was open from the start is not taken for one that has just opened.

During timed work, ZeroDive samples readable controls between model replies, while waiting for streamed text and while running local plans. It keeps up to 64 recent changes in memory for the current task and window. Up to 12 changes from the last 10 seconds can appear in a prompt. The tracker counts repeated messages, keeps changing numeric readings and ignores ordinary clock ticks. It omits editable fields. A prompt treats these observations as history. The current screen still decides whether an action is possible.

An explicit request such as “Finish within 30 seconds” gives the runner a time limit from the start of the request. The model sees the remaining time and the previous reply's startup time when available. Waits and local plans use the shorter time limit. The runner checks the limit before starting a new action and after permission prompts. It can finish checking and reporting results after the limit. An input already underway can run past the limit.

The time parser handles a single unambiguous relative limit in seconds or minutes, up to an hour. It leaves conditional deadlines such as “within five seconds after it appears” to the model. A requested delay such as “wait 10 seconds” does not set a deadline.

Visual waits can reuse an unseen thumbnail from the same foreground window and region for up to 100 ms. Input checks and model screenshots still request fresh pixels. Direct screenshot capture reads only the requested area when possible.

## Optional models

Set either of the following lines in ZeroDive's `.env` using an available provider and model, then restart the app. The main model continues to choose actions.

```dotenv
ZERODIVE_PLANNER_MODEL=ollama:your-planner
ZERODIVE_MESSAGE_MODEL=ollama:your-message-model
```

- **Planning** uses a separate connection for longer tasks. By default the existing background planner uses the main model where supported. A configured planner can be a different model. It sees the task, steps, screen context and any supported current image. Notes are ignored after 15 seconds, a change of task or a change to the observed controls. A new planning call needs at least two seconds left.
- **Message matching** is off by default. When configured, the main model can request a read-only wait such as `wait message 20s "Mira has reached the station"`. The watcher looks for new visible text in the original window. The configured model receives the criterion, up to eight candidate texts at a time and short adjacent labels. It receives no screenshots. There are at most eight classification calls per task. Only a candidate number is accepted. ZeroDive checks that the candidate is still visible, discards remaining actions in the reply and looks again. The main model must verify the sender and meaning. A match alone cannot prove success or send a reply.

Both settings can share sensitive information with the chosen providers and incur additional charges. Nearby text may concern other people. Use only providers suitable for the content. Keep message matching off when you only need exact text or numeric conditions.

## Limits

The model chooses when to use a plan and what evidence to require. Use it for independent reactions on one stable screen. An ambiguous target, incomplete control list, changed window, changed request, missing verification or user takeover can interrupt the plan. A signal that disappears between reads or before the final input check can be missed. Actions already sent cannot always be undone. Screen reading and model sharing follow the [normal privacy settings](safety.md).

## Tests

From the project root, run the focused fake-screen and model-loop tests with the project's Python environment.

```powershell
.\.venv\Scripts\python.exe -B -m pytest -q tests/test_verified.py tests/test_local_plan.py tests/test_observation.py tests/test_quick_programs.py
```
