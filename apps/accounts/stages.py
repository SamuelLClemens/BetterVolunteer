"""allauth login stages that never pull a visitor off Log in or Join: a code page is reached by its own link only."""

from allauth.account import stages as account_stages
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
