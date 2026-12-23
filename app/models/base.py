from datetime import UTC, datetime

from sqlalchemy.orm import DeclarativeBase


def utc_now():
    """The existing schema stores UTC timestamps without timezone information."""
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass
