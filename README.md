<div align="center">

# `nishad.exe` — Nishad's Second Brain

**My AI-integrated personal portfolio**

*"Why just read my resume when you can have a conversation with it?"*

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.2-092E20?style=flat-square&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Groq](https://img.shields.io/badge/Groq-SDK-F55036?style=flat-square)](https://groq.com/)
[![SQLite](https://img.shields.io/badge/Sessions-SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Render](https://img.shields.io/badge/Deploy-Render-46E3B7?style=flat-square&logo=render&logoColor=black)](render.yaml)

</div>

---

## About

Instead of building a long, traditional portfolio full of static sections, **`nishad.exe`** keeps things minimal across three pages—**Home**, **Projects**, and a dedicated **AI Chat**—so recruiters, HR professionals, and engineers can quickly check my background, download my resume, and have a natural conversation with an AI representative of my work.

I built this as a hands-on AI engineering learning project to practice LLM API integration, prompt engineering, conversation context management, and real-time response streaming—kept simple, readable, and easy to maintain.

---

## What Makes It Feel Fast & Responsive

- **Chunk-by-chunk real-time streaming:** Responses stream token by token using Groq's `stream=True` API and Django's `StreamingHttpResponse`, so visitors see words appear immediately instead of staring at a loading spinner until the entire answer finishes.
- **Lower latency with `lru_cache`:** Both the `Groq` client and the loaded system prompt are cached once per worker process with `@lru_cache(maxsize=1)`. Reusing a single `Groq` client keeps the underlying HTTP/TLS connection pool warm across messages instead of re-initializing and re-handshaking on every request.
- **Session-based memory:** Each visitor gets an independent temporary Django session stored in SQLite, keeping follow-up questions in context without permanently saving anyone's conversations.

---

## Tech Stack

- **Backend:** Python, Django, Groq Python SDK (`openai/gpt-oss-120b`), `python-dotenv`, `pypdf`, SQLite, WhiteNoise, Gunicorn
- **Frontend:** HTML5, CSS3, Vanilla JavaScript, Django Templates

---

## Run Locally

1. **Create and activate a virtual environment:**
   ```bash
   python -m venv .venv

   # Windows PowerShell
   .venv\Scripts\Activate.ps1

   # macOS / Linux
   source .venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment variables:**
   Copy `.env.example` to `.env` and fill in your values (such as `GROQ_API_KEY` and `DJANGO_SECRET_KEY`) using `.env.example` as your guide.

4. **Add your personal data files:**
   `data/profile.txt` and `data/resume.pdf` are ignored by Git so personal files aren't pushed publicly. Create both inside `data/` before running:
   - `data/profile.txt` — Plain-text summary of your skills, projects, experience, and education for the AI's context *(skip private details like phone numbers or home addresses)*.
   - `data/resume.pdf` — Your downloadable resume PDF.

5. **Migrate and run:**
   ```bash
   python manage.py migrate
   python manage.py runserver
   ```
   Open `http://127.0.0.1:8000/` in your browser.

---

## Deploying to Render

A [render.yaml](render.yaml) file is included if you want to deploy on Render's free tier:

- Connect your GitHub repo as a **Blueprint** (or set up a Python Web Service manually) and add your `GROQ_API_KEY` in the Render dashboard.
- Since `data/profile.txt` and `data/resume.pdf` are excluded from GitHub, make sure to add them on your host during deployment (for example via Render Secret Files or a private deploy branch).
- **Build command:** `pip install -r requirements.txt && python manage.py migrate && python manage.py collectstatic --noinput`
- **Start command:** `gunicorn config.wsgi:application --workers 1 --threads 4 --timeout 60 --bind 0.0.0.0:$PORT`

---

## Good to Know

- **Learning project scope:** `nishad.exe` relies on curated prompt context rather than RAG or permanent chat storage, and is not meant to be a production-grade AI system.
- **Free hosting behavior:** On free hosts like Render, cold starts reset `db.sqlite3`, clearing temporary active sessions.
- **Groq API limits:** Subject to Groq's free-tier rate and token quotas.
