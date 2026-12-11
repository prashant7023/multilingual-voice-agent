from aus_mockdata import spec


def test_spec_matches_brief():
    assert spec.CUSTOMERS == 100
    assert spec.TRANSACTIONS == 1742
    assert spec.MAX_ACCOUNTS_PER_CUSTOMER == 3


def test_savings_alone_cannot_hold_the_briefs_transaction_count():
    """Why transactions span every product (decision 45)."""
    savings_max = (
        spec.CUSTOMERS * spec.MAX_ACCOUNTS_PER_CUSTOMER * spec.MAX_TRANSACTIONS_PER_ACCOUNT
    )
    assert savings_max < spec.TRANSACTIONS
