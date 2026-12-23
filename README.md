# OmniCopy 2.1

OmniCopy helps support teams triage tickets, find earlier fixes and check the evidence behind AI troubleshooting suggestions.

[Quick start](#start-here) · [Architecture](#architecture) · [Retrieval and scoring](KNOWLEDGE.md) · [Benchmarks](evaluation/README.md) · [Deployment](DEPLOYMENT.md)

![OmniCopy dashboard with ticket counts, a 14-day activity chart, priority distribution and recent tickets](docs/images/dashboard.png)

*The demo workspace uses fictional tickets. Choose **Explore demo workspace** on the sign-in page to try it without an API key.*

<details>
<summary><strong>View a sample AI report for a Google SSO sign-in issue</strong></summary>

The first check cites a troubleshooting guide. The suggested checks have supporting evidence, but the cause is still unconfirmed. Expand the score breakdown in the app to see why this example scores 50 out of 100.

![Sample report showing a browser profile check, expected results, a cited guide and an evidence score of 50 out of 100](docs/images/ai-report.png)

</details>

## Architecture

In the [production deployment](compose.production.yml), Caddy forwards HTTPS requests to FastAPI. FastAPI serves the browser interface directly and sends background jobs through Redis to a Celery worker.

![Production architecture showing the browser, Caddy, FastAPI, Redis and Celery, with shared Python services accessing PostgreSQL, ChromaDB and the optional Groq API](docs/images/architecture.svg)

- **Retrieval.** OmniCopy combines keyword search with semantic matches from the ticket index in ChromaDB. PostgreSQL stores private knowledge articles and their embeddings.
- **AI reports.** When Groq is enabled, OmniCopy sends relevant context to the model, checks citations and calculates the evidence score in Python. The score measures how much evidence supports the advice.
- **Local mode.** The [desktop launcher](run_local.py) uses SQLite and BM25 search. The frontend needs no Node.js build, CDN or separate server.

## What changed

- **Knowledge base** adds private text and Markdown guides to reports and chat. The revised confidence score uses checked citations, prior fixes and review results. Read the [retrieval and scoring guide](KNOWLEDGE.md) for weights, limits and upgrade steps.

- **Team queue** supports one team per account, administrators, agents, customers, invitations, explicit sharing, assignment and audit history. Reports and conversations remain owner-only.
- **AI report** checks related cases, validates source IDs and separates evidence strength, cause support and step review. The overview can ask for missing details through a rule-based LangGraph flow. Conflict detection flags opposite enable and disable instructions for a named setting. It cannot identify every contradiction.
- **AI operations** shows background progress, model attempts, timings, token use and cost when rates are configured. On a resolved ticket, select **Review actual fix** in the latest report to record the outcome. Relevant past feedback and flagged checks can inform later reports. This does not retrain the model.
- **Benchmarks** shows the bundled synthetic comparison, additional queries, test cases and local API load results. These are stored snapshots.

## Start here

| Mode | How to start | What you get |
| --- | --- | --- |
| Preview | Open the separate OmniCopy-Preview.html file or choose **Explore demo workspace** on the sign-in page | Fictional tickets, editable examples, scripted chat and reports. Changes reset on reload. |
| Local | Run **Start-OmniCopy.bat** on Windows or follow the commands below | Persistent SQLite accounts and tickets, BM25 search and optional Groq AI |
| Full stack | Use Docker Compose with your existing settings or the fresh setup below | PostgreSQL, Redis, Celery and ChromaDB semantic search, with optional Groq AI |

**Already using OmniCopy with Docker?** Follow the upgrade section to keep using your existing database. Local mode has its own empty database. Starting local mode leaves your Docker volumes alone.

## Windows quick start

1. Install Python 3.12 with the Windows Python launcher. Extract the ZIP into a writable folder.
2. Open the **omnicopy** folder and double-click **Start-OmniCopy.bat**. The first run creates a virtual environment and downloads dependencies. Keep the terminal open.
3. Open [OmniCopy](http://127.0.0.1:8000) if the browser does not open automatically. Select **Create account**. No default login is shipped.
4. Press **Ctrl+C** in the server terminal to stop the app. Use the same launcher to reopen it.

If port 8000 is already in use, stop the other instance or use the running Docker installation. Avoid starting both modes on the same port.

## Local commands on macOS, Linux or Windows

From the extracted project folder, use Python 3.12. On Windows replace the first two commands with `py -3.12 -m venv .venv` and `.venv\Scripts\Activate.ps1` in PowerShell, or use the launcher above.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-local.txt
python run_local.py --open
```

The launcher applies migrations and generates a local signing key in **data/local.key**. Accounts, tickets, reports and messages are stored in **data/omnicopy.db**. Back up the data folder with the server stopped. Keep it private. Local mode overrides the database and signing key settings in .env.

## Turn on AI reports and chat

Set `GROQ_API_KEY` in a file named **.env** next to run_local.py. For a local-only installation this can be the only line in the file. For Docker edit the existing key line. Restart the local app or run `docker compose up -d --force-recreate api celery_worker` after changing it.

The default model is `groq:openai/gpt-oss-20b`. Use `OMNICOPY_MODEL` to override it with a compatible Groq model. A key is optional for ticket tracking, resolutions, search, saved history, analytics and exports. The browser never receives the provider key.

AI requests can send ticket text, conversation context, related cases and feedback to Groq. Use only information you are authorized to share. Remove secrets and personal details first. Review every recommendation before acting. The evidence score measures the available support for a diagnosis. It is not a probability of correctness.

## Upgrade an existing Docker workspace

1. Back up PostgreSQL and keep your original .env, Compose project name and named volumes. The original default project name is omnicopy. Verify the database name, owner and password in DATABASE_URL. The migrations include report and resolution-date columns, memberships, sharing, run history, reviews and audit tables.
2. In the **old** project, run `docker compose down` to release the ports. Keep your volumes. Do not use the -v option.
3. Copy your existing .env into the new project folder. Skip configure_docker.py. If the old database was created manually, verify its schema and migration history before upgrading.
4. From the new folder, run the following commands.

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f api
```

The API applies Alembic migrations at startup. Wait for the readiness check, then press Ctrl+C to stop following the logs. Rebuild search metadata from PostgreSQL if you use an older index or the vector store is empty.

```bash
docker compose exec api python reindex_tickets.py
```

## Fresh Docker setup

Install Docker Desktop with Compose. For a new installation with empty volumes the helper generates matching credentials and a random signing key. It refuses to overwrite .env. Alternatively copy .env.example to .env, replace the signing key and set the database credentials consistently in both the individual settings and DATABASE_URL.

```bash
python configure_docker.py
docker compose up -d --build
docker compose ps
```

- Open [OmniCopy](http://localhost:8000) or [the original port](http://localhost:8501). Use the same origin for the whole session.
- [API documentation](http://localhost:8000/docs) and [readiness](http://localhost:8000/health/ready) are available on the same server.
- To run the original Streamlit interface as well, use `docker compose --profile legacy up -d --build` and open [Streamlit](http://localhost:8502).
- Run `docker compose logs -f api celery_worker` for troubleshooting. The first semantic lookup or background indexing job downloads the embedding model. A network connection is required for that download.
- Stop services with `docker compose --profile legacy down`. This retains named volumes.

The Compose ports are bound to loopback for development. Before any public deployment, review TLS, secrets, rate limiting, backups and operational monitoring. Readiness checks the configured data services. It does not validate provider credentials or worker throughput.

## Using the workspace

- Press **N** to open a ticket and **Ctrl+K** or **Cmd+K** to search. **Esc** closes a dialog. Select the bell to review urgent tickets that still need attention.
- Filter by status and priority, sort, and export matching tickets as CSV. The dashboard counts exact statuses. Pending and closed tickets are included in the total. Daily activity uses local calendar dates and the latest known resolution time. Older tickets without a recorded resolution time are omitted from the resolved trend.
- Priority is assigned with keyword rules at creation. You can override it at creation or while editing. The worker indexes tickets without changing manual priority choices.
- Open a ticket and choose **Find matches**. Local search uses BM25 and query expansion. The full stack also uses ChromaDB and optional reranking. All searches are limited to your own tickets.
- Open **AI report** to review the incident summary and expand each numbered check. Compare the observed result with the two branches. **Rate this step** preselects the check for feedback. The printer icon opens the browser print dialog with all steps expanded. Choose **Save as PDF** for a readable copy or use **Export JSON** for the structured report. OmniCopy stores the latest complete report. Editing the ticket subject or description clears the report to prevent outdated recommendations. Partial validation is labeled, and missing checks remain unverified.
- Open **Conversation** to ask follow-up questions or resume an earlier thread. **Feedback** records whether a suggestion worked. **Analytics** shows outcomes grouped by suggestion.
- **Resolve ticket** saves a note. Reopening keeps that note for reference. Deleting a ticket removes its saved report, conversations and feedback. Public registration creates a customer account. Accounts start with private tickets. Shared tickets are also available through the team queue.

## Development and verification

The browser client is in **web/**. app.js handles navigation and accounts, ticket.js handles ticket workflows, report.js renders the AI report and its print view, api.js handles HTTP and server-sent events, charts.js draws the SVG charts and demo.js contains isolated example data. Fonts and icons are bundled with their license files. The optional original client remains in **frontend/**.

The API, SQLAlchemy models, services and worker are in **app/**. Alembic migrations are in **alembic/versions/**. For an externally managed full stack, install requirements.txt, set .env for your service hostnames, run `alembic upgrade head`, then launch `uvicorn app.main:app` and `celery -A app.core.celery_app.celery_app worker --loglevel=info` in separate terminals.

Run the automated suite in a Python 3.12 virtual environment. Tests use temporary databases and local model responses.

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

For an optional browser check, run the following commands. It starts a temporary server, exercises the ticket lifecycle and checks the demo on desktop and mobile. Set CHROMIUM_PATH if you prefer an existing Chromium executable.

```bash
python -m pip install playwright
python -m playwright install chromium
python tests/ui_smoke.py
```

See [LICENSE](LICENSE) for the MIT license.
