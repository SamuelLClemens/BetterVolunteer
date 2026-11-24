"""The sandbox registries a later slice extends in one short file: `@seed(name, order)` in apps/sandbox/seeds/<file>.py adds made-up data, `@job(key, label)` in apps/sandbox/jobs/<file>.py adds a daily job to the Clock page. Files in those two folders are found by themselves."""

import importlib
import pkgutil
from collections.abc import Callable
from dataclasses import dataclass

# HOOK (slice PV1): the teen volunteer, 16, needs an age band that does not exist yet. When PV1 adds it, a seed file creates that
# person with `people.PEOPLE` (add the entry, key "teen") and this line is deleted. Until then no minor account is faked.
PENDING_PEOPLE = {"teen": "Teen volunteer, 16: arrives with slice PV1 (the age band)."}


@dataclass(frozen=True)
class Seed:
    name: str
    order: int
    run: Callable


@dataclass(frozen=True)
class Job:
    key: str
    label: str
    run: Callable


SEEDS: list[Seed] = []
JOBS: list[Job] = []


def seed(name, order=50):
    """Register `run()` as a seed step. Steps run by order (people at 10 to 30, activity at 40 to 80), then name. A step must be safe to run twice."""

    def add(func):
        SEEDS.append(Seed(name, order, func))
        return func

    return add


def job(key, label):
    """Register a daily job; `run()` returns the lines it printed (see apps/sandbox/jobs/daily.py)."""

    def add(func):
        JOBS.append(Job(key, label, func))
        return func

    return add


def discover():
    """Import every file of the seeds and jobs folders once, so their decorators run."""
    for package in ("apps.sandbox.seeds", "apps.sandbox.jobs"):
        module = importlib.import_module(package)
        for info in pkgutil.iter_modules(module.__path__):
            importlib.import_module(f"{package}.{info.name}")


def seeds():
    discover()
    return sorted(SEEDS, key=lambda s: (s.order, s.name))


def jobs():
    discover()
    return list(JOBS)
