"""Generates the synthetic bank: 100 customers and 1,742 transactions. Deterministic for a seed.

Everything here is SIMULATED. Names come from Faker's Indian locale; numbers are random.
"""

import itertools
import math
import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from faker import Faker

from aus_mockdata import spec
from aus_mockdata.rates import fd_rate, load_rates
from aus_shared.banking import AccountType

PAISE = Decimal("0.01")

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class SavingsAccount:
    number: str
    type: AccountType
    balance: Decimal


@dataclass
class FixedDeposit:
    number: str
    principal: Decimal
    rate_pct: Decimal
    start_date: date
    maturity_date: date


@dataclass
class Loan:
    number: str
    loan_type: str
    outstanding: Decimal
    emi: Decimal
    emis_paid: int
    emis_left: int
    next_due_date: date
    due_day: int


@dataclass
class DebitCard:
    last4: str
    ecom_on: bool
    pos_on: bool
    atm_on: bool


@dataclass
class CreditCard:
    last4: str
    card_type: str
    account_number: str
    outstanding: Decimal
    credit_limit: Decimal
    bill_date: date
    due_date: date


@dataclass
class Customer:
    cif_id: str
    name: str
    mobile: str
    dob: date
    accounts: list[SavingsAccount]
    debit_card: DebitCard
    fixed_deposit: FixedDeposit | None = None
    loan: Loan | None = None
    credit_card: CreditCard | None = None

    @property
    def is_senior(self) -> bool:
        return _age(self.dob, spec.AS_OF) >= 60


@dataclass
class Transaction:
    account_number: str
    txn_date: date
    description: str
    cr_dr: str  # "CR" or "DR"
    amount: Decimal


@dataclass
class Dataset:
    customers: list[Customer]
    transactions: list[Transaction] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Reference values (illustrative)
# ---------------------------------------------------------------------------

ACCOUNT_TYPE_WEIGHTS = {
    AccountType.BSBDA: 10,
    AccountType.VIKAAS: 10,
    AccountType.DIGITAL: 30,
    AccountType.VALUE: 20,
    AccountType.PLATINUM: 15,
    AccountType.ROYALE: 15,
}
BALANCE_RANGE = {  # rupees, drawn log-uniformly
    AccountType.BSBDA: (200, 25_000),
    AccountType.VIKAAS: (1_000, 80_000),
    AccountType.DIGITAL: (2_000, 3_00_000),
    AccountType.VALUE: (10_000, 5_00_000),
    AccountType.PLATINUM: (50_000, 15_00_000),
    AccountType.ROYALE: (2_00_000, 50_00_000),
}
ACCOUNT_COUNT_WEIGHTS = {1: 30, 2: 40, 3: 30}
P_FIXED_DEPOSIT, P_LOAN, P_CREDIT_CARD = 0.70, 0.50, 0.65

FD_TENURES = {182: 10, 365: 25, 444: 20, 730: 20, 1095: 15, 1825: 10}  # days -> weight

LOAN_TYPES = {  # type -> (principal range, tenure months range, annual rate range %)
    "Home loan": ((8_00_000, 60_00_000), (180, 300), (8.75, 10.5)),
    "Car loan": ((3_00_000, 12_00_000), (36, 84), (9.25, 11.5)),
    "Two-wheeler loan": ((50_000, 2_00_000), (12, 48), (10.5, 14.0)),
    "Personal loan": ((50_000, 8_00_000), (12, 60), (11.5, 18.0)),
    "Gold loan": ((30_000, 5_00_000), (6, 24), (9.5, 14.5)),
    "Business loan": ((2_00_000, 25_00_000), (24, 84), (12.0, 18.0)),
}

CREDIT_CARDS = {  # type -> (weight, limit range)
    "LIT": (20, (30_000, 1_50_000)),
    "Altura": (20, (25_000, 1_00_000)),
    "Altura Plus": (15, (50_000, 2_00_000)),
    "Vetta": (15, (1_00_000, 4_00_000)),
    "Zenith": (10, (3_00_000, 8_00_000)),
    "Zenith+": (5, (5_00_000, 15_00_000)),
    "ixigo AU": (15, (50_000, 2_00_000)),
}

MERCHANTS = [
    "Swiggy", "Zomato", "BigBasket", "Amazon", "Flipkart", "Myntra", "DMart", "Reliance Smart",
    "Uber", "Ola", "IRCTC", "BookMyShow", "Apollo Pharmacy", "Croma", "Nykaa",
]  # fmt: skip
CARD_MERCHANTS = [
    "Amazon", "Flipkart", "IndiGo", "MakeMyTrip", "Indian Oil", "Swiggy", "Croma", "Tanishq",
    "Decathlon", "Lifestyle", "Zomato", "Apollo Hospitals",
]  # fmt: skip
CITIES = ["Jaipur", "Jodhpur", "Udaipur", "Ajmer", "Kota", "Delhi", "Mumbai", "Ahmedabad", "Indore"]
EMPLOYERS = [
    "Marudhar Logistics Pvt Ltd", "Pink City Infotech", "Shree Ganesh Textiles",
    "Aravali Agro Foods", "Thar Solar Systems", "Hawa Mahal Hospitality",
]  # fmt: skip
BILLS = [("BBPS/JVVNL electricity", 400, 4_500), ("Airtel postpaid", 299, 1_499),
         ("Jio recharge", 199, 999), ("BBPS/LIC premium", 2_000, 25_000),
         ("BBPS/PHED water bill", 150, 900)]  # fmt: skip


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------


def _money(x: float) -> Decimal:
    return Decimal(str(x)).quantize(PAISE, rounding=ROUND_HALF_UP)


def _age(dob: date, on: date) -> int:
    return on.year - dob.year - ((on.month, on.day) < (dob.month, dob.day))


def _next_day_of_month(day: int, after: date) -> date:
    candidate = after.replace(day=day)
    if candidate <= after:
        month, year = (after.month % 12) + 1, after.year + (after.month // 12)
        candidate = date(year, month, day)
    return candidate


def _last_day_of_month_on_or_before(day: int, on: date) -> date:
    candidate = on.replace(day=day)
    if candidate > on:
        month = on.month - 1 or 12
        year = on.year - (1 if on.month == 1 else 0)
        candidate = date(year, month, day)
    return candidate


def _months_back(d: date, months: int) -> date:
    month_index = d.year * 12 + (d.month - 1) - months
    return date(month_index // 12, month_index % 12 + 1, d.day)


class _Generator:
    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)
        self.fake = Faker("en_IN")
        self.fake.seed_instance(seed)
        self.rates = load_rates()
        self.used_numbers: set[str] = set()
        self.used_mobiles: set[str] = set()

    # --- helpers -----------------------------------------------------------
    def weighted(self, weights: dict):
        return self.rng.choices(list(weights), weights=list(weights.values()))[0]

    def log_uniform(self, lo: float, hi: float) -> float:
        return math.exp(self.rng.uniform(math.log(lo), math.log(hi)))

    def number(self, first_digit: str, length: int, taken_last4: set[str]) -> str:
        """A unique number whose last 4 digits are unique within the customer."""
        while True:
            n = first_digit + "".join(str(self.rng.randrange(10)) for _ in range(length - 1))
            if n not in self.used_numbers and n[-4:] not in taken_last4:
                self.used_numbers.add(n)
                taken_last4.add(n[-4:])
                return n

    def last4(self, taken: set[str]) -> str:
        while True:
            v = f"{self.rng.randrange(10_000):04d}"
            if v not in taken:
                taken.add(v)
                return v

    def mobile(self) -> str:
        while True:
            m = self.rng.choice("6789") + f"{self.rng.randrange(10**9):09d}"
            if m not in self.used_mobiles:
                self.used_mobiles.add(m)
                return m

    # --- products ----------------------------------------------------------
    def customer(self, index: int) -> Customer:
        cif = f"CIF{index:07d}"
        forced_accounts = spec.DEMO_CUSTOMERS.get(cif)
        taken: set[str] = set()

        n_accounts = forced_accounts or self.weighted(ACCOUNT_COUNT_WEIGHTS)
        types = [self.weighted(ACCOUNT_TYPE_WEIGHTS) for _ in range(n_accounts)]
        accounts = [
            SavingsAccount(
                number=self.number("2", 16, taken),
                type=t,
                balance=_money(self.log_uniform(*BALANCE_RANGE[t])),
            )
            for t in types
        ]
        age_days = self.rng.randint(21 * 365, 76 * 365)
        dob = spec.AS_OF - timedelta(days=age_days)
        c = Customer(
            cif_id=cif,
            name=f"{self.fake.first_name()} {self.fake.last_name()}",
            mobile=self.mobile(),
            dob=dob,
            accounts=accounts,
            debit_card=DebitCard(
                last4=self.last4(taken),
                ecom_on=self.rng.random() < 0.85,
                pos_on=self.rng.random() < 0.90,
                atm_on=self.rng.random() < 0.95,
            ),
        )
        full = forced_accounts is not None
        if full or self.rng.random() < P_FIXED_DEPOSIT:
            c.fixed_deposit = self.fixed_deposit(c, taken)
        if full or self.rng.random() < P_LOAN:
            c.loan = self.loan(taken)
        if full or self.rng.random() < P_CREDIT_CARD:
            c.credit_card = self.credit_card(taken)
        return c

    def fixed_deposit(self, c: Customer, taken: set[str]) -> FixedDeposit:
        tenure = self.weighted(FD_TENURES)
        start = spec.AS_OF - timedelta(days=self.rng.randint(20, tenure - 20))
        return FixedDeposit(
            number=self.number("3", 16, taken),
            principal=Decimal(round(self.log_uniform(25_000, 20_00_000), -3)).quantize(PAISE),
            rate_pct=fd_rate(self.rates, tenure, c.is_senior),
            start_date=start,
            maturity_date=start + timedelta(days=tenure),
        )

    def loan(self, taken: set[str]) -> Loan:
        loan_type = self.rng.choice(list(LOAN_TYPES))
        (p_lo, p_hi), (n_lo, n_hi), (r_lo, r_hi) = LOAN_TYPES[loan_type]
        principal = round(self.log_uniform(p_lo, p_hi), -3)
        n = self.rng.randint(n_lo, n_hi)
        r = self.rng.uniform(r_lo, r_hi) / 1200
        emi = principal * r * (1 + r) ** n / ((1 + r) ** n - 1)
        paid = self.rng.randint(1, max(1, n - 2))
        outstanding = principal * ((1 + r) ** n - (1 + r) ** paid) / ((1 + r) ** n - 1)
        due_day = self.rng.choice([5, 10, 15])
        return Loan(
            number=self.number("4", 16, taken),
            loan_type=loan_type,
            outstanding=_money(outstanding),
            emi=_money(emi),
            emis_paid=paid,
            emis_left=n - paid,
            next_due_date=_next_day_of_month(due_day, spec.AS_OF),
            due_day=due_day,
        )

    def credit_card(self, taken: set[str]) -> CreditCard:
        card_type = self.weighted({k: w for k, (w, _) in CREDIT_CARDS.items()})
        lo, hi = CREDIT_CARDS[card_type][1]
        limit = round(self.log_uniform(lo, hi), -4) or lo
        bill = _last_day_of_month_on_or_before(self.rng.choice([5, 12, 18, 25]), spec.AS_OF)
        return CreditCard(
            last4=self.last4(taken),
            card_type=card_type,
            account_number=self.number("5", 12, taken),
            outstanding=_money(limit * self.rng.uniform(0, 0.7)),
            credit_limit=Decimal(limit).quantize(PAISE),
            bill_date=bill,
            due_date=bill + timedelta(days=20),
        )

    # --- transactions ------------------------------------------------------
    def recent_dates(self, k: int, days: int = 45) -> list[date]:
        offsets = sorted(self.rng.sample(range(0, days), k))
        return [spec.AS_OF - timedelta(days=o) for o in offsets]

    def savings_txns(self, acc: SavingsAccount, k: int) -> list[Transaction]:
        scale = BALANCE_RANGE[acc.type][1] / 3_00_000
        out = []
        for d in self.recent_dates(k):
            kind = self.rng.choices(
                ["upi", "atm", "bill", "rent", "salary", "imps", "interest"],
                weights=[30, 12, 15, 6, 12, 15, 10],
            )[0]
            if kind == "upi":
                m = self.rng.choice(MERCHANTS)
                amt, desc, crdr = self.log_uniform(80, 6_000), f"UPI/{m}/{self._ref()}", "DR"
            elif kind == "atm":
                amt = self.rng.randint(1, 40) * 500
                desc, crdr = (
                    f"ATM WDL/{self.rng.choice(CITIES)}/{self.rng.randint(1000, 9999)}",
                    "DR",
                )
            elif kind == "bill":
                name, lo, hi = self.rng.choice(BILLS)
                amt, desc, crdr = self.rng.uniform(lo, hi), name, "DR"
            elif kind == "rent":
                amt = round(self.rng.uniform(6_000, 35_000), -2)
                desc, crdr = f"NEFT/{self.fake.first_name()} {self.fake.last_name()}/Rent", "DR"
            elif kind == "salary":
                hi = min(5_00_000, max(25_000, 1_50_000 * scale))
                amt = round(self.log_uniform(15_000, hi), -2)
                desc, crdr = f"SALARY/{self.rng.choice(EMPLOYERS)}", "CR"
            elif kind == "imps":
                amt = self.log_uniform(1_000, 50_000)
                desc, crdr = f"IMPS/{self.fake.first_name()} {self.fake.last_name()}", "CR"
            else:
                amt, desc, crdr = (
                    self.log_uniform(10, 2_000 * max(scale, 0.2)),
                    "Interest credited",
                    "CR",
                )
            out.append(Transaction(acc.number, d, desc, crdr, _money(amt)))
        return out

    def fd_txns(self, fd: FixedDeposit, k: int) -> list[Transaction]:
        """The booking, then interest credits spread evenly up to the snapshot date."""
        span = (spec.AS_OF - fd.start_date).days
        dates = [fd.start_date + timedelta(days=round(span * j / k)) for j in range(k)]
        out = [Transaction(fd.number, dates[0], "FD booked - deposit received", "CR", fd.principal)]
        for prev, d in itertools.pairwise(dates):
            gap = (d - prev).days
            interest = _money(float(fd.principal * fd.rate_pct) / 100 * gap / 365)
            out.append(Transaction(fd.number, d, "FD interest credited", "CR", interest))
        return out

    def loan_txns(self, loan: Loan, k: int) -> list[Transaction]:
        out = []
        last_due = _last_day_of_month_on_or_before(loan.due_day, spec.AS_OF)
        for i in range(k):
            d = _months_back(last_due, i)
            if i == k - 1 and k >= 4 and self.rng.random() < 0.15:
                out.append(
                    Transaction(loan.number, d, "EMI bounce charge", "DR", Decimal("500.00"))
                )
            else:
                out.append(
                    Transaction(loan.number, d, f"EMI received - {loan.loan_type}", "CR", loan.emi)
                )
        return out

    def card_txns(self, cc: CreditCard, k: int) -> list[Transaction]:
        out = []
        for j, d in enumerate(self.recent_dates(k, days=40)):
            if j == k - 1 and k >= 3:
                amt = _money(float(cc.credit_limit) * self.rng.uniform(0.05, 0.3))
                out.append(
                    Transaction(cc.account_number, d, "Payment received - thank you", "CR", amt)
                )
            else:
                m = self.rng.choice(CARD_MERCHANTS)
                amt = _money(self.log_uniform(150, min(60_000, float(cc.credit_limit) / 4)))
                out.append(Transaction(cc.account_number, d, f"POS/{m}", "DR", amt))
        return out

    def _ref(self) -> str:
        return "".join(str(self.rng.randrange(10)) for _ in range(12))

    def transactions(self, customers: list[Customer]) -> list[Transaction]:
        products: list[tuple[str, object]] = []
        for c in customers:
            products += [("savings", a) for a in c.accounts]
            if c.fixed_deposit:
                products.append(("fd", c.fixed_deposit))
            if c.loan:
                products.append(("loan", c.loan))
            if c.credit_card:
                products.append(("cc", c.credit_card))

        counts = [spec.MAX_TRANSACTIONS_PER_ACCOUNT] * len(products)
        excess = sum(counts) - spec.TRANSACTIONS
        if excess < 0:
            raise RuntimeError(f"only {sum(counts)} transaction slots for {spec.TRANSACTIONS}")
        while excess:
            i = self.rng.randrange(len(counts))
            if counts[i] > 1:
                counts[i] -= 1
                excess -= 1

        out: list[Transaction] = []
        makers = {"savings": self.savings_txns, "fd": self.fd_txns,
                  "loan": self.loan_txns, "cc": self.card_txns}  # fmt: skip
        for (kind, product), k in zip(products, counts, strict=True):
            out += makers[kind](product, k)
        out.sort(key=lambda t: (t.account_number, -t.txn_date.toordinal()))  # newest first
        return out


def generate(seed: int = spec.SEED) -> Dataset:
    g = _Generator(seed)
    customers = [g.customer(i) for i in range(1, spec.CUSTOMERS + 1)]
    return Dataset(customers=customers, transactions=g.transactions(customers))
