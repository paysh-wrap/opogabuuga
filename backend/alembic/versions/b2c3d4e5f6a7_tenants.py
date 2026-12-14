"""tenants: Tenant table + tenant_id on tenant-owned tables, backfilled to the owner tenant

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-12-08 00:00:00

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TENANT_TABLES = ['users', 'licenses', 'accounts', 'risk_profiles', 'rule_profiles', 'strategy_configs', 'signals', 'trades', 'bias_decisions', 'payouts', 'backtest_runs', 'proposals', 'api_credentials', 'attestations', 'notifications']


def upgrade() -> None:
    tenants = op.create_table(
        "tenants",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("disabled", sa.Boolean(), server_default="0", nullable=False),
        sa.UniqueConstraint("slug"),
    )
    from datetime import UTC, datetime

    op.bulk_insert(tenants, [{"id": 1, "created_at": datetime.now(UTC), "slug": "owner", "name": "Owner", "disabled": False}])
    for t in TENANT_TABLES:
        with op.batch_alter_table(t) as b:
            b.add_column(sa.Column("tenant_id", sa.Integer(), nullable=True))
            b.create_foreign_key(f"fk_{t}_tenant_id", "tenants", ["tenant_id"], ["id"])
            b.create_index(f"ix_{t}_tenant_id", ["tenant_id"])
        op.execute(sa.text(f"UPDATE {t} SET tenant_id = 1"))  # noqa: S608 (fixed table list)


def downgrade() -> None:
    for t in reversed(TENANT_TABLES):
        with op.batch_alter_table(t) as b:
            b.drop_index(f"ix_{t}_tenant_id")
            b.drop_constraint(f"fk_{t}_tenant_id", type_="foreignkey")
            b.drop_column("tenant_id")
    op.drop_table("tenants")
