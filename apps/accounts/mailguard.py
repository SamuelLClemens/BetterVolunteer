"""No message ever leaves for an address ending in `.invalid` (P2: assisted members have no real address). The guard sits on every mail backend's `send_messages`, so it holds for any sender, now or later."""

from django.core.mail.backends.base import BaseEmailBackend


def _real(address):
    return not str(address).lower().rstrip(">. ").endswith(".invalid")


def _filtered(send_messages):
    def guarded(self, email_messages):
        kept = []
        for message in email_messages:
            message.to = [a for a in message.to if _real(a)]
            message.cc = [a for a in message.cc if _real(a)]
            message.bcc = [a for a in message.bcc if _real(a)]
            if message.recipients():
                kept.append(message)
        return send_messages(self, kept) if kept else 0

    guarded.__bv_guard__ = True
    return guarded


def _wrap(cls):
    own = cls.__dict__.get("send_messages")
    if own is not None and not getattr(own, "__bv_guard__", False):
        cls.send_messages = _filtered(own)


def _walk(cls):
    for sub in cls.__subclasses__():
        _wrap(sub)
        _walk(sub)


def install():
    """Wrap every backend loaded now and every one defined later."""
    _walk(BaseEmailBackend)
    previous = BaseEmailBackend.__dict__.get("__init_subclass__")
    if previous is not None and getattr(previous.__func__, "__bv_guard__", False):
        return

    def hook(cls, **kwargs):
        super(BaseEmailBackend, cls).__init_subclass__(**kwargs)
        _wrap(cls)

    hook.__bv_guard__ = True
    BaseEmailBackend.__init_subclass__ = classmethod(hook)
