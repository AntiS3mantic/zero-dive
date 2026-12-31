# Saved workflows

A named workflow keeps notes and one job on this computer. Use typed commands in the ZeroDive bar or terminal while it is idle. Ordinary requests, voice drafts and the benchmark adapter do not create a workflow. The feature needs no additional provider or API key.

## Try it

```text
/remember trip destination = Kyoto
/remember trip transport = Train
/pin trip destination
/work trip Check the open itinerary for my saved destination and report the departure time.
```

Use `/recall trip` to inspect the saved request, status and notes. To find one note, type `/recall trip train`. Enter the same label again with `/remember` to replace its value. A completed workflow can accept a new job with the same name and reuse its notes.

| Command | Effect |
|---|---|
| `/workflows` | List saved names and job status. |
| `/remember trip label = value` | Save a user note with a UTC timestamp. |
| `/pin trip label` or `/unpin trip label` | Change which facts appear first. |
| `/recall trip` | Show the local record. |
| `/work trip request` | Store a request and start work. |
| `/resume trip` | Reopen an unfinished job and inspect the current screen. |
| `/forget trip label` | Delete a single note. |
| `/forget trip` | Delete the notes and the job for this name. |

Names accept 1–40 ASCII letters, digits, underscores and dashes, starting with a letter or digit. Each workflow can hold 60 notes. The model receives a summary with pinned notes first and newer notes first within each group. Individual lines are limited to 300 characters and the summary to 1,500 characters. Review long notes with `/recall`.

## After an interruption

Return to the relevant application, then type `/resume trip`. ZeroDive reloads the request, subtask checklist and up to 12 recent action summaries. It asks the model to inspect the current screen before choosing the next step. It does not restore previous permissions, screenshots, key sequences, coordinates or an executable plan. A recognized time limit still runs from the original start.

If an earlier input or final submission might have reached the app, ZeroDive pauses before the model runs. Inspect the app's records yourself. Only when it is safe to continue, type `/resume trip checked`. That acknowledges the review. Recognized final actions of the same kind, such as a second **Pay**, remain blocked during recovery. Similar actions with different labels or shortcuts can be harder to identify. A stopped workflow cannot reverse an input that already took effect.

A completed or denied job cannot be resumed. An interrupted job that received a clarification needs a fresh request because replies are excluded from the workflow database. If the original deadline has passed, check the outcome before discarding the old job or choosing a new name.

## Storage and sharing

The file `.zerodive-workflows.sqlite3` lives in your home directory. It is a local, unencrypted SQLite database. Anyone with access to that file can read it. Keep passwords, payment details, personal records and other secrets out of requests and notes. Checks for likely secrets are incomplete.

A saved job includes your request, times, status, subtask descriptions, action names and outcomes, and the kinds of recognized submissions. Subtask descriptions and requests can contain sensitive text. The database does not record raw screen captures, page contents, model replies, or the arguments of input actions. Notes remain until deleted. Starting a new chat clears temporary context and leaves named workflows intact.

Running or resuming a job shares the relevant summary and task with the configured models. Normal [chat, logging and provider behavior](safety.md) applies. Deleting a workflow leaves previous logs, chat messages and any provider copies unchanged.

## Implementation

The note ordering and summary limits adapt [Personal Agent OS Voice Inbox's note store](https://github.com/coderexpert123/personal-agent-os/blob/9cad5c6e12dd3ac5ce0ab218be8855766f8ebc55/projects/voice-inbox/src/thread-notes-store.ts). ZeroDive uses a local name for each workflow and its own input runner. Each checkpoint changes a revision. An obsolete writer cannot overwrite a newer or deleted job. The [third-party notices](../THIRD_PARTY_NOTICES.md) include the upstream license.
