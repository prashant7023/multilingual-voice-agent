import pytest

from aus_bank.audit.writer import InMemoryAuditWriter
from aus_bank.config import BankSettings
from aus_bank.control.context import Session
from aus_bank.control.registry import load_handlers
from aus_bank.control.sessions import InMemorySessionStore

TEST_TOKEN = "test-service-token"


@pytest.fixture(scope="session", autouse=True)
def _handlers() -> None:
    load_handlers()


@pytest.fixture
def settings() -> BankSettings:
    return BankSettings(
        _env_file=None,
        agent_service_token=TEST_TOKEN,
        db_connect_on_startup=False,
    )


@pytest.fixture
def sessions() -> InMemorySessionStore:
    store = InMemorySessionStore()
    store.put(Session(call_id="call-anon", interaction_id="AU-TEST-1", channel="eval_text"))
    store.put(
        Session(
            call_id="call-verified",
            interaction_id="AU-TEST-2",
            channel="eval_text",
            auth_level=2,
            cif_id="CIF0000001",
        )
    )
    return store


@pytest.fixture
def audit() -> InMemoryAuditWriter:
    return InMemoryAuditWriter()
