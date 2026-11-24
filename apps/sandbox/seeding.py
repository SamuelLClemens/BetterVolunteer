"""Run the registered seed steps and rebuild the made-up world."""

from django.core.management import call_command
from django.db import transaction

from . import guard, registry


def run():
    """Run every seed step in order; returns the lines to print. Refuses outside the sandbox."""
    guard.require_for_command()
    lines = []
    for step in registry.seeds():
        with transaction.atomic():
            step.run()
        lines.append(f"seeded: {step.name}")
    lines.extend(f"waiting: {why}" for why in registry.PENDING_PEOPLE.values())
    return lines


def reset():
    """Empty every table of the sandbox database, then seed again."""
    guard.require_for_command()
    call_command("flush", interactive=False, verbosity=0)
    return run()
