"""URLs for the professional side, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import views

app_name = "professional"
urlpatterns = [
    path("professional/", views.manage, name="manage"),
    path("professional/part/", views.part, name="part"),
    path("professional/links/new/", views.new_link, name="new_link"),
    path("professional/links/<int:pk>/revoke/", views.revoke_link, name="revoke_link"),
    path("u/<slug:handle>/professional/", views.member, name="member"),
    path("record/<str:token>/", views.shared, name="shared"),
]
