"""The sandbox mail backend: it stores each message in the Outbox table and sends nothing, whatever the message or address."""

from django.core.mail.backends.base import BaseEmailBackend

from .models import SandboxEmail


class OutboxBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        for message in email_messages:
            SandboxEmail.objects.create(
                sender=message.from_email or "",
                recipients=", ".join([*message.to, *message.cc, *message.bcc]),
                subject=message.subject,
                body=message.body,
            )
        return len(email_messages)
