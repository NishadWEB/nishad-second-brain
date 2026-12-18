<div align="center">

# `nishad.exe` — Nishad's Second Brain

**An AI-integrated personal portfolio for Abdul Kader Nishad M.**

*"Why just read my resume when you can have a conversation with it?"*

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.2-092E20?style=flat-square&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Groq](https://img.shields.io/badge/Groq-SDK-F55036?style=flat-square)](https://groq.com/)
[![SQLite](https://img.shields.io/badge/Sessions-SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Render](https://img.shields.io/badge/Deploy-Render-46E3B7?style=flat-square&logo=render&logoColor=black)](render.yaml)

</div>

---

## Overview

Instead of a lengthy multi-page portfolio, **`nishad.exe`** keeps the experience focused on three clean pages so recruiters, HR professionals, and engineers can quickly review my background, explore my projects, download my resume, and have a natural conversation with an AI representative of my professional profile.

| Route | Purpose |
|---|---|
| `/` | Professional introduction, core stack, resume download, and `nishad.exe` highlight |
| `/projects/` | Software development showcase with one-click project questions to the chatbot |
| `/chat/` | Dedicated full-page conversational AI experience |

> **Note:** This is a personal AI engineering learning project exploring LLM API integration, prompt engineering, session-based context management, latency optimization, and genuine response streaming—not a production-grade AI system.

---

## Tech Stack

- **Backend:** Python, Django, Groq Python SDK (`openai/gpt-oss-120b`), `python-dotenv`, `pypdf`, SQLite (sessions), WhiteNoise, Gunicorn
- **Frontend:** HTML5, CSS3, Vanilla JavaScript, Django Templates

---

## Performance & Streaming Architecture

```mermaid
flowchart LR
    U[Visitor Browser] -->|POST /api/chat/| V[Django chat_api_view]
    V -->|Cached Prompt + History| C["stream_chat_completion()<br/>@lru_cache Groq Client"]
    C -->|stream=True| G[Groq API]
    G -.->|Token by token| C
    C -.->|yield delta| V
    V -.->|StreamingHttpResponse NDJSON| U
```

### Chunk-by-Chunk Real-Time Streaming
- Rather than waiting for the entire LLM response to finish, the backend uses Groq's `stream=True` API with Django's `StreamingHttpResponse` (`application/x-ndjson`) and `X-Accel-Buffering: no`.
- `stream_chat_completion()` yields visible text deltas as soon as Groq emits them, and `event_stream()` pushes each NDJSON line immediately over HTTP—delivering instant, word-by-word responses for a smooth user experience.

### Lower Latency with `@lru_cache`
- **Single Reused Groq Client (`core/chatbot.py`):** `get_groq_client()` is decorated with `@lru_cache(maxsize=1)` so each worker process initializes one `Groq` client and reuses its underlying HTTP/TLS connection pool across requests, eliminating repeated client setup and TLS handshake latency.
- **Cached System Prompt (`core/prompts.py`):** `get_system_prompt()` uses `@lru_cache(maxsize=1)` to read `data/profile.txt` and assemble the prompt once in memory instead of hitting disk on every message.

### Session-Based Conversation History
- Each visitor gets an independent temporary Django session backed by SQLite (`django.contrib.sessions.backends.db`), bounded by `CHAT_MAX_HISTORY_MESSAGES`.
- Completed `user` and `assistant` turns are persisted via `SessionStore` after a stream completes cleanly, and skipped if interrupted or reset via **New conversation**.

---

## Getting Started

### 1. Create & activate a virtual environment

```bash
python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Copy `.env.example` to `.env` and fill in your values (such as `GROQ_API_KEY` and `DJANGO_SECRET_KEY`) using `.env.example` as reference.

### 4. Add personal data files manually

`data/profile.txt` and `data/resume.pdf` are excluded from GitHub via `.gitignore`. Before running locally, create both inside `data/`:

- **`data/profile.txt`** — Plain-text summary of your professional background, skills, projects, experience, and education used as the LLM's reference context *(exclude private info like phone numbers or home addresses)*.
- **`data/resume.pdf`** — Your resume PDF served by the download and inline preview endpoints.

### 5. Run migrations & start the server

```bash
python manage.py migrate
python manage.py runserver
```

Open `http://127.0.0.1:8000/`.

---

## Updating Content

| What to update | Where |
|---|---|
| Professional bio & context | Edit `data/profile.txt` and restart the server |
| Downloadable resume | Replace `data/resume.pdf` |
| Profile photo | Replace `static/images/profile.jpg` |
| Projects & screenshots | Update `PROJECTS` in `core/views.py` and add images under `static/images/projects/` |

---

## Deployment (Render Free Tier)

A [render.yaml](render.yaml) Blueprint is included for deployment on Render:

1. Push the repository to GitHub and create a **Blueprint** in Render (or configure a Python Web Service manually).
2. Enter your `GROQ_API_KEY` when prompted (`DEBUG=False`, `DJANGO_SECRET_KEY`, `GROQ_MODEL`, and Python version are configured in `render.yaml`).
3. Because `data/profile.txt` and `data/resume.pdf` are gitignored, provide them on your host during deployment (e.g., via Render Secret Files or a private deploy branch).
4. **Build Command:**
   ```bash
   pip install -r requirements.txt && python manage.py migrate && python manage.py collectstatic --noinput
   ```
5. **Start Command** *(threaded `gthread` worker so concurrent streams don't block page loads)*:
   ```bash
   gunicorn config.wsgi:application --workers 1 --threads 4 --timeout 60 --bind 0.0.0.0:$PORT
   ```

---

## Known Limitations

- **Free-tier cold starts & ephemeral storage:** On free hosts like Render, the container sleeps after inactivity and resets `db.sqlite3` on restarts, clearing temporary visitor sessions.
- **Groq API quotas:** Subject to Groq's free-tier rate and token-per-minute limits.
- **Learning project scope:** Relies on curated prompt context rather than RAG or permanent conversation storage.
