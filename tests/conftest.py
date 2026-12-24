from pathlib import Path

import pytest

from marble import evidence, study
from marble.__main__ import load_config

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def root():
    return ROOT


@pytest.fixture(scope="session")
def config():
    return load_config(ROOT / "config.yml")


@pytest.fixture(scope="session")
def ev(config):
    return evidence.load(ROOT / "data", config)


@pytest.fixture(scope="session")
def result(ev, config):
    return study.run(ev, config)
