"""URLs of recaps, kudos, day chat, follows and the calm list (slice SO2), mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import chatviews, followviews, recapviews, teamviews

app_name = "belonging"
urlpatterns = [
    path("recaps/<int:event>/", recapviews.show, name="recap"),
    path("recaps/<int:event>/share/", recapviews.share, name="recap_share"),
    path("recaps/<int:event>/kudos/<str:code>/", recapviews.send_kudos, name="kudos"),
    path("o/<slug:org>/manage/days/<int:pk>/outcome/", teamviews.outcome, name="outcome"),
    path("calm/", followviews.calm_list, name="calm"),
    path("following/", followviews.following, name="following"),
    path("following/going/", followviews.going, name="going"),
    path("o/<slug:org>/follow/", followviews.follow, name="follow"),
    path("o/<slug:org>/unfollow/", followviews.unfollow, name="unfollow"),
    path("opportunities/<int:event>/chat/", chatviews.room, name="chat"),
    path(
        "opportunities/<int:event>/chat/<int:message>/report/", chatviews.report, name="chat_report"
    ),
    path("opportunities/<int:event>/chat/<int:message>/block/", chatviews.block, name="chat_block"),
]
