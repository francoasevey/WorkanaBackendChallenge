from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base compartida por todos los modelos ORM (SQLAlchemy 2.0)."""
