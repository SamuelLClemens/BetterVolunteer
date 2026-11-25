"""URLs of crews and bring a buddy (slice SO1), mounted under each language prefix (paths and names: docs/SITEMAP.md): a member's crews and one crew's private page, joining by an invitation link, the actions on a day's page and the page a buddy link opens."""

from django.urls import path

from . import buddyviews, dayviews, views

app_name = "crews"
urlpatterns = [
    path("crews/", views.mine, name="mine"),
    path("crews/new/", views.new, name="new"),
    path("crews/join/<str:token>/", views.join, name="join"),
    path("crews/<int:pk>/", views.page, name="page"),
    path("crews/<int:pk>/leave/", views.leave, name="leave"),
    path("crews/<int:pk>/link/", views.replace_link, name="link"),
    path("crews/<int:pk>/remove/<int:user>/", views.remove, name="remove"),
    path("crews/<int:pk>/days/<int:event>/", dayviews.sign_up, name="sign_up"),
    path("crews/held/<int:event>/confirm/", dayviews.confirm, name="confirm"),
    path("crews/held/<int:event>/release/", dayviews.release, name="release"),
    path("buddy/<int:event>/share/", dayviews.buddy_share, name="buddy_share"),
    path("buddy/<int:hold>/cancel/", dayviews.buddy_cancel, name="buddy_cancel"),
    path("buddy/<str:token>/", buddyviews.claim, name="buddy_claim"),
]
