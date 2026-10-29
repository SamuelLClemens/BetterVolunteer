"""allauth login stages: never pull a visitor off Log in or Join (a code page is reached by its own link), and ask for the authenticator app only."""

from allauth.account import stages as account_stages
from allauth.mfa import stages as mfa_stages
from allauth.mfa.models import Authenticator
from allauth.mfa.utils import is_mfa_enabled
from allauth.mfa.webauthn import stages as passkey_stages


class NeverResumed:
    """allauth sends people who open Log in or Join to the stage they left unfinished; we show the form instead."""

    def is_resumable(self, request):
        return False


class LoginByCodeStage(NeverResumed, account_stages.LoginByCodeStage):
    pass


class PhoneVerificationStage(NeverResumed, account_stages.PhoneVerificationStage):
    pass


class EmailVerificationStage(NeverResumed, account_stages.EmailVerificationStage):
    pass


class PasskeySignupStage(NeverResumed, passkey_stages.PasskeySignupStage):
    pass


class AuthenticateStage(mfa_stages.AuthenticateStage):
    """The second step after an emailed link or code: only for people who turned the authenticator app on.

    allauth also asks for a passkey as a second step; here a passkey is a way in on its own, so someone who
    only has passkeys goes straight in after the link.
    """

    def _should_handle(self, request):
        user = self.login.user
        if user is None or not is_mfa_enabled(user, [Authenticator.Type.TOTP]):
            return False
        return super()._should_handle(request)
