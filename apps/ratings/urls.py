"""URLs for reviews, coordinator ratings, endorsements and (RT1) ratings of volunteers and red flags, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import aboutviews, recordviews, team, views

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
    # RT1: a nonprofit's ratings of volunteers and red flags (all 404 while the switch is off)
    path("o/<slug:org>/manage/volunteers/records/", recordviews.records_page, name="records"),
    path(
        "o/<slug:org>/manage/volunteers/<int:user_id>/rate/",
        recordviews.rate_page,
        name="rate_volunteer",
    ),
    path(
        "o/<slug:org>/manage/volunteers/<int:user_id>/flag/",
        recordviews.flag_page,
        name="flag_volunteer",
    ),
    path(
        "o/<slug:org>/manage/volunteers/records/<int:pk>/edit/",
        recordviews.edit_flag,
        name="edit_flag",
    ),
    path(
        "o/<slug:org>/manage/volunteers/records/<int:pk>/withdraw/",
        recordviews.withdraw_record,
        name="withdraw_record",
    ),
    path("feedback/nonprofits/", aboutviews.about_me, name="about_me"),
    path("feedback/nonprofits/<int:pk>/reply/", aboutviews.record_reply, name="record_reply"),
    path("feedback/nonprofits/<int:pk>/appeal/", aboutviews.record_appeal, name="record_appeal"),
]
