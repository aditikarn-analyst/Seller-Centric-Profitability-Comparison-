"""FeeComponentsRepository — resolves applicable fee components (Option A).

Returns every component that applies to a (platform, category, selling price,
fulfilment, date) context. Date filtering runs in SQL; price-band and
fulfilment narrowing run in Python on Decimals (monetary columns are TEXT on
SQLite and would compare lexicographically in SQL — same lesson as fee_rules).
"""

from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import select

from app.models import FeeComponent
from app.repositories.base import BaseRepository


class FeeComponentsRepository(BaseRepository):
    @staticmethod
    def _filter_applicable(
        components: list[FeeComponent],
        selling_price: Decimal,
        fulfillment_type: Optional[str] = None,
    ) -> list[FeeComponent]:
        def applies(c: FeeComponent) -> bool:
            if c.price_band_min is not None and selling_price < c.price_band_min:
                return False
            if c.price_band_max is not None and selling_price >= c.price_band_max:
                return False
            if (
                c.fulfillment_type is not None
                and fulfillment_type is not None
                and c.fulfillment_type != fulfillment_type
            ):
                return False
            return True

        # Prefer fulfillment-specific rows over generic (NULL) rows when a
        # fulfillment_type was explicitly requested.
        matched = [c for c in components if applies(c)]
        if fulfillment_type is not None:
            matched.sort(
                key=lambda c: (
                    c.component_type,
                    0 if c.fulfillment_type == fulfillment_type else 1,
                    -c.effective_from.toordinal(),
                )
            )
        return matched

    def list_applicable(
        self,
        platform_id: int,
        category: str,
        on_date: date,
        selling_price: Decimal,
        fulfillment_type: Optional[str] = None,
    ) -> list[FeeComponent]:
        stmt = (
            select(FeeComponent)
            .where(
                FeeComponent.platform_id == platform_id,
                FeeComponent.category == category,
                FeeComponent.effective_from <= on_date,
                (FeeComponent.effective_to.is_(None))
                | (on_date < FeeComponent.effective_to),
            )
            .order_by(FeeComponent.component_type, FeeComponent.effective_from.desc())
        )
        components = list(self.session.scalars(stmt))
        return self._filter_applicable(components, selling_price, fulfillment_type)

    def list_applicable_by_platform(
        self,
        platform_ids: list[int],
        category: str,
        on_date: date,
        selling_price: Decimal,
        fulfillment_type: Optional[str] = None,
    ) -> dict[int, list[FeeComponent]]:
        """Batch-fetch applicable components for all platforms in one SQL query."""
        if not platform_ids:
            return {}
        stmt = (
            select(FeeComponent)
            .where(
                FeeComponent.platform_id.in_(platform_ids),
                FeeComponent.category == category,
                FeeComponent.effective_from <= on_date,
                (FeeComponent.effective_to.is_(None))
                | (on_date < FeeComponent.effective_to),
            )
            .order_by(
                FeeComponent.platform_id,
                FeeComponent.component_type,
                FeeComponent.effective_from.desc(),
            )
        )
        grouped: dict[int, list[FeeComponent]] = {}
        for comp in self.session.scalars(stmt):
            grouped.setdefault(comp.platform_id, []).append(comp)
        return {
            pid: self._filter_applicable(comps, selling_price, fulfillment_type)
            for pid, comps in grouped.items()
        }

    def categories_for_platform(self, platform_id: int) -> list[str]:
        stmt = (
            select(FeeComponent.category)
            .where(FeeComponent.platform_id == platform_id)
            .distinct()
        )
        return sorted(self.session.scalars(stmt))

    def verified_platform_ids(self) -> set[int]:
        stmt = select(FeeComponent.platform_id).distinct()
        return set(self.session.scalars(stmt))
