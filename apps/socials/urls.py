"""URLs of after-good socials (slice SO3), mounted under each language prefix (paths and names: docs/SITEMAP.md): a member's answer and asking a crew, and the team's page for both kinds of organization."""

from django.urls import path

from . import manageviews, views

app_name = "socials"
urlpatterns = [
    path("socials/<int:pk>/reply/", views.reply, name="reply"),
    path("socials/<int:pk>/crew/<int:crew>/", views.ask_crew, name="ask_crew"),
    path("o/<slug:org>/manage/socials/", manageviews.page, name="manage"),
]
