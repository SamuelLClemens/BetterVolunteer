"""The donate page and its two wallet calls (BZ8b scaffold, OFF). Every one answers 404 until the whole gate of `pay.py` is open, and the wallet calls also need a provider that takes a browser wallet. Signed-in adults only. The page has no card or bank field; the browser's own wallet sheet or the provider's page takes them. Apple Pay and Google Pay need the Permissions-Policy `payment` feature, which is allowed for this page alone and only while the gate is open."""

import json
from functools import wraps

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.core import markets
from apps.rewards.scan import CURRENCY
from apps.sponsors import payments

from . import config, donations, pay, receipt


def gated(view):
    """404 while any layer of the gate is shut: the page does not exist then."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not pay.is_open():
            raise Http404
        return view(request, *args, **kwargs)

    return wrapper


def _wallet_only(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not pay.wallet_open():
            raise Http404
        return view(request, *args, **kwargs)

    return wrapper


def _json(request):
    try:
        data = json.loads(request.body[:4096] or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _error(error):
    return JsonResponse({"error": " ".join(error.messages)}, status=400)


@require_safe
@never_cache
@login_required
@gated
def donate(request):
    wallet = pay.wallet_open()
    limits = config.settings()
    country = markets.of(request)
    context = {
        "wallet": wallet,
        "methods": json.dumps(payments.wallet_provider().wallet_methods()) if wallet else "",
        "currency": CURRENCY[country],
        "min_amount": limits.donation_min_minor // 100,
        "max_amount": limits.donation_max_minor // 100,
        "receipt_text": receipt.wording(country),
    }
    response = render(request, "giving/donate.html", context)
    if wallet:
        response["Permissions-Policy"] = settings.PERMISSIONS_POLICY.replace(
            "payment=()", "payment=(self)"
        )
    return response


@require_POST
@never_cache
@login_required
@gated
def checkout(request):
    """Open the provider's own page for a gift; the wallet button is an addition to this, never a replacement."""
    try:
        amount = donations.to_minor(request.POST.get("amount", ""))
        url = donations.start_checkout(
            request.user,
            markets.of(request),
            amount,
            request.build_absolute_uri(reverse("giving:donate_money")),
        )
    except ValidationError as error:
        return render(
            request, "giving/donate.html", {"errors": error.messages, **_page(request)}, status=400
        )
    except PermissionDenied:
        raise Http404 from None
    return redirect(url)


def _page(request):
    limits = config.settings()
    return {
        "wallet": False,
        "currency": CURRENCY[markets.of(request)],
        "receipt_text": receipt.wording(markets.of(request)),
        "min_amount": limits.donation_min_minor // 100,
        "max_amount": limits.donation_max_minor // 100,
    }


@require_POST
@never_cache
@login_required
@_wallet_only
def wallet_start(request):
    """JSON in: the amount typed; out: what the wallet sheet shows (reference, total, currency, methods)."""
    try:
        minor = donations.to_minor(_json(request).get("amount", ""))
        payment = donations.start_wallet(request.user, markets.of(request), minor)
    except ValidationError as error:
        return _error(error)
    except PermissionDenied:
        raise Http404 from None
    return JsonResponse(
        {
            "reference": payment.reference,
            "currency": payment.currency,
            "value": f"{payment.amount // 100}.{payment.amount % 100:02d}",
            "methods": payments.wallet_provider().wallet_methods(),
        }
    )


@require_POST
@never_cache
@login_required
@_wallet_only
def wallet_finish(request):
    """JSON in: the reference and what the wallet returned (passed to the provider, never stored); out: whether the provider confirmed the charge."""
    data = _json(request)
    try:
        payment = donations.finish_wallet(
            request.user, str(data.get("reference", "")), data.get("details")
        )
    except PermissionDenied:
        raise Http404 from None
    return JsonResponse({"paid": payment.status == payment.PAID})
