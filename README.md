# KnowledgeBank

A small personal library for the articles, notes and PDFs you want to
keep. You create entries, tag them, search across them, and — if you
want — let an AI suggest a summary and tags.

Built with Python, Streamlit and SQLite as an exam project for the EK
Python elective.

## What it does

- Sign in with Google and get your own private library.
- Create, edit and delete articles. Each article has a title, body,
  category, tags and an optional source reference.
- Filter the list by category.
- Search across title, tags, category and body with a simple
  relevance ranking (see below).
- Import text from a PDF (selectable text only, max 10 MB).
- Optional: paste an Anthropic API key in the sidebar to get an AI
  summary, key points and tag suggestions. Nothing is applied without
  your approval.

Everything is stored in a local SQLite file, so your data stays on
your machine or server.

## Requirements

- Python 3.11 or newer
- [uv](https://github.com/astral-sh/uv) for dependency management

## Quick start (no login setup)

The fastest way to try the app. Login is skipped and the app runs as
one fixed local user.

```bash
git clone https://github.com/christofferka/KnowledgeBank.git knowledgebank
cd knowledgebank
uv sync
KNOWLEDGEBANK_LOCAL=1 uv run streamlit run app.py
```

Open http://localhost:8501 — you are already "signed in" and can start
adding articles.

**Only use this for local use.** On a public URL anyone who visits
would share the same account.

## Running with real Google login

Use this when you want proper multi-user: each person signs in with
their own Google account and sees only their own articles.

### 1. Create a Google OAuth client

1. Go to https://console.cloud.google.com and create a project.
2. Open **APIs & Services → OAuth consent screen** and pick
   **External**. Add your own Google email as a test user.
3. Open **APIs & Services → Credentials → Create credentials → OAuth
   client ID**.
   - Application type: **Web application**
   - Authorized redirect URI: `http://localhost:8501/oauth2callback`
4. Copy the **Client ID** and **Client secret**.

### 2. Add your secrets

Copy the example file and fill in the real values:

```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

```toml
[auth]
redirect_uri        = "http://localhost:8501/oauth2callback"
cookie_secret       = "some long random string"
client_id           = "...apps.googleusercontent.com"
client_secret       = "..."
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
```

Tip: generate a random cookie secret with
`python -c "import secrets; print(secrets.token_hex(32))"`.

### 3. Start the app

```bash
uv run streamlit run app.py
```

Open http://localhost:8501, click **Sign in**, pick the Google account
you added as test user, and you are in.

Other people who want to use the app must either be added as test
users in Google, or you must publish the app (see **Going public**
below).

## Using the AI features

AI analysis is optional — the app works fully without it.

1. Get an API key at https://console.anthropic.com.
2. In the app sidebar, open **🔑 AI settings** and paste the key.
3. Open an article in the Edit view and expand **🤖 AI analysis**.
4. Click **Analyze article**. The app sends the first 6 000 characters
   to Anthropic and shows you a suggested summary, key points and
   tags. Nothing is applied until you press **Apply to article
   fields**.

The key lives only in your browser session. It is not written to the
database or to the logs.

## How search works

Search is implemented in plain Python in `search.py`. No external
search engine, no embeddings.

For each word in your query the app awards points per article:

| Where the word is found | Points            |
| ----------------------- | ----------------- |
| Title                   | 10                |
| Any tag                 | 5                 |
| Category                | 3                 |
| Body                    | 2 per hit, max 10 |

Articles with zero points are dropped. The rest are sorted by score,
highest first.

## Project layout

```
knowledgebank/
    app.py             Streamlit UI, login gate, sidebar
    models.py          Pydantic Article model
    database.py        SQLite setup, user + article CRUD
    search.py          Relevance search algorithm
    importer.py        PDF text extraction
    ai_service.py      Optional Anthropic client
    tests/             pytest suite
    pyproject.toml     Dependencies and tool config
    uv.lock            Pinned versions
    .streamlit/
        secrets.toml.example
    README.md
```

## Running tests and lint

```bash
uv run pytest           # 38 tests
uv run ruff check .     # code style check
```

Tests use a temporary SQLite file (set up in `tests/conftest.py`) and
mock the HTTP call in `ai_service.py` so they need no network and no
API key.

## Going public

Running the app on `http://localhost:8501` only you can reach it. To
let other people use it you need two things:

1. **Deploy somewhere with HTTPS.** Easiest option is
   [Streamlit Community Cloud](https://share.streamlit.io), which is
   free. Remember to:
   - Add your deployed URL (e.g.
     `https://your-app.streamlit.app/oauth2callback`) as an
     *Authorized redirect URI* in your Google OAuth client.
   - Change `redirect_uri` in your secrets accordingly.
2. **Let anyone with a Google account sign in.** For this you have to
   move your Google OAuth app out of *Testing* mode. Google requires
   that you have:
   - A real domain you own (not localhost).
   - A privacy policy page and a terms of service page hosted on that
     domain.
   - The domain verified in Google Search Console.
   
   Once that is in place, open **OAuth consent screen → Audience** and
   click **PUBLISH APP**. Because KnowledgeBank only asks for the
   basic `openid`, `email` and `profile` scopes, Google does not run a
   manual review — the app goes live immediately.

If you just want to show the app to a handful of people, skip step 2
and keep adding them as test users in Google Cloud. The cap is 100
test users.

## Known limitations

- **One SQLite file.** Fine for a handful of users on one machine. Not
  built for hundreds of concurrent writers.
- **No OCR.** Only PDFs where you can select the text work. Scanned
  images are rejected with a clear error.
- **AI content limit.** Only the first 6 000 characters of an article
  are sent to Anthropic.
- **API key is session-only.** Enter it again after a browser reload.
  This is on purpose — the key is never stored.
- **Legacy articles stay hidden.** If you have a database from before
  multi-user was added, those articles keep `user_id = NULL` and the
  app does not show them. A backup of the old file is made next to the
  database before the migration runs.
- **No account management inside the app.** Password reset, email
  verification and similar are handled by Google.

## Deployment checklist

If you put KnowledgeBank on the open internet, the operator is
responsible for:

- Serving the app over HTTPS with a real certificate.
- Giving `knowledgebank.db` (and its WAL sidecar files) persistent
  storage that survives restarts.
- Taking regular backups of the database.
- Putting request size limits and rate limiting on the login endpoint
  at the proxy layer.
- Keeping `.streamlit/secrets.toml` out of the repo, readable only by
  the app process, and rotating the cookie and OAuth secrets if they
  leak.

This project has not been audited for commercial production use.
Running it publicly is the operator's responsibility.
