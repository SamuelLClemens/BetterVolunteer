"""URLs for organizations, mounted under each language prefix (paths and names: docs/SITEMAP.md)."""

from django.urls import path

from . import browse, imported, listed, profile, proof, removal, review, team, views

app_name = "orgs"
urlpatterns = [
    path("nonprofits/find/", listed.find, name="find"),
    path("nonprofits/browse/", browse.start, name="browse_start"),
    path("nonprofits/<str:country>/browse/", browse.browse, name="browse"),
    path("nonprofits/<str:country>/<str:number>/", listed.listed, name="listed"),
    path("nonprofits/<str:country>/<str:number>/removal/", removal.ask, name="removal"),
    path("o/new/", views.new, name="new"),
    path("o/<slug:org>/", views.page, name="page"),
    path("o/<slug:org>/manage/", views.dashboard, name="dashboard"),
    path("o/<slug:org>/manage/team/", team.team, name="team"),
    path("o/<slug:org>/manage/page/", views.edit, name="edit"),
    path("o/<slug:org>/manage/page/banner/", profile.banner, name="banner"),
    path("o/<slug:org>/manage/imported/", imported.imported, name="imported"),
    path("o/<slug:org>/manage/proof/", proof.proof, name="proof"),
    path("o/<slug:org>/manage/proof/<int:pk>/delete/", proof.delete, name="proof_delete"),
    path("proof/<int:pk>/", proof.file, name="proof_file"),
    path("review/", review.queue, name="review_queue"),
    path("review/<int:pk>/", review.review, name="review"),
    path("invitations/<int:pk>/", team.invitation, name="invitation"),
]
