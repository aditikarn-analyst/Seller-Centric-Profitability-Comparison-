"""ResearchComparison model — persisted source-verified comparison runs.

Kept strictly separate from the legacy ``comparisons`` table (which references
``fee_rules.rule_id`` and stores illustrative single-value outcomes) so that
research-verified range/provenance results remain auditable, self-contained,
and reproducible by ``dataset_version``.
"""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import JSON, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import Money


class ResearchComparison(Base):
    __tablename__ = "research_comparisons"

    research_comparison_id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id"), nullable=False, index=True
    )
    product_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("products.product_id"), nullable=True, index=True
    )

    product_name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    cost_price: Mapped[Decimal] = mapped_column(Money(), nullable=False)
    selling_price: Mapped[Decimal] = mapped_column(Money(), nullable=False)
    weight_g: Mapped[int] = mapped_column(nullable=False)
    fulfillment_type: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)

    dataset_version: Mapped[str] = mapped_column(String(20), nullable=False)
    definitive_winner: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    recommendation_note: Mapped[str] = mapped_column(String(600), nullable=False)
    results_json: Mapped[list] = mapped_column(JSON, nullable=False)

    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    user: Mapped["User"] = relationship(back_populates="research_comparisons")
    product: Mapped[Optional["Product"]] = relationship()
