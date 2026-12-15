# LOG, hq-tv

## 2026-12-14 | Recover an interrupted board

Codex tested the board with synthetic traffic in WebKit and Chromium. A quiet connection now gets a ping after 15 seconds. Five seconds without incoming traffic detaches that socket and uses the existing reconnect path. Resume retains elapsed time. Never replay a question or a decision. Keep an unsent non-private draft. Clear failed follow-ups on explicit confirmation from the helper.

A single completed measure is readable before the comparison chart arrives. Long requests get a quiet status and keep running. Today shows dated checks and Eastern due times. Privacy hides protected rows and the deadline headline. Disconnected feeds clear stale actions. Critical alerts lead the scrollable list. The design tokens and alarm contract stay unchanged. See [synthetic checks](docs/reviews/2026-12-14-recovery/). Physical microphone and television behavior need a live check.

## 2026-12-07, preserve the answer through controls

Samuel rejected a color change that replaced his answer with new text. Codex and an engineering helper added reversible native color, weight, alignment and compound changes. Only validated targets and palette values reach the current selection. While a request runs, show the live words, clock, short replies, queue, actual model and next selection together. Combined the date and clock and removed a duplicate confirmation after the first screenshot review.

[Source hashes](docs/reviews/2026-12-07-controls/tv.sha256), [WebKit](docs/reviews/2026-12-07-controls/webkit.txt), [scenes](docs/reviews/2026-12-07-controls/scenes.txt) and [tests](docs/reviews/2026-12-07-controls/pytest.txt). The builder, independent reviewers and lead checked [blue](docs/reviews/2026-12-07-controls/native-style-blue-1280.png), [undo](docs/reviews/2026-12-07-controls/native-style-undo-1280.png) and [busy](docs/reviews/2026-12-07-controls/native-busy-local-and-settings-1280.png) fixture renders. Installed accessibility confirmed the same text and dimensions in blue and bone. The microphone remained off. A physical across-room retest remains open.

## 2026-12-07, live speech and edits in the same TV surface

Samuel wanted to see what Monday hears while he speaks, know when follow-ups are welcome, and edit the current result without a floating HTML page. Codex and the TV worker kept the existing design. The authenticated TV reports a bounded selection with a transient ID. A local command can change size, focus or layout, then undo it. A pending answer remains readable and a failed restyle can leave it in place.

The active voice region shows a countdown, 17 recent sound levels and provisional words. Reduced motion uses a static indicator. Short desktop layouts reserve the measured height of the voice bar. Independent QA caught overlap with the bottom controls and a cropped secondary finance line. Both were repaired and rechecked. Reviewed synthetic results at [1920](docs/reviews/2026-12-07-surface/voice-busy-live-words-1920.png), [1280](docs/reviews/2026-12-07-surface/voice-board-long-words-1280.png), [390](docs/reviews/2026-12-07-surface/voice-busy-live-words-390.png) and [after resizing](docs/reviews/2026-12-07-surface/current-reply-larger-1280.png). The listening screenshot uses a simulated timer. Real timing follows the helper.

[Input hashes](docs/reviews/2026-12-07-surface/tv.sha256), [61 passing tests](docs/reviews/2026-12-07-surface/pytest.txt), [WebKit fixture run](docs/reviews/2026-12-07-surface/webkit.txt) and [reduced-motion and scene checks](docs/reviews/2026-12-07-surface/scenes.jsonl). The installed app changed the same answer through two enlargements, undo and shrink. A real signed-in rephrase returned through the TV. Samuel's next across-room run remains the acoustic test.

## 2026-12-07, visible reasoning effort and interrupted room

Samuel wanted the actual effort visible after a slow definition. The native board receives model, reasoning effort and speed separately. The footer shows defaults. Working and completed results use per-request fields including automatic routing and continuity. A failed request presents Ask again and Close out. A narrow-width review caught a cropped wake tip. The redundant tip now hides at that width.

The TV worker and independent reviewer checked rendered layouts. Lead reviewed the corrected [small dashboard](docs/reviews/room-voice/runtime-dashboard-390.png), [Framer answer](docs/reviews/room-voice/runtime-framer-1920.png) and [interrupted state](docs/reviews/room-voice/runtime-interrupted-1920.png). These are synthetic WebKit screens. Tested at 1920, 1280 and 390 pixels, including reduced motion and browser restrictions. The actual native app showed Astra Ultra Fast at rest and Sol Low Fast during a routed response. See [tests](docs/reviews/room-voice/effort-tests.txt) and [source hashes](docs/reviews/room-voice/effort.sha256).

## 2026-12-07, native Codex visual results

Codex and the TV worker kept the existing room. Complete fields update the visible rows in place. Signed bars preserve units, source precision and zero. Reconnecting restores the chart, follow-up and distinct listening cue. An offline Privacy selection requests a history clear at the next native handshake. See [sources and attribution](docs/visual-runtime-sources.md).

[Live chart](docs/reviews/room-voice/live-chart-1920.png), [finished comparison](docs/reviews/room-voice/signed-comparison-1920.png) and [busy listening](docs/reviews/room-voice/busy-listening-390.png) use fixtures. Independent and lead visual checks, [pytest](docs/reviews/room-voice/workspace-tests.txt) and WebKit browser runs at 1920, 1280 and 390 pixels covered reconnect, navigation, privacy and precise labels. A separate native transcript replay on the M1 preserved the queued request through a reload. Room acoustics remain unmeasured.

## 2026-12-06, how Monday works

The [local engineering video](docs/room-guide/how-monday-works.mp4) has nine chapters. It covers wake phrase to screen, Codex and connector roles, live Finances, adding a command and troubleshooting. All 54 narration lines used Monday’s installed Kokoro voice. The [source](docs/room-guide/source/README.md) rebuilds the narration, captions, diagrams and video. The 3:09 MP4 was decoded end to end. Sample data is labeled in the footage.

## 2026-12-06, reconnect the voice helper after restarting HQ

HQ checks the helper on launch, reopen, activation and Reload. A cold helper gets time to warm up. Continued failures trigger bounded recovery only for the same installed helper. The board distinguishes connecting from confirmed offline and retries a stalled WebSocket handshake. The native lifecycle tests cover a lost LaunchServices open, a helper that exits during warmup and a healthy helper already serving a turn.

## 2026-12-06, voice-controlled room scenes

The dashboard opens Finances as soon as Monday recognizes the request. An animated ledger gives way to the live response. Overview, Activity and Accounts support voice and on-screen navigation. Financial data stays out of browser storage. Reduced-motion mode uses a static transition. Native approval requests use a per-launch credential. WebKit checks cover populated, disconnected and reduced-motion states at TV, laptop and phone sizes. The [sample recording](docs/reviews/room-voice/finance-scene-demo.gif) uses synthetic records.

## 2026-09-19, native app and alarm failure-mode audit

- Replaced the visible Chrome wrapper with a signed native AppKit and WebKit `Samuel HQ.app`.
  It owns its Mac window, starts boardd and Monday, waits for readiness, and allows alarm
  audio without a first click.
- Persisted fired, dismissed, and snoozed wake state so reloads do not replay or lose an
  occurrence. Added a conservative five-minute wake catch-up after sleep or suspension.
- Fixed cancellation during snooze, which could previously re-ring after the shared alarm
  was already disabled.
- Ordered poll and websocket updates by `updated_at`, validated incoming alarm payloads,
  and made connection failure explicitly say the last confirmed alarm remains active.
- Prevented the HQ launcher from opening a second independent dashboard and made inactive
  alarm dialogs invisible to assistive technology.
- Made Monday's microphone state honest on the dashboard instead of claiming ready before
  the microphone was armed.

Verification: 17 static tests and the complete real-browser system contract passed.

## 2026-09-19, live board hardening

- Kept the locked noir skin and improved density, spacing, alarm readability, and panel shape.
- Replaced alert emoji and inferred tiers with explicit `severity` values from `boardd`.
- Made alarm and board HTTP failures visible without erasing last-known-good board content.
- Removed payload injection paths from alarm metadata by using text nodes only.
- Added reduced-motion behavior and an inline favicon to eliminate kiosk console noise.
- Fixed the 1280x720 layout that collapsed Today to zero height.
- Added static and real-browser contract tests across three screen sizes.
- Added a deterministic Monday websocket fixture that proves transcript and reply rendering.
- Removed an exact duplicate backup file after verifying its blob already exists in git history.

Verification at checkpoint: 9 static tests passed, plus Chrome checks at 1920x1080, 1280x720,
and 1024x768 against real `boardd` and the Monday websocket fixture.

## 2026-09-19, live alarm restored

- Found that TV13 displayed the shared alarm but had dropped the proven wake behavior from `index.html`.
- Restored the 30-minute warm dawn, struck-bell chime, full-screen wake card, nine-minute snooze,
  three-snooze cap, remote focus, audio readiness warning, and 1.6-second hold to dismiss.
- Alarm firing compares the local clock to the persisted `HH:MM`; it does not trust the display-only
  countdown hint, which rolls to tomorrow once the minute has begun.
- Added browser proof that a real alarm POST wakes the live board, snoozes, rejects a quick dismiss,
  and accepts a deliberate hold.

Verification at checkpoint: 12 static tests passed and the Chrome contract passed at all three sizes.
- Fixed a countdown rounding defect that could render `23h 60m`; the firing minute now reads `now`.
- Extended the system runner through Monday's real alarm client before browser verification, so
  the voice client, board service, and TV surface are proven in one command.

## 2026-09-21 — the connections strip, and an X that works

Samuel: *"make the systems watcher acc real like if it cant ping the turo system
or school system say it needs to sing in this live app needs to be connected to
everything and acc work correctly or its useles also neesd an X button the monday
stuff when monday doesnt work correctly and i dont want to say close out"*.

- **Connections strip** (`#conn`) between the alarm and the zones. Calm state is
  one line; when something needs him it becomes cards with the whole sentence,
  never an ellipsis. Data: `/api/board.connections`, from connwatch.
- **Systems detail stopped truncating.** "school LOGIN EXPIRED, sign..." was
  cutting off the half that tells him what to do. Two line clamp now.
- **X on Monday's card** plus Escape, plus a mute button. The X sends `cancel`
  over her websocket, so it ends the turn rather than only hiding the card.
- **Found by clicking, not by reading:** `.veil.show` never restored
  `pointer-events`, so the card swallowed every click and the X was decorative.
  Locked with a test.
- **Board unreachable** now says so in the strip instead of showing the last
  reading as if it were fresh.
- Tests: 29 in `tests/test_live_board.py`, all green.

### Same night, after the first pass
- Cards are for rows that need action. Unproven rows moved to a single line under
  the header, because the strip plus a ninth system row had starved the TODAY panel
  to zero height at 1080 (and 25px at 720). The browser contract now asserts TODAY
  keeps 120px on every viewport, not only 720.
- Systems render three across under 800px tall.
- Playwright is installed at `~/hqtv-venv` and `tests/run_contract.py` runs the
  contract against an isolated boardd plus the scripted fake Monday, which now
  records inbound messages so the X can be proven to cancel.

## 2026-11-25, live TV review and microphone honesty

- Pulled origin and read CURRENT.md plus DESIGN-LOCK.md.
- Opened the existing native board app and reviewed the live Chrome board render
  on the connected Insignia TV. The native accessibility tree contained the board,
  but its screenshot was blank, so native rendering is not verified. Chrome
  visibly rendered the existing tile board correctly.
- Changed the disconnected microphone label to microphone unavailable. A false
  mic status does not prove the user denied permission. Skin and layout unchanged.
- Alarm state was read and preserved at 10:00, label class. No alarm writes.
- Monday answer engine recovery is in the monday repo. Full room-microphone
  acceptance and unattended restart are pending a macOS access approval.

Final verification: 59 tests passed; boss reviewed the updated fullscreen
Chrome TV render. Microphone unavailable is shown honestly.


## 2026-12-07 | 217PM bookings on the opening screen

- Updated the TV14 tile board served at the local board root. The first tile separates inquiries that need replies from the next confirmed shoot. It shows the last verified read, refreshes every minute and hides counts when the source is stale or offline. The native shell hands studio sign-in to the default browser.
- Privacy mode hides shoot details, inquiry categories and project feed notes. No booking details are persisted in the browser. Confirmations, changes and cancellations still happen in the owner studio.
- Added buttons for the systems catalog and Idea Lab. When bank data is missing or stale, those buttons and the most recent dated project updates use its two tile slots. Other feeds report missing coverage without claiming everything is up to date.
- Verified the maintained local board on the M5 showed a live studio read with zero new inquiries, zero upcoming confirmed shoots, four dated project updates and both workspace actions. The private booking service came from the production studio through boardd. No customer record or notification was created for the check.
- All 59 source tests passed. The new browser fixtures cover six browser and viewport combinations, including loss and recovery, privacy, Eastern time on a Pacific Mac, workspace success and failure, and reopening a tab. Swift typechecking passed.

The opening screen now uses the dated academic check for work explicitly ready for Samuel's review. The Today tile opens that report and excludes older deadline-mirror items. The Systems tile keeps the known readings visible and puts unreported systems in an expandable list. The installed M5 board showed the Dec 7 check and its two review items, two local system readings and seven expandable missing reports. Desktop and phone checks covered opening the report and expanding the system list.


## 2026-12-06 | The M1 room dashboard

The native app is a login item and hosts the board with the clock, system cards,
Codex checklists, saved answers and transient private results. Selecting a card CSV
uses the native picker. A verified charger issue now precedes old sign-in evidence.
Checked the actual loopback page, the native accessibility tree and synthetic screens
in Chrome and WebKit at TV, laptop and phone sizes. External output was disconnected.

## 2026-12-06 | Single native front door and reviewed Finances

Samuel HQ is the login item and owns the board. Old helper and shell entrypoints
now raise this native window. Checked five repeat launch paths with no visible
Chrome windows or tabs. The purchase card offers reviewed room access, distinct
source dates and private views. Synthetic Chrome and WebKit screens covered
confirmation, cancellation, revocation, unavailable data and partial coverage.
Native WebKit reached the production preference endpoint with an intentionally
invalid request and received its expected validation response.

## 2026-12-06 | Room chat results and decisions

The native board renders live Codex model and tool status, paged catalogs,
answer cards and generated room image previews. Per-operation decisions expire
and stay out of Saved. Verified with synthetic headless WebKit renders and
production-equivalent event handling on laptop, TV and phone viewports.

## 2026-12-06 | Native room controls, skills and generated documents

Reload starts the board service and checks Monday immediately. The shell also checks Monday periodically while the board stays open. Healthy warm starts reuse the existing listener. The mic toggle reports the helper's actual state and typed Ask remains available while listening is off. Dismiss removes the current turn and prevents delayed results from reopening it.

While waiting, the board keeps the clock, dashboard or previous answer visible. Native installed-skills results offer search, package filters and paging. Original workspace designs open in an isolated WebKit document within the same window. The actual native accessibility tree showed both the live catalog and the older installed-skills document. A fresh wide-shot and close-up comparison also rendered inside that window. The voice-agent and UI agents checked production data and synthetic fixtures at TV and compact sizes.

## 2026-12-06 | Numeric clock answers

Asking for the time or asking to see the clock opens a live H:MM display with AM or PM. The clock uses the dashboard ticker and closes with the normal dismiss controls.

## 2026-12-06 | First useful screen, queued requests and private draft review

The in-progress view shows a useful local first answer where available, then confirmed Codex activity. A queued revision keeps the prior result visible. A clock check can stay alongside the active request. The native app can rejoin an active Codex run after Reload, with no stale answer, private draft or approval replay.

A message draft draws the original words and recipients immediately. Native-only edit, discard and send controls correspond to the displayed revision. Edits and privacy hide the previously approved view. The 6.3 review caught a clipped recipient address and a same-frame follow-up that replaced the finished result prematurely. Both now have regression coverage. The [720p draft](docs/reviews/room-voice/message-review.png) uses synthetic data. The final installed run verified a numeric clock, a useful local sentence, a queued follow-up, a mid-turn Reload, a signed-in Codex final, a two-recipient draft and its discard.

## 2026-12-07 | Visible queue, current answer and self-update progress

The board keeps the last useful result visible behind an active follow-up. Native progress shows the actual pending words and elapsed time. An authenticated reload changes the page ID and reconnects to live update status. A repeated command for the same reload is ignored. The embedded passive skills document can be scrolled with a pointer or by using Tab and Page Down. A visual review found the initial long provider list had no scroll hint and the narrow layout suggested an Escape key. Both were corrected and rechecked.

The Sol worker ran WebKit room, native, non-native and ordinary board checks. The lead and independent reviewer inspected screenshots, and the lead reviewed the revised skills footer. The isolated Python suite passed 61 checks. See [queued words](docs/reviews/room-voice/queued-words.png), [skills](docs/reviews/room-voice/skills-by-provider.png) and [numeric chart](docs/reviews/room-voice/numeric-chart.png) for synthetic examples. The screenshots show layout using sample data. The TV still connects to Monday through its existing native window. The machine installer is in the Monday repo under updater/.

The updater supports up to six requests. The original TV cap of three would have hidden additional words after a change. The final view supports six, shows the newest request in a bounded scroll area, and retains the default of three. WebKit checked [all six at TV size](docs/reviews/room-voice/six-requests.png), 1280, 390 and reduced motion. A reviewer and the lead inspected the TV and narrow renders. A narrow window can show just the latest three and scroll up to earlier entries.
