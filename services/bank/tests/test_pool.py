from aus_bank.db.pool import connect_kwargs


def test_supabase_session_pooler_uses_tls_and_keeps_statement_cache():
    dsn = "postgresql://aus_app.abcd:pw@aws-0-ap-south-1.pooler.supabase.com:5432/postgres"
    assert connect_kwargs(dsn) == {"ssl": "require"}


def test_transaction_pooler_disables_prepared_statements():
    dsn = "postgresql://aus_app.abcd:pw@aws-0-ap-south-1.pooler.supabase.com:6543/postgres"
    assert connect_kwargs(dsn)["statement_cache_size"] == 0


def test_explicit_sslmode_is_respected():
    dsn = "postgresql://u:p@db.example.com:5432/postgres?sslmode=verify-full"
    assert "ssl" not in connect_kwargs(dsn)
