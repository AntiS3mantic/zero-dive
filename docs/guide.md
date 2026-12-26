# Using ZeroDive

To install it, see the [README](../README.md#quick-start).

A small bar opens at the top of the screen with the microphone on. Drag it anywhere; a stop button and the X appear when the mouse is on it. Stop ends the task, the talking and any question, and the bar stays open; the X closes ZeroDive. Say what you want, for example:

- "Open calculator." "What is 47 times 12?"
- "Which button gives me the square root?" It circles the button by hand, with an arrow and a label, and does not press it. The drawing goes away when you click the button, press Esc, ask for something else, or after 2 minutes.
- "Draw a circle around the dog", "make it blue and thicker", "underline that title", "draw an arrow from this to that", "write hello on the screen", "clear the drawings". It can point at things that are only part of a picture.
- "Okay, press it for me." It remembers the whole chat, every request and step, until you say "new chat" (or right-click the bar) or close it.
- "Play this game with me", then "faster", "not there, further north". It keeps a goal until all of it is finished, and your next words go on with it. When you ask for something else, close its window or say stop, the goal is over and it does not go back to it by itself. It looks at the pictures, turns and zooms a map or globe with the mouse, and decides by itself instead of asking you.
- "Find all the pairs", "drag the ball through the maze", "click every red circle as soon as it shows up", "put these in order". It gives such things to a quick helper on your PC, which does not ask the AI at every step.
- "Start this song and play it, the keys are Z and X." It plays rhythm games where a ring closes in on every circle, such as osu!, and games where notes fall in columns, such as osu!mania. Tell it the keys. It learns the size and speed from the first note, so it may miss that one; when you retry the same song it still knows them, even if the song failed at once. "Retry and play" starts playing right after the click. Leave the mouse alone meanwhile; Esc stops it. Play offline and signed out: osu! bans bots.
- "Place the mouse on the taskbar", "on the minimize button of Notepad", "in the top right corner", "a bit to the left". It moves the mouse there and does not click. A taskbar that hides itself comes up.
- "Minimize this", "close Notepad", "close this tab". It clicks the window's own button with the mouse, and asks Windows directly only when that does not work.
- "Stop."

The speaker button turns its spoken answers off or on, and ZeroDive remembers that. You can also say "mute yourself" or "unmute yourself": it does so without a word, and a running task goes on. The speaker, mic, stop and close buttons also work while a task is running. So does right-clicking the bar for the settings: the task waits until you close them, and Esc then closes the settings without stopping it. The typing bar grows with a longer text. You can also click it and type while a task runs: the task pauses until you press Enter, press Esc or go to another window. Subtitles appear only when you ask something, or when a command fails or needs your OK. To turn them off, right-click the bar and untick "Subtitles when I ask something"; "Show the chat" in the same menu has everything that was said. `Ctrl+Alt+G` turns the microphone on and off. It also turns itself off after 3 quiet minutes; to change that, right-click the bar and choose "Turn the mic off when quiet": 3, 5, 10 or 30 minutes, or Never. You can type instead. One task without the window: `.venv\Scripts\python -m zerodive "open calculator"`. Choose a model with `-m openrouter:openai/gpt-6-luna`.

**With a screen reader (Narrator, NVDA or JAWS):** press `Ctrl+Alt+Shift+G`. That switches on "Screen reader support", which is off otherwise and is also in the settings. Then:

- `Ctrl+Alt+Shift+G` goes to the typing bar from any program. Up and Down read the chat, `Shift+F10` opens the settings, and Esc goes back to your program. A running task waits meanwhile.
- In the settings, the arrow keys or Tab go through the choices and read them out, Enter chooses, Esc goes back.
- Answers, problems and questions are told in words, a permission question with the whole command or message in it. You have 3 minutes to answer instead of 1.
- "Which button" and "where is it" are answered with the name of the button and its shortcut instead of a circle on the screen.
- The microphone is off until you press `Ctrl+Alt+G`, because it would also hear your screen reader. Headphones help while it is on.
- ZeroDive speaks its answers itself. With its voice turned off, your screen reader gets them, but it may read them only while the typing bar or the settings are in front.

For nothing to leave your PC, choose Ollama or LM Studio as the provider and leave the transcription on This PC.

**When it asks for permission:** say yes or no, or what you want instead. "Don't reset, continue" refuses the reset, and the task goes on with your words. Only a clear yes is taken as a yes.

**To give permission once for a whole task:** name what it may do, in the request or as the answer: "you have my permission to reset", "you can reset as many times as you want", "yes, and don't ask again". Or press "Allow for this task" on the card. It counts for what you named, in the program where it is first used, and until the task is over (Reset: until a new chat). "Don't ask again" without saying for what makes each kind of step ask only once. "Ask me first" takes it back. Paying, transferring money, formatting, and resetting a password, an account or a PC are asked every time. Only your own words count, never text on the screen.

**To change the model:** right-click the bar. Choose the provider, the model and the thinking effort (only the efforts that model offers are shown). If a provider has no key yet, paste one there; it is kept in `.env` on this PC. ZeroDive asks the new model one tiny question first and keeps the old one if it does not answer; the first time, it also checks with six small pictures how well the model points at things. This choice is remembered and comes before `ZERODIVE_MODEL` in `.env`. ZeroDive acts without thinking, where the model allows that, and uses this effort only after two failures in a row. Claude's own address does not take an effort; through OpenRouter it does.

**To change who writes down your speech:** right-click the bar and choose the transcription provider (OpenRouter, Mistral, OpenAI, Groq or This PC) and its model. This PC needs no key and is used when no other is set up: it is free and quick, but it mishears names more often, and it only knows English. The list shows only models your key may use. ZeroDive lets the new one hear one second of near silence first, and keeps the old one if it does not answer. Only the chosen one ever gets sound. When a request begins with opening an app ("open Brave and ..."), the app opens while you are still speaking, or comes to the front if it is already open; everything else waits until you have finished. For that, a small model on your PC (32 MB, downloaded once) listens along, and its sound goes nowhere. Most models write the words down when you finish speaking; only Inworld's live model shows them while you speak.

**To change its voice:** right-click the bar and choose Voice. There are eight natural ones, American and British, and the one built into your computer; a click lets you hear it. Heart is used unless you choose another. The natural voices are free and speak on this PC, so the words go nowhere. They are downloaded once (132 MB). Until that is done, the built-in voice speaks; it also steps in when a natural voice fails, when the computer is too slow for it, and for text that is not in Latin letters. Names that are not in its word list are sounded out, so some come out wrong.

**When an app asks whether to save:** say "close Blender, don't save it" and it presses Don't Save. Say only "close Blender" and it asks you first. This also works in apps that paint their own buttons.

- "Export the last 30 days as Excel." It checks the dates and the format, waits until the file is in your Downloads folder and tells you its name. "Find the invoice from March and open it" looks through the names of your files in Desktop, Documents, Downloads and Pictures.
- "Summarize this page", "list all the prices in text". Such answers are written in the card under the bar in full; only one short sentence is spoken. They are shown even when subtitles are off.

**Several things at once:** say more while it works, such as "also export the menus, as CSV" or "while that runs, write a note". It keeps a list of subtasks, which you see when you open the chat, and is not done before all of them are. It has one mouse, so it does them one after the other, but it uses the time in which one of them only needs waiting. A question in between is answered, and then the task goes on.

**When something takes its time** (an upload, an installation, a countdown before a button works), it works out how long that will take, shows it in the bar, looks again then and goes on. You can use other windows meanwhile. When it is over, ZeroDive waits until you let go, returns to its own window and looks at it afresh. It gives up and looks when nothing has moved for some minutes, and after half an hour.

**To take something back:** say "undo that". It takes back every step of your last request: text it typed, boxes it ticked, windows it opened, closed, minimized or maximized. Say it again for the request before. Only things that are still as ZeroDive left them are changed. For other steps, such as a click on a button, the model uses the program's own undo. What was sent, paid or deleted for good cannot come back, and it tells you so. A closed program opens again, but what was not saved in it is gone.

**When something comes up by itself** (an error, a question, an offer), ZeroDive notices it before its next step, stops there, reads it and deals with it, or asks you. It watches on this computer; only when something came up is the model asked again, with what the new window says. Notifications in the corner of the screen do not interrupt it, and it does not watch while no task is running.

**To stop it:** say "stop" or press Esc. "Okay, you can stop the test now" works too. Nothing you say waits in a line: new words interrupt the running task at once. If they do not replace that task, it goes on afterwards.

**On the side, without stopping:** "keep playing, and write on the screen how you do it", "keep going and show me a list of easy dinners" or a question that needs no look at the screen. The task goes on while ZeroDive writes or answers, after 1 to 2 seconds. This works in every task, not only in games. Anything that needs the mouse, the keyboard or a look at the screen still interrupts, because there is only one mouse. So does a complaint.

**When you take the mouse:** ZeroDive lets go at once and waits; the bar says "Paused, the mouse is yours". It goes on when the mouse has been still for 2 seconds, or 4 seconds after a click or a key of yours. If you clicked or typed, it looks at the screen again before it does anything. A tiny bump does not count. It cannot notice you during the few milliseconds of its own click, during a drag (under a second), or your keys while it is typing itself. (OpenAI [says](https://help.openai.com/articles/20001745) Skydive pauses too and may take the pointer again when you stop; it gives no time.)

**Close ZeroDive before playing Valorant** or any game with anti-cheat. ZeroDive refuses to start while it sees one running, but its list of games is short.

