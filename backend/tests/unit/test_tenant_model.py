"""Multi-tenancy foundation: Tenant table + tenant_id on every tenant-owned table."""

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base

TENANT_TABLES = [
    "users", "licenses", "accounts", "risk_profiles", "rule_profiles", "strategy_configs", "signals", "trades",
    "bias_decisions", "payouts", "backtest_runs", "proposals", "api_credentials", "attestations", "notifications",
]  # fmt: skip


def test_tenant_table_and_fk():
    from app.models import Account, Tenant

    eng = create_engine("sqlite://")
    Base.metadata.create_all(eng)
    with Session(eng) as s:
        t = Tenant(slug="acme", name="Acme")
        s.add(t)
        s.flush()
        assert t.disabled is False
        a = Account(broker_account_id="B1", stage="EVAL", drawdown_type="eod", tenant_id=t.id)
        s.add(a)
        s.commit()
        assert s.get(Account, a.id).tenant_id == t.id
    fk = [f.column.table.name for f in Base.metadata.tables["accounts"].c.tenant_id.foreign_keys]
    assert fk == ["tenants"]


def test_every_tenant_table_has_tenant_id():
    import app.models  # noqa: F401

    assert "tenants" in Base.metadata.tables
    for name in TENANT_TABLES:
        col = Base.metadata.tables[name].c
        assert "tenant_id" in col, name
        assert col.tenant_id.index, name
