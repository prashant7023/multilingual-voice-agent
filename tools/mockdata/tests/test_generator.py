from collections import Counter

import pytest

from aus_mockdata import spec
from aus_mockdata.bank import generate
from aus_mockdata.rates import fd_rate, load_rates


@pytest.fixture(scope="module")
def ds():
    return generate()


def test_counts_match_the_brief(ds):
    assert len(ds.customers) == spec.CUSTOMERS
    assert len(ds.transactions) == spec.TRANSACTIONS


def test_generation_is_deterministic(ds):
    again = generate()
    assert [c.mobile for c in again.customers] == [c.mobile for c in ds.customers]
    assert [(t.account_number, t.amount) for t in again.transactions] == [
        (t.account_number, t.amount) for t in ds.transactions
    ]


def test_one_to_three_savings_accounts_each(ds):
    assert all(1 <= len(c.accounts) <= spec.MAX_ACCOUNTS_PER_CUSTOMER for c in ds.customers)


def test_ids_and_mobiles_are_unique(ds):
    assert len({c.cif_id for c in ds.customers}) == spec.CUSTOMERS
    assert len({c.mobile for c in ds.customers}) == spec.CUSTOMERS
    assert all(len(c.mobile) == 10 and c.mobile[0] in "6789" for c in ds.customers)


def test_last4_is_unique_within_each_customer(ds):
    """So 'the one ending 4821' always names exactly one product."""
    for c in ds.customers:
        endings = [a.number[-4:] for a in c.accounts] + [c.debit_card.last4]
        for product in (c.fixed_deposit, c.loan):
            if product:
                endings.append(product.number[-4:])
        if c.credit_card:
            endings += [c.credit_card.last4, c.credit_card.account_number[-4:]]
        assert len(endings) == len(set(endings)), c.cif_id


def test_at_most_five_transactions_per_account_and_all_owned(ds):
    per_account = Counter(t.account_number for t in ds.transactions)
    assert max(per_account.values()) <= spec.MAX_TRANSACTIONS_PER_ACCOUNT
    owned = set()
    for c in ds.customers:
        owned |= {a.number for a in c.accounts}
        owned |= {p.number for p in (c.fixed_deposit, c.loan) if p}
        if c.credit_card:
            owned.add(c.credit_card.account_number)
    assert set(per_account) <= owned


def test_amounts_positive_and_dates_not_after_snapshot(ds):
    assert all(t.amount > 0 and t.txn_date <= spec.AS_OF for t in ds.transactions)
    assert all(t.cr_dr in ("CR", "DR") for t in ds.transactions)


def test_demo_customers_hold_every_product(ds):
    by_cif = {c.cif_id: c for c in ds.customers}
    for cif, n_accounts in spec.DEMO_CUSTOMERS.items():
        c = by_cif[cif]
        assert len(c.accounts) == n_accounts
        assert c.fixed_deposit and c.loan and c.credit_card


def test_fixed_deposit_rates_come_from_the_rates_sheet(ds):
    rates = load_rates()
    for c in ds.customers:
        fd = c.fixed_deposit
        if fd:
            tenure = (fd.maturity_date - fd.start_date).days
            assert fd.rate_pct == fd_rate(rates, tenure, c.is_senior), c.cif_id
            assert fd.maturity_date > spec.AS_OF


def test_loans_are_internally_consistent(ds):
    for c in ds.customers:
        if c.loan:
            assert c.loan.emis_left >= 1 and c.loan.emis_paid >= 1
            assert c.loan.next_due_date > spec.AS_OF
            assert c.loan.outstanding > 0


def test_credit_card_outstanding_within_limit(ds):
    for c in ds.customers:
        if c.credit_card:
            assert 0 <= c.credit_card.outstanding <= c.credit_card.credit_limit
            assert c.credit_card.due_date > c.credit_card.bill_date
