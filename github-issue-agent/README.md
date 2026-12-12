# GitHub Issue Agent

A small FastAPI + LangChain project for the BIA July batch.

## The problem

Learner support issues need to reach the right team. Reading and sorting every
issue manually takes time. This project classifies each newly opened GitHub
issue, produces a short summary, and routes it to a team.

```text
Student opens a GitHub issue
          ↓
GitHub sends a webhook to FastAPI
          ↓
One LangChain agent classifies the issue
          ↓
Python chooses the responsible team
          ↓
App adds a team label and posts a comment
          ↓
Optional: assign the team's designated GitHub user
```

## Example

Input: **"I cannot install Python"**

Expected classification: `installation` → **Technical Support**

GitHub receives a `team:technical-support` label and a comment containing the
summary, category, team, and reason. If a representative's username is configured,
that person is assigned too. A GitHub team name cannot be used as an issue assignee.

## Run the first exercise (no API keys needed)

Use Python **3.11 or newer**. Open a terminal in this project's directory.
With `uv` (already available on the teaching machine):

```bash
uv venv --python 3.12
source .venv/bin/activate
uv pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Without `uv`, use `python -m venv .venv` with Python >=3.11 and install with
`python -m pip install -r requirements.txt`. On Windows, activate with
`.venv\Scripts\activate`.

Open **http://127.0.0.1:8000/docs** to see the endpoints.

In a second terminal, activate the same environment and run:

```bash
python -m scripts.send_demo_event
python -m scripts.send_demo_event --example billing
python -m scripts.send_demo_event --example course-content
python -m scripts.send_demo_event --example access
```

The script acts like GitHub: it signs the sample JSON, sends the webhook, receives
a job ID, and checks the result. It prints the chosen team.

**The default `demo` mode is keyword matching, not AI.** It lets you teach HTTP,
webhooks, and routing without credentials. GitHub writes are disabled by default.

## Read the code in this order

| Step | File | Responsibility |
| --- | --- | --- |
| 1 | `app/main.py` | Create the FastAPI app. |
| 2 | `app/schemas.py` | Describe the incoming issue and expected classification. |
| 3 | `app/routes.py` | Receive the webhook, validate it, return a job ID. |
| 4 | `app/agents/triage.py` | Run one LangChain agent and get structured output. |
| 5 | `app/teams.py` | Map a category to a team and optional GitHub user. |
| 6 | `app/services/workflow.py` | Connect classification, routing, and publishing. |
| 7 | `app/services/github.py` | Call GitHub to label, assign, and comment. |

Supporting files: `config.py` reads `.env`; `security.py` checks webhook signatures;
`services/jobs.py` tracks background jobs and repeated delivery IDs in memory.

The agent classifies text. It does not choose arbitrary usernames, run code, or
receive the GitHub token. Python controls the allowed teams and API calls.

## Why LangChain?

This lesson uses `langchain.agents.create_agent` with a Pydantic output model.
The output is a predictable `category`, `summary`, and `reason`.

There is one agent, no custom LangGraph workflow, no agent-to-agent conversations,
and no database setup. Strictly speaking, this task only needs structured text
classification; the agent API is used to keep it familiar to the course and easy
to extend. A single model call could also solve this problem.

## Team routing

| Category | Team | GitHub label |
| --- | --- | --- |
| installation | Technical Support | `team:technical-support` |
| course_content | Teaching Team | `team:teaching` |
| billing | Accounts Team | `team:accounts` |
| access | Student Support | `team:student-support` |
| general / unclear | Student Support | `team:student-support` |

Change these business rules in `app/teams.py`.

## Switch on real AI

Edit the project's `.env`:

```dotenv
AGENT_MODE=ai
GOOGLE_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-3.5-flash-lite
GITHUB_WRITE_ENABLED=false
```

Restart the server and run the same demo script. It now invokes the LangChain
agent using the Gemini Developer API. Get a key from
[Google AI Studio](https://aistudio.google.com/api-keys). Eligible projects can
use supported models within free-tier limits; verify your project's tier and
quota in AI Studio. A Gemini chat subscription does not itself configure an API
key for this app. Never commit `.env`.

The free tier has data-use terms; use synthetic classroom issues, not private
student information. See [Google's pricing and data-use table](https://aistudio.google.com/docs/pricing).

## Connect a real GitHub repository

1. Choose a practice repository where you can manage webhooks and issues.
2. Create a fine-grained GitHub token for that repository with **Issues:
   read and write**. The token is for this app; being logged into GitHub in your
   browser does not automatically authenticate a Python server.
3. Edit `.env`:

   ```dotenv
   GITHUB_REPOSITORY=your-username/your-practice-repo
   GITHUB_TOKEN=your-token
   WEBHOOK_SECRET=replace-with-a-long-random-secret
   GITHUB_WRITE_ENABLED=true
   ```

4. Optionally set a real, assignable GitHub username for each team:

   ```dotenv
   TECHNICAL_SUPPORT_ASSIGNEE=your-support-person
   TEACHING_ASSIGNEE=your-teacher
   ACCOUNTS_ASSIGNEE=your-accounts-person
   STUDENT_SUPPORT_ASSIGNEE=your-support-person
   ```

   Leave a value empty to use the team label without assigning a person.

5. Restart FastAPI. Give it a publicly reachable HTTPS address, using a deployment
   or an HTTPS tunnel to local port 8000. A localhost URL cannot receive GitHub events.
6. In GitHub, open **Repository → Settings → Webhooks → Add webhook**:
   - Payload URL: `https://your-public-address/webhooks/github`
   - Content type: `application/json`
   - Secret: the same value as `WEBHOOK_SECRET`
   - Select **Let me select individual events → Issues**.
   - Keep SSL verification enabled and activate the webhook.
7. GitHub sends a ping. Check that its delivery succeeds.
8. Open an issue: **"I cannot install Python"**. Look for the team label, comment,
   and the optional assignee. This version processes only the `opened` action;
   labels and assignments do not trigger another agent run.

You can leave `AGENT_MODE=demo` while checking the GitHub plumbing. Comments
explicitly identify demo output. Set `AGENT_MODE=ai` for actual AI classification.

## API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Show server health and whether demo/AI and GitHub writes are enabled. |
| POST | `/webhooks/github` | Receive GitHub's signed notification and return `202` with a job ID. |
| GET | `/jobs/{job_id}` | Read status, classification, team, and result. |

For job requests, send `Authorization: Bearer YOUR_WEBHOOK_SECRET`. In `/docs`,
click **Authorize** and enter the secret as the bearer token. It is shared only
for this small teaching app; a production system should use separate user authentication.

Webhook requests need `X-GitHub-Event`, `X-GitHub-Delivery`, and
`X-Hub-Signature-256`. Use the demo script rather than manually calculating signatures.

The `202` response confirms receipt; it does not mean the AI or GitHub writes
have finished. Processing happens in FastAPI's `BackgroundTasks`.

## A suggested classroom sequence

1. **Problem:** read a support issue and decide its team manually.
2. **FastAPI:** run the server; inspect `/health` and `/docs`.
3. **Webhook:** send an example and inspect its job ID.
4. **Validation:** remove the issue title and observe rejection.
5. **Agent:** switch from demo rules to real AI and inspect structured output.
6. **Routing:** follow the category through `teams.py`.
7. **Integration:** create an actual issue and see the comment appear.

## Failures and classroom limitations

- Invalid signatures return `401`; malformed issue data returns `422`.
- Events from an unconfigured repository return `403`.
- Other event types and issue actions are acknowledged and ignored.
- A repeated delivery ID reuses its queued/completed job. Failed jobs can be
  retried by redelivering the event in GitHub's **Recent Deliveries** page.
- Agent/API failures produce a `failed` job rather than a success result.
  Check the API key, token permissions, or assignable usernames before retrying.
- **This is a single-process classroom app.** Job data and duplicate tracking
  are lost on restart. Use one worker. `--reload` also resets jobs when code changes.
- A crash can interrupt background work. GitHub writes are separate requests;
  a later failure can leave an earlier label or assignment in place. Retrying
  after an ambiguous comment timeout or restart may duplicate a comment.
- This is not durable or exactly-once processing. Queues, persistent job storage,
  and stronger idempotency belong in a follow-up production lesson.

## Live demo on the teaching machine

Gemini and the `jadenitishraj/bia-batch-july` webhook have been connected locally.
A synthetic installation issue successfully received a team label and a real
AI-generated comment. See the [verified classroom example](https://github.com/jadenitishraj/bia-batch-july/issues/7).

The local `.env` is private and is excluded from the downloadable project and Git.
The app uses your configured GitHub account to post, so comments appear under
that account's name. Team representatives are optional and are not configured;
the current live demo routes issues using team labels.

The app and temporary HTTPS tunnel must both remain running. To start them again,
run these commands in two terminals from this directory:

```bash
# Terminal 1
source .venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8018
```

```bash
# Terminal 2 (cloudflared is installed on the teaching machine)
cloudflared tunnel --url http://127.0.0.1:8018 --no-autoupdate --protocol http2
```

Each new temporary tunnel normally has a different public address. Update the
existing webhook's **Payload URL** in GitHub settings to that new address plus
`/webhooks/github`. Keep JSON, the existing secret, SSL verification, and Issues
events enabled. Do not create a second webhook for the same demo. The code
processes newly opened issues; editing an old issue does not start a new job.

## Tests

```bash
uv pip install -r requirements-dev.txt
pytest -q
```

Tests use local data and no real GitHub writes or paid model calls.

## Official references

- [FastAPI request bodies](https://fastapi.tiangolo.com/tutorial/body/)
- [FastAPI BackgroundTasks](https://fastapi.tiangolo.com/tutorial/background-tasks/)
- [LangChain structured output](https://docs.langchain.com/oss/python/langchain/structured-output)
- [LangChain Gemini integration](https://docs.langchain.com/oss/python/integrations/chat/google_generative_ai)
- [GitHub webhook setup](https://docs.github.com/en/webhooks/using-webhooks/creating-webhooks)
- [GitHub signature validation](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries)
