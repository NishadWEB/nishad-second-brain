"""URL routing for core portfolio pages and API endpoints."""

from django.urls import path

from core import views

urlpatterns = [
    path("", views.home_view, name="home"),
    path("projects/", views.projects_view, name="projects"),
    path("chat/", views.chat_view, name="chat"),

    path("api/chat/", views.chat_api_view, name="chat_api"),
    path("api/chat/reset/", views.chat_reset_view, name="chat_reset"),
    
    path("api/resume/download/", views.resume_download_view, name="resume_download"),
    path("api/resume/view/", views.resume_view, name="resume_view"),
]