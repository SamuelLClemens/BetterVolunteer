"""django-allauth hooks: invitation-only sign-up, start pages, passkeys as an alternative to email codes, stages that never trap, and passkey names."""

from allauth.account.adapter import DefaultAccountAdapter
from allauth.core import context
from allauth.mfa.adapter import DefaultMFAAdapter
from allauth.mfa.models import Authenticator
from allauth.utils import build_absolute_uri
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from . import services

PASSKEY_SECOND_STEP = "allauth.mfa.stages.AuthenticateStage"
# allauth's stages, swapped for ours that never redirect Log in or Join (stages.py).
OUR_STAGES = {
    "allauth.account.stages.LoginByCodeStage": "apps.accounts.stages.LoginByCodeStage",
    "allauth.account.stages.PhoneVerificationStage": "apps.accounts.stages.PhoneVerificationStage",
    "allauth.account.stages.EmailVerificationStage": "apps.accounts.stages.EmailVerificationStage",
    "allauth.mfa.webauthn.stages.PasskeySignupStage": "apps.accounts.stages.PasskeySignupStage",
}


class AccountAdapter(DefaultAccountAdapter):
    def clean_email(self, email):
        if not services.may_join(email):
            raise ValidationError(
                _(
                    "Better Volunteer is open by invitation during the pilot. Use the email address your invitation was sent to."
                )
            )
        return email

    def get_login_stages(self):
        # A passkey signs a person in by itself; it is not a second step after an emailed code.
        stages = [stage for stage in super().get_login_stages() if stage != PASSKEY_SECOND_STEP]
        return [OUR_STAGES.get(stage, stage) for stage in stages]

    def get_login_redirect_url(self, request):
        return services.start_url(request.user)

    def get_signup_redirect_url(self, request):
        return services.after_join_url(request.user if request.user.is_authenticated else None)

    def send_account_already_exists_mail(self, email):
        # There are no passwords to recover, so the notice points to Log in.
        login_url = build_absolute_uri(context.request, reverse("accounts:login"))
        self.send_mail("account/email/account_already_exists", email, {"login_url": login_url})


class MfaAdapter(DefaultMFAAdapter):
    def generate_authenticator_name(self, user, type):
        """ "Passkey 1", "Passkey 2", ... instead of allauth's "Master key" and "Backup key"."""
        count = Authenticator.objects.filter(user_id=user.pk, type=type).count()
        return gettext("Passkey %(number)s") % {"number": count + 1}
