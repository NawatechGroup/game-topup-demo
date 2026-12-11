"""The locked account step must fail with a clear 'Environment issue' message."""

import pytest

from tests.bdd_steps import logged_in_as_user


def test_locked_account_step_reports_an_environment_issue(seed):
    with pytest.raises(pytest.fail.Exception, match="Environment issue: test account 'dewi'"):
        logged_in_as_user(seed, "dewi")
