"""The sandbox tools: Sign in as, Be a signed-out visitor, Outbox, Clock and Reset. Each answers 404 unless the sandbox setting is on and the host is named (guard.sandbox_only)."""

from dataclasses import replace

from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import translation
from django.views.decorators.http import require_POST

from apps.accounts import services as accounts

from . import clock, registry, seeding, signing
from .guard import sandbox_only
from .models import SandboxEmail
from .named import NAMED
from .people import BY_KEY, PEOPLE

BACKEND = "django.contrib.auth.backends.ModelBackend"


def _sign_in(request, key):
    person = BY_KEY.get(key)
    member = get_user_model().objects.filter(email=person.email).first() if person else None
    if member is None:
        raise Http404
    login(request, member, backend=BACKEND)
    with translation.override(person.language):
        return redirect(accounts.start_url(member))


def _row(request, person, **extra):
    url = reverse("sandbox:link", kwargs={"token": signing.token(person.key)})
    return {"person": person, "link": request.build_absolute_uri(url), **extra}


@sandbox_only
def index(request):
    """Sign in as: one tap per test person and the private link of each, then the supporting people some lines name, and the people who are not built yet."""
    rows = [_row(request, p) for p in PEOPLE]
    rows += [
        _row(request, replace(BY_KEY[key], what=what), also=n == 0)
        for n, (key, what) in enumerate(NAMED.items())
    ]
    return render(
        request, "sandbox/index.html", {"rows": rows, "pending": registry.PENDING_PEOPLE.values()}
    )


@sandbox_only
@require_POST
def sign_in(request):
    return _sign_in(request, request.POST.get("person", ""))


@sandbox_only
def link(request, token):
    key = signing.person_key(token)
    if key is None:
        raise Http404
    return _sign_in(request, key)


@sandbox_only
def sign_out(request):
    """The banner's "Be a signed-out visitor": a plain link (sandbox only), then the home page as a visitor sees it."""
    logout(request)
    return redirect("/")


@sandbox_only
def outbox(request):
    return render(request, "sandbox/outbox.html", {"emails": SandboxEmail.objects.all()[:200]})


@sandbox_only
def clock_page(request):
    ran = None
    if request.method == "POST":
        key = request.POST.get("job", "")
        lines = clock.run(key)
        if lines is None:
            raise Http404
        ran = {"key": key, "lines": lines or ["Nothing to do."]}
    return render(request, "sandbox/clock.html", {"jobs": registry.jobs(), "ran": ran})


@sandbox_only
def reset(request):
    """Rebuild the made-up world after a typed confirmation."""
    done = None
    if request.method == "POST":
        if request.POST.get("confirm", "").strip().lower() != "reset":
            messages.error(request, "Type the word reset to confirm.")
        else:
            done = seeding.reset()
            request.session.flush()  # the people were rebuilt, so every session is gone
    return render(request, "sandbox/reset.html", {"done": done})
