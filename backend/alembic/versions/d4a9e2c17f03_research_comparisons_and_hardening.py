"""research comparisons table, admin role, margin precision, composite indexes

Adds:
1. users.is_admin (Boolean, default False) for admin-only fee-rule governance.
2. Widens comparisons.margin_pct from NUMERIC(5,2) to NUMERIC(8,2) to avoid
   PostgreSQL overflow on deeply unprofitable SKUs.
3. research_comparisons table for persisting authenticated source-verified
   comparisons cleanly separate from legacy fee_rules comparisons.
4. Composite indexes on fee_rules and fee_components for (platform_id, category,
   effective_from) lookups.

Revision ID: d4a9e2c17f03
Revises: c3f8a1b26d02
Create Date: 2026-11-28
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import app.db.types

# revision identifiers, used by Alembic.
revision: str = "d4a9e2c17f03"
down_revision: Union[str, None] = "c3f8a1b26d02"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(
            sa.Column(
                "is_admin",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )

    with op.batch_alter_table("comparisons") as batch:
        batch.alter_column(
            "margin_pct",
            existing_type=app.db.types.ExactNumeric(precision=5, scale=2),
            type_=app.db.types.ExactNumeric(precision=8, scale=2),
            existing_nullable=False,
        )

    op.create_table(
        "research_comparisons",
        sa.Column("research_comparison_id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.user_id"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.product_id"), nullable=True),
        sa.Column("product_name", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=False),
        sa.Column("cost_price", app.db.types.ExactNumeric(12, 2), nullable=False),
        sa.Column("selling_price", app.db.types.ExactNumeric(12, 2), nullable=False),
        sa.Column("weight_g", sa.Integer(), nullable=False),
        sa.Column("fulfillment_type", sa.String(length=30), nullable=True),
        sa.Column("dataset_version", sa.String(length=20), nullable=False),
        sa.Column("definitive_winner", sa.String(length=100), nullable=True),
        sa.Column("recommendation_note", sa.String(length=600), nullable=False),
        sa.Column("results_json", sa.JSON(), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_research_comparisons_user_id", "research_comparisons", ["user_id"])
    op.create_index("ix_research_comparisons_product_id", "research_comparisons", ["product_id"])
    op.create_index("ix_research_comparisons_category", "research_comparisons", ["category"])
    op.create_index("ix_research_comparisons_computed_at", "research_comparisons", ["computed_at"])

    op.create_index(
        "ix_fee_rules_platform_category_effective",
        "fee_rules",
        ["platform_id", "category", "effective_from"],
    )
    op.create_index(
        "ix_fee_components_platform_category_effective",
        "fee_components",
        ["platform_id", "category", "effective_from"],
    )


def downgrade() -> None:
    op.drop_index("ix_fee_components_platform_category_effective", table_name="fee_components")
    op.drop_index("ix_fee_rules_platform_category_effective", table_name="fee_rules")

    op.drop_index("ix_research_comparisons_computed_at", table_name="research_comparisons")
    op.drop_index("ix_research_comparisons_category", table_name="research_comparisons")
    op.drop_index("ix_research_comparisons_product_id", table_name="research_comparisons")
    op.drop_index("ix_research_comparisons_user_id", table_name="research_comparisons")
    op.drop_table("research_comparisons")

    with op.batch_alter_table("comparisons") as batch:
        batch.alter_column(
            "margin_pct",
            existing_type=app.db.types.ExactNumeric(precision=8, scale=2),
            type_=app.db.types.ExactNumeric(precision=5, scale=2),
            existing_nullable=False,
        )

    with op.batch_alter_table("users") as batch:
        batch.drop_column("is_admin")
