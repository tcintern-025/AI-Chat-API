"""
models.py
---------
This module defines the database TABLES using SQLAlchemy's ORM.

Each class that inherits from `Base` becomes a real SQL table.
Each class attribute (Column) becomes a column in that table.

There are two tables in this project: `books` and `users`.
"""

from datetime import datetime, timezone

from sqlalchemy import Column, ForeignKey, Integer, String, Float, DateTime

from database import Base


class User(Base):
    """
    ORM model representing a single row in the `users` table.

    Columns:
        id              -> Primary key, auto-incremented by SQLite.
        username        -> Unique login name.
        hashed_password -> A bcrypt HASH of the password, never the raw password
                            itself. See auth.py for how this gets created/checked.
        created_at      -> Timestamp automatically set when the row is inserted.
    """

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    username = Column(String, unique=True, nullable=False, index=True)
    hashed_password = Column(String, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def __repr__(self) -> str:
        return f"<User id={self.id} username={self.username!r}>"


class Book(Base):
    """
    ORM model representing a single row in the `books` table.

    Columns:
        id             -> Primary key, auto-incremented by SQLite.
        title          -> Book title (required, indexed for faster search).
        author         -> Book author (required, indexed for faster search).
        description    -> Optional longer text describing the book.
        price          -> Price of the book, stored as a float, must be > 0.
        published_year -> Year the book was published.
        created_at     -> Timestamp automatically set when the row is inserted.
        owner_id       -> ID of the User who created this book (nullable, since
                          books created before authentication was added won't
                          have an owner).
    """

    # __tablename__ tells SQLAlchemy what the actual SQL table should be called.
    __tablename__ = "books"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    title = Column(String, nullable=False, index=True)
    author = Column(String, nullable=False, index=True)
    description = Column(String, nullable=True)
    price = Column(Float, nullable=False)
    published_year = Column(Integer, nullable=False)

    # ForeignKey("users.id") links this column to User.id. nullable=True so
    # this doesn't break on old rows created before auth existed.
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    # `default=` runs a Python callable at INSERT time (on our side),
    # so the timestamp is captured automatically without the caller
    # needing to supply it. Using a lambda with timezone.utc avoids
    # relying on the deprecated `datetime.utcnow`.
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def __repr__(self) -> str:
        # A helpful debug representation, e.g. when printed in logs/console.
        return f"<Book id={self.id} title={self.title!r} author={self.author!r}>"