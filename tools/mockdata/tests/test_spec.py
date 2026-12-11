from aus_mockdata import spec


def test_spec_matches_brief():
    assert spec.CUSTOMERS == 100
    assert spec.TRANSACTIONS == 1742
    assert spec.MAX_ACCOUNTS_PER_CUSTOMER == 3


def test_brief_figures_conflict_is_known():
    """Savings accounts alone cannot hold 1,742 'last 5' transactions; Phase 2 resolves it."""
    savings_max = (
        spec.CUSTOMERS * spec.MAX_ACCOUNTS_PER_CUSTOMER * spec.MAX_TRANSACTIONS_PER_ACCOUNT
    )
    assert savings_max < spec.TRANSACTIONS
