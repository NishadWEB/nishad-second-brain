"""Views for portfolio pages, resume serving, and nishad.exe streaming chat API."""

from importlib import import_module
import json

from django.conf import settings
from django.http import FileResponse, Http404, JsonResponse, StreamingHttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from core.chatbot import (
    API_ERROR_MESSAGE,
    ChatServiceError,
    stream_chat_completion,
)

SUGGESTED_QUESTIONS = [
    "Tell me about Nishad.",
    "What is your primary tech stack?",
    "What projects have you built?",
    "Tell me about your internship experience.",
    "What are you currently learning?",
    "Why did you build this chatbot?",
]

PROJECTS = [
    {
        "slug": "nishad-exe",
        "title": "nishad.exe",
        "subtitle": "AI-Integrated Personal Portfolio",
        "featured": True,
        "description": (
            "An AI-integrated personal portfolio developed as part of my AI engineering "
            "learning journey. Built to let visitors converse directly with my background "
            "using genuine response streaming and session context—designed as a learning "
            "project rather than a production-grade AI system."
        ),
        "technologies": [
            "Python",
            "Django",
            "Groq SDK",
            "HTML5",
            "CSS3",
            "Vanilla JS",
            "SQLite",
        ],
        "features": [
            "Genuine incremental LLM streaming via Django StreamingHttpResponse and NDJSON",
            "Session-isolated conversation history with bounded context windows",
            "Strict prompt engineering with accuracy, scope, and privacy boundaries",
        ],
        "image": "images/projects/nishad-exe/placeholder.svg",
        "image_alt": "nishad.exe portfolio and AI chatbot preview placeholder",
        "github_url": None,
        "live_url": None,
        "ask_prompt": "Why did you build nishad.exe and how does streaming work?",
    },
    {
        "slug": "workpilot",
        "title": "WorkPilot",
        "subtitle": "Project & Task Management Platform",
        "featured": False,
        "description": (
            "A decoupled Django and Django REST Framework application for project and "
            "task management where templates consume REST APIs via Fetch with automatic "
            "JWT refresh and role-based permissions."
        ),
        "technologies": [
            "Python",
            "Django",
            "DRF",
            "JWT",
            "PostgreSQL",
            "Celery",
            "Redis",
        ],
        "features": [
            "Decoupled Django templates consuming DRF REST APIs with automatic JWT refresh",
            "Role-based permissions and PostgreSQL reliability using atomic transactions",
            "Single-query analytics and Celery with Redis for background task processing",
        ],
        "image": "images/projects/workpilot/placeholder.svg",
        "image_alt": "WorkPilot project preview placeholder",
        "github_url": "https://github.com/NishadWEB/workpilot",
        "live_url": None,
        "ask_prompt": "Tell me about WorkPilot and how it was implemented.",
    },
    {
        "slug": "medidiag",
        "title": "MediDiag",
        "subtitle": "AI-Powered Healthcare Recommendation System",
        "featured": False,
        "description": (
            "A full-stack healthcare recommendation system developed in a team of four, "
            "allowing users to enter symptoms and receive possible health conditions, "
            "recommendations, and AI chatbot assistance."
        ),
        "technologies": [
            "Node.js",
            "Python",
            "HTML",
            "CSS",
            "JavaScript",
            "OpenAI API",
        ],
        "features": [
            "Symptom input workflow returning possible health conditions and guidance",
            "AI-powered healthcare chatbot built with the OpenAI API for health queries",
            "Team-built full-stack application connecting frontend UI with backend services",
        ],
        "image": "images/projects/medidiag/placeholder.svg",
        "image_alt": "MediDiag project preview placeholder",
        "github_url": "https://github.com/NishadWEB/Preliminary-diagnosis-webApp",
        "live_url": None,
        "ask_prompt": "Tell me about MediDiag and how the AI chatbot was integrated.",
    },
    {
        "slug": "quickbite",
        "title": "QuickBite",
        "subtitle": "Food Delivery Backend",
        "featured": False,
        "description": (
            "A RESTful backend service for a food delivery platform designed and "
            "developed with Java, Spring Boot, and PostgreSQL, featuring layered "
            "security and role-based access control."
        ),
        "technologies": [
            "Java",
            "Spring Boot",
            "Spring Security",
            "JWT",
            "PostgreSQL",
        ],
        "features": [
            "RESTful APIs for food delivery workflows persisted in PostgreSQL",
            "JWT-based authentication implemented with Spring Security",
            "Role-based access control (RBAC) for Customers, Restaurants, and Delivery Partners",
        ],
        "image": "images/projects/quickbite/placeholder.svg",
        "image_alt": "QuickBite backend preview placeholder",
        "github_url": "https://github.com/NishadWEB/QuickBite-backend",
        "live_url": None,
        "ask_prompt": "Tell me about QuickBite and how you designed its RBAC security.",
    },
    {
        "slug": "daily-lens",
        "title": "The Daily Lens",
        "subtitle": "Wagtail CMS News Portal Demo",
        "featured": False,
        "description": (
            "A news portal demo built using Wagtail CMS on top of Django to explore "
            "structured editorial publishing, modular content blocks, and role-based "
            "content governance."
        ),
        "technologies": [
            "Python",
            "Django",
            "Wagtail CMS",
        ],
        "features": [
            "Page models, content panels, StreamField blocks, snippets, and page hierarchy",
            "Image management and editorial publishing workflows",
            "Revisions, moderation workflows, scheduled publishing, and permissions",
        ],
        "image": "images/projects/daily-lens/placeholder.svg",
        "image_alt": "The Daily Lens Wagtail CMS preview placeholder",
        "github_url": None,
        "live_url": None,
        "ask_prompt": "Tell me about The Daily Lens and your experience with Wagtail CMS.",
    },
]


def _ndjson_line(payload: dict) -> bytes:
    return (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")


def _extract_user_message(request) -> tuple[str | None, JsonResponse | None]:
    """Parse and validate the visitor's chat message from the JSON request body."""
    # try:
    payload = json.loads(request.body.decode("utf-8"))
    # except (UnicodeDecodeError, json.JSONDecodeError):
        # return None, JsonResponse({"error": "Invalid request payload."}, status=400)

    # if not isinstance(payload, dict):
    #     return None, JsonResponse({"error": "Invalid request payload."}, status=400)

    raw_message = payload.get("message")
    # if not isinstance(raw_message, str):
    #     return None, JsonResponse({"error": "Please enter a message."}, status=400)

    user_message = raw_message.strip()
    # if not user_message:
    #     return None, JsonResponse({"error": "Please enter a message before sending."}, status=400)

    if len(user_message) > settings.CHAT_MAX_MESSAGE_LENGTH:
        return None, JsonResponse(
            {
                "error": (
                    f"Message is too long. Please keep it under "
                    f"{settings.CHAT_MAX_MESSAGE_LENGTH} characters."
                )
            },
            status=400,
        )

    return user_message, None


def _save_chat_turn(
    session_key: str, reset_gen: int, user_message: str, assistant_reply: str
) -> None:
    """Persist a completed turn into the visitor's Django session."""
    session_engine = import_module(settings.SESSION_ENGINE)
    store = session_engine.SessionStore(session_key=session_key)

    # Skip saving if the visitor clicked "New conversation" while streaming.
    if int(store.get("chat_reset_gen", 0)) != reset_gen:
        return

    history = list(store.get("chat_history", []))
    history.append({"role": "user", "content": user_message})
    history.append({"role": "assistant", "content": assistant_reply})

    max_msgs = settings.CHAT_MAX_HISTORY_MESSAGES
    if max_msgs > 0 and len(history) > max_msgs:
        history = history[-max_msgs:]

    store["chat_history"] = history
    store.save()


@require_GET
def home_view(request):
    return render(request, "index.html", {"active_page": "home"})


@require_GET
def projects_view(request):
    featured_project = next((p for p in PROJECTS if p["featured"]), None)
    other_projects = [p for p in PROJECTS if not p["featured"]]
    return render(request, "projects.html", {"active_page": "projects", "featured_project": featured_project, "projects": other_projects},)


@require_GET
def chat_view(request):
    history = request.session.get("chat_history", [])
    prefill = request.GET.get("q", "").strip()[: settings.CHAT_MAX_MESSAGE_LENGTH]
    return render(
        request,
        "chat.html",
        {
            "active_page": "chat",
            "chat_history": history,
            "suggested_questions": SUGGESTED_QUESTIONS,
            "prefill_question": prefill,
            "max_message_length": settings.CHAT_MAX_MESSAGE_LENGTH,
        },
    )


@require_POST
def chat_api_view(request):
    print("Request reached chat_api_view")
    user_message, error_response = _extract_user_message(request)
    if error_response:
        return error_response

    # Ensure session exists and is saved before StreamingHttpResponse starts.
    if not request.session.session_key:
        request.session.create()
    request.session.setdefault("chat_history", [])
    request.session.setdefault("chat_reset_gen", 0)
    request.session.save()

    session_key = request.session.session_key
    history = list(request.session.get("chat_history", []))
    reset_gen = int(request.session.get("chat_reset_gen", 0))

    def event_stream():
        parts = []
        try:
            for delta in stream_chat_completion(history, user_message):
                parts.append(delta)
                yield _ndjson_line({"type": "delta", "content": delta})

            full_response = "".join(parts).strip()
            if not full_response:
                yield _ndjson_line({"type": "error", "message": API_ERROR_MESSAGE})
                return

            _save_chat_turn(session_key, reset_gen, user_message, full_response)
            yield _ndjson_line({"type": "done"})
            
        except ChatServiceError as exc:
            yield _ndjson_line({"type": "error", "message": str(exc)})
        except GeneratorExit:
            raise
        except Exception:
            yield _ndjson_line({"type": "error", "message": API_ERROR_MESSAGE})

    response = StreamingHttpResponse(
        event_stream(),
        content_type="application/x-ndjson; charset=utf-8",
    )
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response


@require_POST
def chat_reset_view(request):
    request.session["chat_history"] = []
    request.session["chat_reset_gen"] = int(request.session.get("chat_reset_gen", 0)) + 1
    request.session.save()
    return JsonResponse({"status": "ok"})


@require_GET
def resume_download_view(request):
    pdf_path = settings.RESUME_PDF_PATH
    if not pdf_path.exists():
        raise Http404("Resume file not found.")
    return FileResponse(
        pdf_path.open("rb"),
        as_attachment=True,
        filename=settings.RESUME_DOWNLOAD_FILENAME,
        content_type="application/pdf",
    )


@require_GET
def resume_view(request):
    pdf_path = settings.RESUME_PDF_PATH
    if not pdf_path.exists():
        raise Http404("Resume file not found.")
    return FileResponse(
        pdf_path.open("rb"),
        as_attachment=False,
        filename=settings.RESUME_DOWNLOAD_FILENAME,
        content_type="application/pdf",
    )