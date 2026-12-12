# Student Support Easy — email to meeting, explained simply

This is a **new teaching project**, alongside the original `live-student-support-dashboard`. The original project is preserved.

One simple flow:

```text
New incoming email with BIA in its subject
  → save it in SQLite
  → find the next free 30 minutes, 9 am–5 pm India time
  → create a Calendar meeting and invite the sender
  → send a threaded confirmation
  → update the React chat and request table through WebSocket
```

No labels, support-reference codes, proposals, or approvals are required in **Easy**. `BIA` is matched case-insensitively in the subject. Each qualifying incoming message is one request. Only messages received after Easy's first start are eligible; old mail is not backfilled.

## Read the files in this order

| File | What it teaches |
| --- | --- |
| `backend/main.py` | Start the application and background task |
| `backend/routes.py` | The HTTP and WebSocket endpoints React calls |
| `backend/background.py` | A short loop that checks Gmail |
| `backend/live.py` | Push saved data to open browsers |
| `backend/workflow.py` | The email-to-meeting steps, written in order |
| `backend/database.py` | SQLite saves request progress and notifications |
| `backend/gmail.py` | Read headers and send a reply in the same thread |
| `backend/calendar.py` | Check busy times and create one meeting |
| `backend/google_login.py` | Reuse Google's already-approved consent |
| `backend/ai.py` | Stream real Gemini response chunks over HTTP |
| `backend/settings.py` | The few values we can change |
| `frontend/src/App.jsx` | React chat and the adjacent saved-request table |

Use plain functions and small comments. There is intentionally no agent framework, approval system, generic workflow engine, report builder, or production retry system here.

## Run

From `/Users/nitish/Documents/bia/bia-batch-july/student-support-easy`:

```bash
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install -r requirements.txt
uvicorn backend.main:app --host 127.0.0.1 --port 8002
```

In another terminal:

```bash
cd /Users/nitish/Documents/bia/bia-batch-july/student-support-easy/frontend
npm ci
npm run dev
```

Open the Vite URL printed in the terminal. For one-process serving, run `npm run build` in `frontend`, restart FastAPI, and open `http://127.0.0.1:8002`.

## Existing Google and Gemini access

On this machine, Easy reads the already-authorized Google token from the original teaching app and reads only the Gemini key/model from the existing GitHub Issue Agent environment file. It does not copy credentials, show them in React, or pass them to Gemini. The original app's source and database are unchanged.

Google scopes already granted are Gmail read and send, Calendar event read, event writes on owned calendars, and free/busy availability. The normal Google Desktop OAuth browser consent was completed earlier; signing into Gmail alone is not the same as authorizing this Python app. If that authorization expires, use the original project's documented Google authorization command. A new classroom machine needs its own Desktop OAuth client and personal consent first.

The default calendar is `primary`. Availability checks cover that calendar. Times are India time, 09:00–17:00, every day; no weekday restriction. Only the actual From sender is invited. The message body is never read or sent to Gemini. Automatic replies and Calendar notification messages are ignored so the app does not reply to its own replies.

## Four main concepts

1. **Gmail trigger:** Python checks for new incoming mail every 15 seconds. This is polling, not a Gmail webhook.
2. **SQLite state:** Each message ID is saved once. The saved status shows where the workflow stopped. Requests and notifications survive restart.
3. **WebSocket:** The server pushes a fresh saved snapshot to React after a workflow change. React redraws the chat notifications and table without refreshing. Reconnect loads the snapshot again.
4. **Streaming:** Gemini text arrives in pieces through a separate HTTP stream. React adds each piece to that particular assistant bubble. A live email notification can arrive at the same time.

Ask “What requests have I received so far?” or “Which meetings have been scheduled?” The chatbot reads saved SQLite request fields for those answers. General questions still use Gemini normally. The table always shows **all saved requests** and their current statuses. Ordinary AI chat turns live in browser memory; saved workflow notices and the table return after reload.

## Safe classroom check

Use **Add a sample request** to see SQLite, WebSocket updates and the table without sending email or creating an actual meeting. Samples are labeled Demo.

For the real flow, after Easy is running send a **new** email whose subject includes `BIA`. The next poll should show the email, meeting time, and confirmation status. Easy is explicitly automatic: there is no approval screen. Do not use private student data for the lesson. No real test message or invitation is sent merely by installing this project.

Each Gmail message ID is saved once in SQLite. The workflow skips any email already recorded, including after restart. This keeps the lesson simple and prevents automatic retries from repeating a meeting or email. If a step fails, the request says **needs review**. If the server stops partway through, its last status remains visible; inspect Calendar and Sent manually. There is no automatic recovery or retry system. Calendar still uses one event ID per email. Availability checking and event creation are separate calls, so another Calendar client can race the check.

The first-start cutoff is kept in SQLite. Do not delete the database to retry a real email or uncertain send; inspect Calendar/Sent first. Deleting the database starts a new cutoff and clears this project's local history. Run one local server process; this app has no public-user authentication and should remain bound to localhost.
