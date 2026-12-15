# hq-tv

The Samuel HQ dashboard for a TV, an iPad, a phone, or a monitor. The current production
surface is `TV14-board.html`. It is served by `home-server/boardd`, which curates a
small JSON view from Samuel HQ and exposes the alarm contract. Monday connects directly to
the page over her local websocket.

- `TV14-board.html` is the default board at `/` and has no build step. `TV13-live-board.html` is available by name for older setups.
- `index.html` is the earlier standalone dashboard and alarm prototype.
- The private brain is never served as a directory. `boardd` returns only the fields the
  board knows how to display.
- The locked noir design in `DESIGN-LOCK.md` applies to the live surface.
- `app-bundle/SamuelHQ.swift` is the native macOS shell installed as `Samuel HQ.app`.
  It starts the local services and hosts the board in a real AppKit window.

## Monday in the room

Watch [How Monday works](docs/room-guide/how-monday-works.mp4) for a narrated walkthrough from wake phrase to TV screen, including how to add and test a new voice command. The [editable video source](docs/room-guide/source/README.md) renders locally on macOS.

Open Samuel HQ.app on the host Mac. The native window contains the [local board](http://127.0.0.1:9770/).
The clock stays on the board between requests. The Mac app remembers an explicitly
chosen screen and otherwise prefers an attached external display. Reload starts the board service and checks the voice helper. HQ also checks the helper every 15 seconds while the window stays open. Replies appear on screen by default.

| Say | Screen result |
| --- | --- |
| “Hey Monday, what's my name?” then “Make it bigger” | The visible text grows in place. Say “Undo that” to reverse the last display change. |
| “Focus on” followed by a visible label | Highlight a matching heading or row on the current screen. |
| “Turn this into a checklist” | A short read-only Sol Low turn can rewrite a public answer while you keep reading it. |
| “Hey Monday, what time is it?” | A large live clock displays digits. A clock request while Codex works keeps the current result visible. |
| “Hey Monday, text Alex and Jordan saying I’ll bring the camera. Draft it first.” | A private draft shows each recipient and the exact message. Correct a name, address or wording, then click **Send message** or say **“Hey Monday, send this message”** while that revision is on screen. Multiple recipients get separate iMessages. |
| “Hey Monday, explain why fog forms.” | A preliminary local explanation can appear while Codex prepares its answer. The activity line follows actual Codex events. |
| “Hey Monday, make the title shorter.” during a request | The TV shows the active request, elapsed time, current step and a numbered queue with the words Monday heard. Three can wait by default. |
| “Hey Monday, what skills do we have installed?” | A searchable native catalog from this Mac’s Codex skills registry. Filter by package or status. |
| “Open installed-skills.html” after waking Monday | Opens that existing room document inside the dashboard. Generated HTML previews show the authored content and styles in an isolated reader. |
| “Hey Monday, graph apples ten, oranges twenty, and pears eight” | Chart the supplied counts immediately, then refine the result with Codex. |
| “Hey Monday” while Codex works | Listen for the cue, then say the next request. The current answer continues and the next request appears in the queue. |
| “Hey Monday, previous result” or “Next result” | Browse up to six recent results. Ask about the selected one. Close out or turn on Privacy to clear the local display history. |
| “Visualize it” after a result | Draw the displayed values as cards, a provider breakdown or bars for comparable numbers. The catalog reports enabled skills without usage rankings. |
| “Hey Monday, switch to fast mode” | Check support on the selected model. While busy, apply a supported choice to the next request. |
| “Hey Monday, update yourself to wait 12 seconds after the wake word” | On a Mac with the updater installed, propose the setting, check a copy, restart and verify the screen. |
| “Hey Monday, roll back your last update” | Recheck and restore the previous change if the affected files still match. |
| “Close out” | Dismisses the current result or cancels an in-flight answer without another wake phrase. |
| “Just deactivate the mic” | Releases the microphone until you choose **Turn mic on**. The board and typed questions stay available. |
| “Hey Monday, pull up my finances” | The clock stays in view as the dashboard opens Finances. Overview, Activity and Accounts use the current connector response. |
| “Hey Monday, show my accounts” | Switch the open Finances scene to Accounts. |
| “Hey Monday, make a three-step checklist for packing my camera bag” | A Codex checklist. Say “check off step two” while it is open. |
| “Hey Monday, compare a tripod and a gimbal for an interview” | A comparison card. |
| “Hey Monday, show my saved cards” | Recent general answers stored on this display. |
| “Hey Monday, catch me up” | The current brief with dates for the source records. |
| “Hey Monday, check my Gmail inbox” | A temporary sourced card when the connected account answers. |
| “Hey Monday, which MCPs are connected?” | Configuration and sign-in status, including untested local servers. |
| “Hey Monday, show my recent credit card purchases” | Up to five posted purchases from linked credit cards in Codex Finances. |

Ask Monday accepts the same requests with the keyboard. Saved holds general cards on this
display. Purchase activity and connected-app results are transient. Privacy mode hides
assistant content on the screen.

On the first purchase request, choose **Review access** and **Use “Approve for me”**.
This enables reviewed, read-only requests from Monday on this Mac. The board retries
the request. Codex enforces the connected account's own access. Each subsequent
question queries Finances again and the board shows its data date and coverage.
**Turn off room access** revokes the local preference.

For a manual snapshot, explicitly say “Show my imported card purchases”.
Only that view offers **Import card CSV** for USD Apple Card and Chase exports.
Private purchase rows stay out of Saved and Codex room conversation history.

### Talking to Codex

**Model, Reasoning and Speed** show the configured defaults on the dashboard and the actual selection on a routed turn. “Hey Monday, what reasoning effort are you using?” reads the configured choice. In Fast or automatic mode, eligible short questions on 6.3 Astra can run on 6.2 Sol Low. Say “Hey Monday, use standard speed” to keep requests on the selected model. Fast and Ultra describe separate settings.

When Codex holds the original room open, Monday can continue its history in a separate Monday on TV chat. The original stays available in Codex. If a request fails, related waiting commands are cleared. Say “Hey Monday” before asking again or say “Close out” to return to the board.

**Listening** means you can keep talking without repeating “Hey Monday”. The countdown renews after each answer, normally for 45 seconds. The live meter follows mic levels and the words are provisional. A finished phrase can run a command. Say “Close out” to end the conversation or “Deactivate the mic” to stop capture. When the wake prompt returns, say “Hey Monday” again.

Ask a question, then ask a follow-up in the room conversation. Monday displays replies on screen by default. The clock dashboard or the previous answer stays readable while the next general result is pending. The TV shows the model
reported by Codex, progress as it arrives and tools reported for that turn. A generated
image appears with its filename when the local room provides a preview. Try:

- “Hey Monday, which models can I use?”
- “Hey Monday, switch to Terra in fast mode.” Or say “use automatic speed” to request Fast only for simple questions on eligible models.
- “Hey Monday, what skills are available?”
- “Hey Monday, which MCP servers are connected?”
- “Hey Monday, compare two ways to light a portrait.” Then say “Turn that into a three-step checklist.”

Say “next page” or “previous page” while a longer catalog is on the screen.

Watch the [short Finances demo with sample data](docs/reviews/room-voice/finance-scene-demo.gif). Samuel HQ.app uses the Mac’s built-in WebKit. Playwright is used for developer tests.

If Codex asks to perform an operation, read its details in Samuel HQ.app. **Allow once**
and **Deny** apply to that single request and disappear when it expires. The browser
preview can display the request. Use the native app to respond. Privacy mode hides the
turn. The board keeps room answers, tool details and decisions out of its Saved list.

## 217PM bookings and recent work

The opening tile polls the local board service at `/api/217pm-bookings` every minute
and when the window comes back into view. It shows new inquiries, the next confirmed
shoot in Eastern time, and when the private studio last answered. Open studio uses
the normal browser for owner sign-in. A failed or stale read hides the booking counts.
Privacy hides the shoot date, title, inquiry type and recent project details.

Systems & projects and Idea Lab open the existing Mac workspaces through
`POST /api/open-workspace`. They get a tile when spending data is unavailable.
Recent updates uses dated notes from the HQ feed in place of the recurring-charge
tile when its money source is missing or stale. Both money tiles return when their
source has current data.

The fixture checks in `tests/bookings_browser.py` cover desktop, small laptop and phone
sizes in Chrome and WebKit. Run them with the Monday daemon's Python environment
after installing the Playwright WebKit browser. The checks use intercepted browser
requests and sample records, including for the studio and workspace buttons.

## Live-board verification

The static suite guards design tokens, safe alarm rendering, honest failure states, semantic
alerts, and reduced motion. The browser suite launches Chrome against real `boardd`, tests
the alarm HTTP contract, simulates API failure and recovery, and verifies the Monday websocket
overlay at 1920x1080, 1280x720, and 1024x768. It also proves the shared alarm reaches the
full-screen wake state, snoozes, and requires a deliberate hold to dismiss.

Use the Python environment from the Monday daemon:

```sh
../monday/daemon/.venv/bin/python -m pytest -q
```

Run the browser suite with `../monday/daemon/.venv/bin/python tests/run_browser.py`. The runner
starts and stops both `boardd` and the deterministic websocket fixture in `tests/fake_monday.py`.
Before opening Chrome, it also sends a set and query through Monday's real alarm HTTP client.

## What works today
Live clock, a real alarm with a 30 minute sunrise ramp that uses the TV as a lamp, sound that
ramps rather than jump scares, question mark popovers on any number that needs explaining, a
"needs your word" strip for stale or unknown data, D-pad support for a Fire TV remote, and a
responsive layout down to a phone.

## Fire TV note
The screensaver can be set to Never in settings, but the sleep timer is separate, hidden, and
fixed at 20 minutes. It has to be disabled over ADB or the screen goes black regardless of
anything in this page.

## Tests

Run `python3 tests/dashboard_recovery_browser.py` with Playwright, WebKit and Chrome installed. It intercepts all requests and tests interrupted feeds, private mode, draft retention and reconnect across three screen sizes. No real microphone, account or board is needed.

| Layer | Command |
|---|---|
| Source contract (fast, no browser) | `~/monday-venv/bin/python -m pytest tests/test_live_board.py -q` |
| Browser contract, 3 viewports | stop Monday, then `~/hqtv-venv/bin/python tests/run_contract.py` |

The browser pass drives a real chromium over an isolated boardd (temp state dir,
port 8780) and the scripted `fake_monday.py`, so it can ring the alarm, snooze it,
kill the board mid-poll and click the X on Monday's card without touching a single
live file. It caught two real defects on 2026-09-21: a nine row systems grid that
collapsed the TODAY panel to zero height at 720, and a card that swallowed clicks.
