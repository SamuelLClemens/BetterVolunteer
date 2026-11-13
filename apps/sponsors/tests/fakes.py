"""A fake payment provider for tests only: it records what it was asked and returns a checkout address on example.test. Never used by the site, which has no provider."""

from apps.sponsors.payments import Checkout


class FakeProvider:
    name = "fake"

    def __init__(self):
        self.calls = []

    def start(self, *, reference, amount, currency, description, return_url):
        self.calls.append(
            {
                "reference": reference,
                "amount": amount,
                "currency": currency,
                "description": description,
                "return_url": return_url,
            }
        )
        return Checkout(url=f"https://pay.example.test/checkout/{reference}")
