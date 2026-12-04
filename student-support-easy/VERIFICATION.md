# Classroom verification

Checked locally on 22 November 2026.

- Six automated tests pass: subject matching without a label, old/automatic mail filtering, SQLite restart state, availability windows, duplicate protection, stopping after a failed send, and leaving interrupted requests for manual inspection. Google writes in these tests use test doubles.
- React's production build passes.
- The browser received a sample request through WebSocket and immediately showed it in both the chat and the SQLite table.
- A second sample arrived while a real Gemini answer was streaming. The notification and answer remained separate.
- After restarting the Python server and reloading the browser, both sample requests and their saved notifications returned.
- A real Gemini answer correctly counted and separately listed two requests with identical subjects.
- Existing Google consent successfully connected to Gmail and read real Calendar availability.

The user then requested a live test in the open Chrome/Gmail window. One self-addressed message, subject `BIA Easy live classroom test 1004`, automatically created a real Calendar event for 22 November, 11:00–11:30 AM India time, with the sender as attendee. Calendar confirmed the event, Gmail confirmed the sent automatic reply, and the dashboard showed `done` without a refresh. Gemini correctly listed all three rows: this real request plus two clearly labeled Demo rows. Gmail replaced the reply's Message-ID; the recovery check now reads the original thread's sent-reply headers instead. No second test email or invitation was sent for that fix.

Run the automated checks from the Easy folder:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Build the page from `frontend`:

```bash
npm run build
```

The teaching deck is `../presentations/Easy_Email_Calendar_Live_Updates.html`, using the existing presentation styling.

The workflow was then simplified for teaching: three numbered steps, direct WebSocket broadcasts, and one error handler. The extra browser helper and automatic sent-reply recovery were removed. Every recorded email is skipped on later polls, even after interruption; inspect unfinished requests manually. No new Google writes were made to test this simplification.
