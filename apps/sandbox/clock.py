"""The Clock: run one registered daily job now and say what it printed."""

from . import registry


def run(key):
    """The lines a job printed, or None for an unknown key."""
    for job in registry.jobs():
        if job.key == key:
            return job.run()
    return None
