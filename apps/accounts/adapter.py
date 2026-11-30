"""django-allauth hooks: invitation-only sign-up, start pages, the emailed link, passkeys and the authenticator app, stages that never trap, and passkey names."""

from allauth.account.adapter import DefaultAccountAdapter
from allauth.account.utils import get_next_redirect_url
from allauth.core import context
from allauth.mfa.adapter import DefaultMFAAdapter
from allauth.mfa.models import Authenticator
from allauth.utils import build_absolute_uri
from django.conf import settings
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from . import assisted, crypto, links, services

# allauth's stages, swapped for ours (stages.py): the code and verification stages never redirect Log in or Join,
# and the second step asks for the authenticator app only (a passkey is a way in, never a step after the link).
OUR_STAGES = {
    "allauth.mfa.stages.AuthenticateStage": "apps.accounts.stages.AuthenticateStage",
    "allauth.account.stages.LoginByCodeStage": "apps.accounts.stages.LoginByCodeStage",
    "allauth.account.stages.PhoneVerificationStage": "apps.accounts.stages.PhoneVerificationStage",
    "allauth.account.stages.EmailVerificationStage": "apps.accounts.stages.EmailVerificationStage",
    "allauth.mfa.webauthn.stages.PasskeySignupStage": "apps.accounts.stages.PasskeySignupStage",
}


class AccountAdapter(DefaultAccountAdapter):
    def clean_email(self, email):
        door = (
            getattr(context.request, "POST", {}).get("door") or "member"
        )  # the door the Join form came through
        if not services.may_join(email, door):
            raise ValidationError(
                _(
                    "Better Volunteer is open by invitation. Use the email address your invitation was sent to."
                )
            )
        return email

    def get_login_stages(self):
        return [OUR_STAGES.get(stage, stage) for stage in super().get_login_stages()]

    def get_login_redirect_url(self, request):
        return services.start_url(request.user)

    def get_signup_redirect_url(self, request):
        return services.after_join_url(request.user if request.user.is_authenticated else None)

    def send_mail(self, template_prefix, email, context):
        if assisted.is_assisted_address(email):
            return  # P2: an assisted member has no real address
        if template_prefix == "account/email/login_code":
            context = {**context, "link_url": self.sign_in_link(email)}
        super().send_mail(template_prefix, email, context)

    def sign_in_link(self, email):
        """A fresh one-click link for the account that owns `email` (None when there is none), or the code alone is sent."""
        user = links.user_for(email)
        if user is None:
            return None
        token = links.issue(user, email)
        return links.url(context.request, token, get_next_redirect_url(context.request))

    def send_account_already_exists_mail(self, email):
        # Someone who already has an account and used Join gets a way into it, not a code that was never made.
        login_url = build_absolute_uri(context.request, reverse("accounts:login"))
        self.send_mail(
            "account/email/account_already_exists",
            email,
            {"login_url": login_url, "link_url": self.sign_in_link(email)},
        )


class MfaAdapter(DefaultMFAAdapter):
    def generate_authenticator_name(self, user, type):
        """ "Passkey 1", "Passkey 2", ... instead of allauth's "Master key" and "Backup key"."""
        count = Authenticator.objects.filter(user_id=user.pk, type=type).count()
        return gettext("Passkey %(number)s") % {"number": count + 1}

    def get_public_key_credential_rp_entity(self):
        """Passkeys belong to `WEBAUTHN_RP_ID` (bettervolunteer.org in production), not to whichever host served the page."""
        entity = super().get_public_key_credential_rp_entity()
        return {**entity, "id": settings.WEBAUTHN_RP_ID or entity["id"]}

    def encrypt(self, text):
        return crypto.encrypt(text)

    def decrypt(self, encrypted_text):
        return crypto.decrypt(encrypted_text)
