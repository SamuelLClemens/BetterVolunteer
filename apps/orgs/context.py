"""Template context: the organizations a signed-in person belongs to, for the account menu."""

from django.urls import reverse

from . import services


def my_organizations(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or user.pk is None:
        return {}
    return {
        "my_organizations": [
            {"name": mine.org.name, "url": reverse("orgs:dashboard", kwargs={"org": mine.org.slug})}
            for mine in services.memberships_of(user)
        ]
    }
