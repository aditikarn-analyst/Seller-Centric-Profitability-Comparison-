"""RtoRatesRepository — resolves the category RTO rate in force on a date.

RTO rows carry only ``effective_from`` (no closing date), so the active row is
the one with the latest ``effective_from`` at or before ``on_date``.
"""

from datetime import date
from typing import Optional

from sqlalchemy import select

from app.models import RtoRate
from app.repositories.base import BaseRepository


class RtoRatesRepository(BaseRepository):
    def get_active_rate(
        self, platform_id: int, category: str, on_date: date
    ) -> Optional[RtoRate]:
        stmt = (
            select(RtoRate)
            .where(
                RtoRate.platform_id == platform_id,
                RtoRate.category == category,
                RtoRate.effective_from <= on_date,
            )
            .order_by(RtoRate.effective_from.desc())
        )
        return self.session.scalars(stmt).first()

    def get_active_rates_batch(
        self,
        platform_ids: list[int],
        categories: set[str],
        on_date: date,
    ) -> dict[tuple[int, str], RtoRate]:
        """Batch-fetch latest effective RTO rate per (platform_id, category) in one query."""
        if not platform_ids or not categories:
            return {}
        stmt = (
            select(RtoRate)
            .where(
                RtoRate.platform_id.in_(platform_ids),
                RtoRate.category.in_(categories),
                RtoRate.effective_from <= on_date,
            )
            .order_by(RtoRate.effective_from.desc())
        )
        latest: dict[tuple[int, str], RtoRate] = {}
        for rate in self.session.scalars(stmt):
            key = (rate.platform_id, rate.category)
            if key not in latest:
                latest[key] = rate
        return latest
