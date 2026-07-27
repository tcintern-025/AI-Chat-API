"""
crud.py
-------
"CRUD" stands for Create, Read, Update, Delete — the four basic database
operations. This module contains ALL the business logic that talks to the
database, kept separate from main.py (which only handles HTTP routing).

Why separate this from main.py?
    - main.py should stay thin: parse request -> call crud function -> return response.
    - crud.py holds the actual logic, making it independently testable and reusable.

Every function here takes a `db: Session` (a SQLAlchemy session, injected via
FastAPI's dependency system in main.py) as its first argument.
"""

from typing import List, Optional

from sqlalchemy.orm import Session

import models
import schemas


def get_books(db: Session) -> List[models.Book]:
    """Return every book in the database."""
    return db.query(models.Book).all()


def get_book(db: Session, book_id: int) -> Optional[models.Book]:
    """
    Return a single book by its primary key, or None if it doesn't exist.
    The calling endpoint (main.py) is responsible for turning `None` into
    a proper 404 HTTPException — crud.py stays free of HTTP-specific concerns.
    """
    return db.query(models.Book).filter(models.Book.id == book_id).first()


def search_books(
    db: Session,
    title: Optional[str] = None,
    author: Optional[str] = None,
) -> List[models.Book]:
    """
    Search books by optional `title` and/or `author` filters.

    - If both are provided, both conditions must match (AND logic).
    - Matching is case-insensitive and uses partial matches
      (e.g. title="python" matches "Learning Python").
    """
    query = db.query(models.Book)

    if title:
        # `ilike` = case-insensitive LIKE. The % wildcards allow partial matches.
        query = query.filter(models.Book.title.ilike(f"%{title}%"))
    if author:
        query = query.filter(models.Book.author.ilike(f"%{author}%"))

    return query.all()


def create_book(db: Session, book: schemas.BookCreate, owner_id: Optional[int] = None) -> models.Book:
    """
    Insert a new book into the database.

    `owner_id` is the ID of the logged-in user creating this book (see
    auth.get_current_user in main.py) — passed separately from `book`
    because the client never supplies it directly; it comes from their
    authentication token, not the request body.

    Note: duplicate-ID checking happens in main.py BEFORE this function is
    called, since raising HTTPException belongs in the routing layer.
    """
    # `.model_dump()` converts the Pydantic schema into a plain dict so we can
    # unpack it (**) into the SQLAlchemy model's constructor.
    book_data = book.model_dump()

    db_book = models.Book(**book_data, owner_id=owner_id)
    db.add(db_book)       # Stage the new row for insertion.
    db.commit()            # Write it to books.db permanently.
    db.refresh(db_book)    # Reload the row so db_book.id / created_at are populated.
    return db_book


def update_book(db: Session, book_id: int, book_update: schemas.BookUpdate) -> Optional[models.Book]:
    """
    Update an existing book with only the fields the client provided.
    Returns the updated book, or None if no book with that ID exists.
    """
    db_book = get_book(db, book_id)
    if db_book is None:
        return None

    # `exclude_unset=True` means: only include fields the client actually sent,
    # so a PUT request with just {"price": 19.99} won't wipe out other fields.
    update_data = book_update.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(db_book, field, value)

    db.commit()
    db.refresh(db_book)
    return db_book


def delete_book(db: Session, book_id: int) -> bool:
    """
    Delete a book by ID.
    Returns True if a book was found and deleted, False if it didn't exist.
    """
    db_book = get_book(db, book_id)
    if db_book is None:
        return False

    db.delete(db_book)
    db.commit()
    return True


def book_id_exists(db: Session, book_id: int) -> bool:
    """Helper used to detect duplicate IDs when a client manually supplies one."""
    return db.query(models.Book).filter(models.Book.id == book_id).first() is not None