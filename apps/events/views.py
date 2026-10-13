"""Volunteer days: the opportunities page now; detail, calendar and organiser pages arrive in slice C4."""

from django.shortcuts import render
from django.views.decorators.http import require_safe


@require_safe
def opportunities(request):
    """Opportunities near you, open without an account; empty until volunteer days exist (C4), searchable in C5."""
    return render(request, "events/list.html")
