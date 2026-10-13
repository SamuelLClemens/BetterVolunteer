"""Member home: a signed-in person's start page; Now, Next, hours and level fill in as their slices arrive."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_safe


@require_safe
@login_required
def index(request):
    return render(request, "home/index.html")
