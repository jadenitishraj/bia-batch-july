# Verification record

Checked on 22 November 2026 in the existing repository:
`/Users/nitish/Documents/bia/bia-batch-july/live-student-support-dashboard`.

## Verified independently of Google credentials

- Python 3.12 environment installed successfully; dependency versions saved in `backend/requirements.lock.txt`.
- `python -m pytest backend/tests -q`: **5 passed**. One upstream Starlette/AnyIO deprecation warning; no failing assertions.
- `npm run build`: production React/Vite build succeeded. Dependency install reported zero known vulnerabilities.
- Actual localhost HTTP server returned 200 for the dashboard and snapshot.
- Sample sender delivered Gmail and Calendar normalized events; the second replay returned `applied: false` for both.
- Actual network WebSocket client received all three durable demo steps: email (`new`), booking (`scheduled`), and reschedule (`scheduled` with changed session time).
- Native Chrome browser displayed the app. Clicking Run classroom demo visibly added the Gmail request and activity, updated the scheduled count, and changed the tutoring time after the Calendar reschedule without a page refresh.
- Changing that request to Resolved through the browser updated its badge, counts and teacher activity.
- Stopped and restarted the actual FastAPI process with Chrome left open. Chrome visibly changed from Live to Reconnecting and back to Live. The resolved request, three requests, nine activity checkpoints, and saved tutoring dates remained after restart and page reload.
- Automated restart tests also verify persisted pending demo steps resume safely and a new WebSocket starts with the saved snapshot.
- Mocked official Google service responses cover Gmail pagination and metadata-only Subject retrieval, plus deletion tombstones without a title, start, or updated timestamp. This is not evidence of live Google delivery.

## Google setup and live verification

- Accessed the user's signed-in Chrome session through normal UI controls.
- Created dedicated project **BIA Live Support Classroom**, ID `bia-live-support-classroom`; no billing setup or unrelated-project edits.
- Enabled Gmail API and Google Calendar API. Calendar activation was confirmed by its Enabled status.
- Created **Live Student Support Dashboard** OAuth consent configuration in **External / Testing** mode, after the user's explicit policy approval.
- Added the intended signed-in classroom account as the sole test user.
- Created Desktop client **BIA Local Teaching Dashboard**. Downloaded its configuration and verified its project/type without displaying secrets; saved it as ignored `.local/google-client.json`, owner-only permissions.
- App's Connect Google button successfully launched the official OAuth flow and displayed Google's account chooser in Chrome.
- **Personal OAuth consent completed. Real Gmail and Calendar API access is verified.** The user selected the test account and personally approved access. The ignored local token file exists with permissions `0600`.
- A direct call through `backend.google_sync.poll` successfully queried both official APIs and returned a Calendar incremental-sync token. It returned **0 matching Gmail events and 0 matching Calendar events**; no private titles or contents were displayed in the verification output.
- The running backend's snapshot reported `google.state = connected`, a successful poll timestamp of `2026-11-22T03:19:12.244412+00:00` (08:49:12 IST), and a saved Calendar checkpoint in SQLite.
- Native Chrome visibly displayed **Connected**, **Read-only polling is active**, and **Last successful poll Nov 22, 08:49 AM** in the Google connection panel.
- **Real matching Gmail/Calendar trigger delivery remains unverified**, because no matching classroom records were returned and no email or Calendar writes were authorized. The sample/demo trigger path was separately verified end to end.

The verification server was stopped after checks; restart it with the README command to continue the class demo. Local credentials and SQLite checkpoints remain saved.

## Scope preserved

No commits, pushes, publication, sent mail, or Google Calendar writes. Application source changes are confined to the new app folder; pre-existing repository changes were preserved. The OAuth client download was handled only for the explicitly requested Google setup. No browser cookies or connector tokens were extracted.

## Conversation redesign — 22 November 2026

The dashboard was replaced with **Classroom AI**, one conversation. Connection settings and Run demo are compact secondary controls. The normal saved database and existing Google client/token files were preserved.

### Real provider and browser checks

- Reused only the authorized local Gemini key/model through explicit `GEMINI_ENV_FILE`; never exposed a key to the browser or printed it. The sibling source `.env` was not edited. Gmail OAuth was not used for Gemini.
- Official `google-genai==3.6.1` SDK successfully streamed actual `gemini-3.5-flash-lite` text. Initial API probe returned three chunks.
- Actual Chrome displayed the chat at `http://127.0.0.1:8000`. “When is the FastAPI tutoring session?” used the SQLite records and streamed 11 chunks; a subsequent grounded reply streamed 14 chunks and displayed server-formatted local times.
- Verification caught and corrected two grounding weaknesses: Gemini's timezone arithmetic, and previous classroom questions contaminating a new question's filtered results. Python now formats all local times before supplying context and supplies active/past flags; classroom generations exclude prior answer history and unrelated questions. Earlier synthetic verification replies were retained with explicit correction notices rather than silently represented as correct.
- A real follow-up regression check produced four chunks and correctly said no tracked records were waiting, without making claims about the previous FastAPI query.
- In Chrome, “Explain WebSockets in simple terms” produced a real general Gemini answer in eight chunks. During the same reply, clicking Run demo inserted a support email notification while the reply visibly showed **Streaming · 6 chunks**. Calendar booking and reschedule then appeared as distinct messages, with saved status and tutoring times. The AI bubble remained intact.
- Chrome visibly recovered the saved conversation after a real FastAPI restart. Snapshot/message revision merging preserved IDs and text. Tests additionally verify reload-style snapshots and reconnect do not duplicate messages. After the user requested personal testing, the local Chrome window was raised and handed over; no further browser automation was performed during that handoff.
- The normal preview's read-only Google poll returned Connected again after the redesign. No source credential recreation was needed. Real Gmail/Calendar API access remains verified; no matching real classroom events were present during provider verification, so real source-trigger notification delivery is not claimed. Synthetic trigger delivery was verified separately.

### Isolated real-network regression check

To avoid adding more trial messages while the user tested Chrome, a second backend on port 8001 used ignored `.local/verification-chat.sqlite3` and a nonexistent Google token path. It used the real Gemini key, synthetic source records only, and did not affect the normal preview database.

- Exact-reference classroom question `When is SUP-NET001?` returned four real text chunks with the correct `2026-11-23 10:00 AM IST (+0530)` time, scheduled status and reference. The reply accurately disclosed Google was unavailable for that isolated instance.
- General WebSocket explanation returned six real chunks.
- An event was injected after the first reply chunk. The actual WebSocket received both the separate notification and completed assistant message; all seven resulting messages had unique IDs.
- Reconnected WebSocket restored identical saved IDs/text. Retrying the same request UUID replayed the saved reply without adding a second user/assistant pair.
- The isolated verification server was stopped afterward. The normal Google-connected preview on port 8000 remains running for the user's explicitly requested testing.

### Final checks and boundaries

- Backend suite: **8 passed**, with one upstream Starlette/AnyIO deprecation warning.
- React/Vite production build: passed.
- Python compilation check: passed.
- New tests use stubbed Gemini, require no provider key, and cover streaming chunks, event insertion during a reply, idempotency, relevant context, server-side local-time formatting, interruption recovery and sanitized errors; existing workflow/Google tests remain usable.
- No mail sent, Calendar writes, commits, pushes or publication. Source edits remain inside the app directory. Existing repository changes were preserved.

## Contextual support follow-up fix — 22 November 2026

The user reported that a real support email notification for `SUP-TEST001` arrived, but the immediate question `what is the status of this?` failed to resolve “this.” Root cause: notification messages were excluded from model history and reference resolution consulted only the previous user question.

- Added local reference resolution from saved notification metadata and prior explicit classroom references, with current explicit references taking precedence. The browser supplies up to ten nearby visible saved message IDs, not notification content. API callers can omit these IDs to use recent saved conversation.
- A single reference triggers a fresh SQLite lookup, without inheriting an obsolete waiting-list filter. Multiple references in a co-arriving notification group or a prior discussed list produce ambiguity metadata so Gemini asks which reference the user means. General-topic history remains separate; unrelated general follow-ups are not redirected to old support notifications.
- Gemini receives only the resolved reference(s), source message ID, resolution status and freshly selected record metadata. No raw notification history/inbox dump or unneeded email title is supplied for status questions. The HTTP text stream and event WebSocket are unchanged.
- Added targeted tests reproducing an older explicit discussion followed by an intervening support notification and the user's exact question. Tests cover fresh state after a later status change, “when is it?”, “was that scheduled?”, curly-apostrophe variants, explicit-reference precedence, ambiguity, viewport selection, untrusted notification title text, preserved general routing and the actual FastAPI chat route.
- Backend suite: **11 passed**, one upstream deprecation warning. Frontend production build: passed.
- Actual real-Gemini HTTP streaming verification used an isolated synthetic `SUP-TEST001` on port 8001. The exact question returned **new** in four chunks. After changing only the synthetic local record to resolved, the same question and same original notification IDs returned **resolved** in five chunks. No Google writes and no trial questions were inserted into the user's normal database.
- Waited until the normal preview had zero active replies, then restarted FastAPI once. Existing SQLite data and Google authorization were preserved. The normal preview remains at `http://127.0.0.1:8000`; the isolated verification server was stopped. No browser automation interrupted the user's active Chrome session.

## Exact counts, approval-first scheduling and local reports — 22 November 2026

Final behavior follows the user's correction: ingestion can propose a time only. Per-proposal approval is mandatory before any live Calendar creation, sender invitation or confirmation email. Alternate-time checks/selections never approve or book. There is no automatic-booking toggle.

- Both exact phrases “How many requests I have?” and “How many requests I got?” were tested with actual Gemini streaming against an isolated 26-row fixture. Each returned four chunks and distinguished **1 Google-origin request + 25 samples = 26 total**, independent of the 20-record detail limit. Those fixture origins simulate provenance; they are not real mailbox messages.
- Count regressions cover source, topic, status, Calendar linkage, exact references, and minimal aggregate-only model context.
- Original Gmail `internalDate` is retained separately from update time. Existing rows have an explicitly labeled first-observed fallback until authenticated polling provides original receive time. Tests verify original receive time stays immutable and an update cannot make an old request newly received.
- Actual HTTP report verification used an isolated database and Gemini: a last-20-minutes question returned a local table with exact total 26, first page 20, and second page six. The model received only scope/totals, not the subjects/table rows.
- Rendered the actual React `LocalReport` component to HTML and checked the five required columns, 20 rendered rows, exact total, and Load More control. A native Chrome preview attempt was stopped when the tool detected the user actively changing Chrome; the active session was preserved. A separate in-app browser was unavailable. No claim of a fresh visual browser check is made for these additions.
- A safe proposal simulation was verified over real localhost HTTP and WebSocket. An alternate 3 pm time remained `awaiting_approval`; “okay, go ahead and set up the meeting” then produced saved, live, explicitly fake booking/acknowledgment notices. No Google credentials or external writes were used for that simulation.
- Simulated official API tests verify: no writes at proposal time; revision-bound approval; occupied approved slots produce replacement proposals requiring approval; original recipient only; Calendar insert timeout reconciliation via deterministic event ID; restart after Gmail send without resend; uncertain Gmail sends never blindly retried; weekend/India business-hour boundaries; invalid availability is not treated as free; alternate selection does not book; no old/tracked request backfill; later acknowledgment does not undo a Calendar cancellation.
- Guest rendering tests query only a specifically tracked event. Guest addresses reach the explicit local response, never Gemini context, saved chat metadata or broad notifications. Unrelated events are not queried. Real guest fetching has not yet been exercised here.
- Latest full backend suite: **27 passed**, with one upstream deprecation warning. React/Vite production build passed. Python compilation passed.
- The normal database was backed up locally before additive migration. Read-only Google polling and the existing SUP-TEST001 record were preserved. Normal preview remains `http://127.0.0.1:8000`; new-request proposal monitoring defaults **off**, with no existing-job backfill.
- Additional OAuth scopes were prepared using a separate private token path: Gmail sending, events on owned calendars, and Calendar availability. The normal personal browser consent flow completed. Required added scopes are present in the separate owner-only token file; authenticated Gmail profiles confirmed the same classroom account, and an actual Calendar free/busy query succeeded. The original read-only token remains separate. No real booking, invitation or acknowledgment has been sent by verification. Real write-path delivery must be distinguished from simulated success and requires a user-approved specific live proposal.

- Proposal monitoring was explicitly activated after the user's consent and authorization to enable proposal preparation. Activation cutoff is `2026-11-22T04:07:01.214859+00:00` (**09:37:01 IST**). The existing request was preserved and no old jobs were queued. Only later, first-time eligible labeled emails can propose. Per-proposal approval remains required for every external write.
- A final regression verifies the **preparing** transition reaches the WebSocket while a simulated availability RPC is still blocked, rather than waiting for the RPC to finish. Workflow commit notifications trigger the async broadcast independently of the worker's network step.
- Natural-language selection of a newly mentioned time never counts as approval. With multiple pending proposals, a generic go-ahead is rejected in favor of an explicit reference or targeted revision-bound button. These routes also work without a Gemini key because they are deterministic local workflow actions, not model tool calls.
- Normal preview was restarted after checks with the same database and authorization. Proposal monitoring remains on. No real invitation, Calendar creation, or acknowledgment was performed as an agent-driven test; live write-path delivery awaits an actual user-approved proposal.
