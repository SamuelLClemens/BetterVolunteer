"""The Wallet pass view (D6): a signed-in member's POST that answers with a redirect to "Add to Google Wallet". It 404s while the switch, the environment values or the printed card switch are not all on, so a switched-off site shows nothing."""

from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from . import googlewallet, passdata, wallet, walletconfig

LOGO = "core/img/icon-512.png"  # Google needs a PNG or JPG at a public https address


@require_POST
@login_required
@never_cache
def google(request):
    """Build this member's pass from their own card and send them to Google. Nothing is stored here; the key is never shown."""
    if not wallet.PROVIDERS["google"].ready():
        raise Http404
    config = walletconfig.settings()
    data = passdata.build(
        request.user,
        lambda token: request.build_absolute_uri(reverse("card_print_check", args=[token])),
        config.program_name,
        config.background_color,
    )
    try:
        link = googlewallet.save_link(
            walletconfig.google_credentials(),
            data,
            config.class_suffix,
            request.build_absolute_uri(static(LOGO)),
            config.origins,
        )
    except googlewallet.NoCredentials:
        raise Http404 from None
    return redirect(link)
