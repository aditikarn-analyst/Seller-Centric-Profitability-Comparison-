"""UsersRepository — seller accounts."""

from typing import Optional

from sqlalchemy import select

from app.models import User
from app.repositories.base import BaseRepository


class UsersRepository(BaseRepository):
    @staticmethod
    def _norm_email(email: str) -> str:
        return email.strip().lower()

    def create(
        self,
        *,
        email: str,
        password_hash: str,
        name: str,
        is_admin: bool = False,
    ) -> User:
        """Add a user and flush (assigns user_id). Caller commits."""
        user = User(
            email=self._norm_email(email),
            password_hash=password_hash,
            name=name.strip(),
            is_admin=is_admin,
        )
        self.session.add(user)
        self.session.flush()
        return user

    def get_by_email(self, email: str) -> Optional[User]:
        normalized = self._norm_email(email)
        return self.session.scalar(select(User).where(User.email == normalized))

    def get_by_id(self, user_id: int) -> Optional[User]:
        return self.session.get(User, user_id)
