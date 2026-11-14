"""URLs for reviews, coordinator ratings and endorsements, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import team, views

app_name = "ratings"
urlpatterns = [
    path("o/<slug:org>/reviews/", views.reviews, name="reviews"),
    path("o/<slug:org>/review/", views.write, name="write"),
    path("o/<slug:org>/review/delete/", views.delete, name="delete"),
    path("o/<slug:org>/review/rate/", views.rate, name="rate"),
    path("o/<slug:org>/reviews/<int:pk>/report/", views.report, name="report"),
    path("o/<slug:org>/manage/volunteers/endorsements/", team.volunteers, name="volunteers"),
    path("o/<slug:org>/manage/volunteers/reviews/", team.feedback, name="feedback"),
    path("o/<slug:org>/manage/volunteers/reviews/<int:pk>/reply/", team.reply, name="reply"),
    path(
        "o/<slug:org>/manage/volunteers/<int:user_id>/endorse/", team.endorse_page, name="endorse"
    ),
    path("feedback/", views.mine, name="mine"),
    path("feedback/endorsements/<int:pk>/", views.answer, name="answer"),
]
