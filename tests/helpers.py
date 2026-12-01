"""Shared factories for the test suite.

Unit tests use small engine configurations (a minimum cohort
of 2 instead of 25, small fees) so the mechanics can be
exercised with two or three participants. Every parameter
they override is a stated engine parameter; the production
defaults stand in EngineConfig and are what the scenario
runs with, apart from its noted reporting threshold.
"""

from decimal import Decimal

from data_royalty_pool.engine import Engine, EngineConfig
from data_royalty_pool.registry import Registry

SECRET = b"test-secret"
SALT = b"test-salt"


def make_registry():
    return Registry(secret=SECRET, master_salt=SALT)


def make_engine(**overrides):
    params = {"min_cohort_size": 2}
    params.update(overrides)
    registry = make_registry()
    engine = Engine(registry, EngineConfig(**params))
    return engine


def add_participant(engine, pid, volumes, purposes=("ads",), attested=True,
                    verified=True, canary=False, age=30, month=0):
    registry = engine.registry
    registry.add_participant(
        pid, "Synthetic %s" % pid, age_years=age,
        verified_for_payout=verified, canary=canary,
    )
    for purpose in purposes:
        for category in volumes:
            registry.grant(pid, category, purpose, month)
    for category, count in volumes.items():
        items = ["%s/%s/%d" % (pid, category, i) for i in range(count)]
        registry.register_items(pid, category, items, month,
                                attested=attested)
    return pid
