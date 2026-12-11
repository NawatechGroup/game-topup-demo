"""Root conftest: shared pytest plugins for every test folder.

tests/bdd_steps.py is loaded as a plugin, so its Gherkin steps work in every
feature file, including the QA agent's tests in tests/qa_agent/.
"""

import pytest

pytest_plugins = ["tests.bdd_steps"]


def pytest_collection_modifyitems(items):
    """Give every Gherkin scenario the test database.

    pytest-bdd asks for fixtures while the scenario runs, which pytest-django
    can't see in advance, so scenarios are marked here instead of in each file.
    """
    for item in items:
        if "_pytest_bdd_example" in getattr(item, "fixturenames", ()):
            item.add_marker(pytest.mark.django_db)
