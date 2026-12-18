# nishad.exe — Nishad's Second Brain

Personal portfolio website for **My self.** featuring **nishad.exe**, an AI-powered professional representative chatbot built with Python, Django, the Groq Python SDK, and real-time response streaming.

> *"Why just read my resume when you can have a conversation with it?"*

---

## Purpose

Instead of a lengthy multi-page portfolio, `nishad.exe` keeps the site focused on three clean pages—Home (`/`), Projects (`/projects/`), and the dedicated AI chatbot (`/chat/`)—so recruiters, HR professionals, and engineers can quickly review Nishad's background, download his resume, and have a natural conversation with his interactive professional representative.

This is a hands-on AI engineering learning project exploring LLM API integration, prompt engineering, session-based conversation history, latency optimization, and genuine response streaming. It is intentionally simple and not a production-grade AI system.

---

## Technology Stack

- **Backend:** Python, Django, Groq Python SDK (`openai/gpt-oss-120b` default), `python-dotenv`, `pypdf`, SQLite (Django sessions), WhiteNoise, Gunicorn
- **Frontend:** HTML5, CSS3, Vanilla JavaScript, Django templates

---

## Setup & Running Locally

### 1. Create and activate a virtual environment

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Copy `.env.example` to `.env` and fill in your environment variables (such as `GROQ_API_KEY` and `DJANGO_SECRET_KEY`) using `.env.example` as reference.

### 4. Add personal data files manually

`data/profile.txt` and `data/resume.pdf` are excluded from GitHub via `.gitignore`. Before running the app, create both files inside the `data/` directory:
- **`data/profile.txt`** — Plain-text summary of your professional background, skills, projects, experience, and education used as the LLM's reference context (exclude private details like phone numbers or home addresses).
- **`data/resume.pdf`** — Your resume PDF served by the download and preview endpoints.

### 5. Run database migrations (for Django sessions)

```bash
python manage.py migrate
```

### 6. Start the development server

```bash
python manage.py runserver
```

Visit `http://127.0.0.1:8000/`.

---

## Architecture & Performance Highlights

### Chunk-by-Chunk Response Streaming
- Instead of waiting for the entire LLM completion before replying, the backend uses Groq's `stream=True` API paired with Django's `StreamingHttpResponse` (`application/x-ndjson`) and `X-Accel-Buffering: no`.
- As Groq generates tokens, `stream_chat_completion()` yields visible text chunks immediately to `event_stream()`, which streams each piece live over HTTP to the browser—giving visitors instant, word-by-word feedback instead of staring at a static loading state.

### Lower Latency with `lru_cache`
- **Single reused Groq client (`core/chatbot.py`):** `get_groq_client()` is decorated with `@lru_cache(maxsize=1)` so the application creates one `Groq` client per worker process and reuses its underlying HTTP/TLS connection pool across requests, eliminating repeated client setup and TLS handshake latency.
- **Cached system prompt (`core/prompts.py`):** `get_system_prompt()` uses `@lru_cache(maxsize=1)` to load `data/profile.txt` and assemble the system prompt once in memory rather than reading from disk on every message.

### Conversation History
- Each visitor gets an independent temporary Django session backed by SQLite (`django.contrib.sessions.backends.db`), bounded by `CHAT_MAX_HISTORY_MESSAGES`.
- Completed `user` and `assistant` turns are persisted via `SessionStore` only after a stream finishes cleanly (and skipped if aborted or reset via **New conversation**).

---

## Updating Content

- **Professional information:** Update `data/profile.txt` and restart the server so the cached system prompt reloads. Keep private personal details (phone numbers, home address) out of `profile.txt`.
- **Resume PDF:** Replace `data/resume.pdf` (served as `Abdul_Kader_Nishad_Resume.pdf`).
- **Profile photograph:** Replace `static/images/profile.jpg`.
- **Projects & screenshots:** Update the `PROJECTS` list in `core/views.py` and place project images under `static/images/projects/`.

---

## Deployment Notes (Render Free Tier)

A [render.yaml](render.yaml) Blueprint is included for deployment on Render:

1. Push the repository to GitHub and create a **Blueprint** in Render (or configure a Python Web Service manually).
2. Set `GROQ_API_KEY` when prompted (`DEBUG=False`, `DJANGO_SECRET_KEY`, `GROQ_MODEL`, and Python version are configured in `render.yaml`).
3. Because `data/profile.txt` and `data/resume.pdf` are excluded from GitHub in `.gitignore`, provide them on your host during deployment (for example via Render Secret Files or a private deploy branch) so the chatbot and resume download endpoints can read them.
4. Build command:
   ```bash
   pip install -r requirements.txt && python manage.py migrate && python manage.py collectstatic --noinput
   ```
5. Start command (using Gunicorn + `gthread` workers so concurrent streaming requests don't block page loads):
   ```bash
   gunicorn config.wsgi:application --workers 1 --threads 4 --timeout 60 --bind 0.0.0.0:$PORT
   ```

---

## Known Limitations

- **Free hosting cold starts & ephemeral storage:** On free hosts like Render, the container sleeps after inactivity and restarts with a fresh SQLite database, clearing temporary visitor sessions.
- **Groq API limits:** Subject to Groq's free-tier rate and token quotas.
- **Learning project scope:** `nishad.exe` relies on curated prompt context rather than RAG or persistent conversation storage.
