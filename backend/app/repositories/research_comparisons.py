"""ResearchComparisonsRepository — persisted source-verified comparison runs."""

from typing import Optional

from sqlalchemy import func, select

from app.models import ResearchComparison
from app.repositories.base import BaseRepository


class ResearchComparisonsRepository(BaseRepository):
    def add(self, row: ResearchComparison) -> ResearchComparison:
        self.session.add(row)
        self.session.flush()
        return row

    def get_by_id(self, research_comparison_id: int) -> Optional[ResearchComparison]:
        return self.session.get(ResearchComparison, research_comparison_id)

    def list_by_user(
        self, user_id: int, *, limit: int = 50, offset: int = 0
    ) -> list[ResearchComparison]:
        stmt = (
            select(ResearchComparison)
            .where(ResearchComparison.user_id == user_id)
            .order_by(
                ResearchComparison.computed_at.desc(),
                ResearchComparison.research_comparison_id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )
        return list(self.session.scalars(stmt))

    def count_by_user(self, user_id: int) -> int:
        stmt = select(func.count()).select_from(ResearchComparison).where(
            ResearchComparison.user_id == user_id
        )
        return int(self.session.scalar(stmt) or 0)
