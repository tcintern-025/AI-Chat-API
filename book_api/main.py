"""
main.py
-------
This is the ENTRY POINT of the application — the file you run with Uvicorn.

Its only job is to:
    1. Create the FastAPI app instance.
    2. Wire up dependency injection for database sessions.
    3. Define HTTP routes ("path operations") and map them to crud.py functions.
    4. Translate crud.py results into proper HTTP responses / status codes /
       HTTPExceptions.

Business logic (actual database queries) intentionally lives in crud.py, NOT
here. This keeps main.py easy to read as a map of "URL -> what happens".

Run with:
    uvicorn main:app --reload
"""

from typing import List, Optional

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

import auth
import auth_router
import chat_router
import crud
import models
import schemas
from database import engine, get_db

# -----------------------------------------------------------------------
# CREATE THE DATABASE TABLES
# -----------------------------------------------------------------------
# `Base.metadata.create_all(bind=engine)` inspects every model that inherits
# from `Base` (currently just `Book` in models.py) and issues `CREATE TABLE
# IF NOT EXISTS` statements. This means:
#   - The first time you run the app, books.db and the `books` table are
#     created automatically.
#   - On subsequent runs, existing tables/data are left untouched.
models.Base.metadata.create_all(bind=engine)

# -----------------------------------------------------------------------
# CREATE THE FASTAPI APP
# -----------------------------------------------------------------------
app = FastAPI(
    title="Book Management API",
    description=(
        "A beginner-friendly, production-style RESTful API for managing a "
        "collection of books, built with FastAPI, SQLAlchemy, and SQLite."
    ),
    version="1.0.0",
)

# Plugs in POST /signup and POST /login, defined in auth_router.py.
app.include_router(auth_router.router)

# Plugs in the /chat and /chat/stream endpoints defined in chat_router.py.
# This is the ONLY line needed to add the whole chat feature to the app —
# every Book route above and below this line is untouched.
app.include_router(chat_router.router)

# Serves static/index.html (and anything else in static/) at /ui.
# Mounted at /ui rather than / so it doesn't collide with the existing
# root route below (the API's own health-check message).
app.mount("/ui", StaticFiles(directory="static", html=True), name="static")


# =========================================================================
# ROUTES
# =========================================================================
#
# IMPORTANT ROUTING NOTE:
# FastAPI matches routes in the ORDER they are defined, top to bottom.
# `/books/search` must be declared BEFORE `/books/{book_id}`, otherwise
# FastAPI would try to interpret the literal word "search" as a `book_id`
# path parameter (and fail with a 422 validation error, since "search" is
# not an integer). This is a very common beginner pitfall.


@app.get(
    "/books/search",
    response_model=List[schemas.BookResponse],
    status_code=status.HTTP_200_OK,
    tags=["Search"],
    summary="Search books by title and/or author",
)
def search_books(
    title: Optional[str] = None,
    author: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """
    Search for books using optional query parameters.

    - **title**: partial, case-insensitive match on the book title.
    - **author**: partial, case-insensitive match on the author name.

    If both parameters are supplied, results must match BOTH (AND logic).
    If neither is supplied, this behaves like "get all books".

    Example:
        GET /books/search?title=python
        GET /books/search?author=John
        GET /books/search?title=python&author=John
    """
    return crud.search_books(db, title=title, author=author)


@app.get(
    "/books",
    response_model=List[schemas.BookResponse],
    status_code=status.HTTP_200_OK,
    tags=["Books"],
    summary="Get all books",
)
def read_books(db: Session = Depends(get_db)):
    """Return the full list of books stored in the database."""
    return crud.get_books(db)


@app.get(
    "/books/{book_id}",
    response_model=schemas.BookResponse,
    status_code=status.HTTP_200_OK,
    tags=["Books"],
    summary="Get a single book by ID",
)
def read_book(book_id: int, db: Session = Depends(get_db)):
    """
    Return a single book by its ID.

    Raises:
        404 Not Found -> if no book with the given ID exists.
    """
    db_book = crud.get_book(db, book_id)
    if db_book is None:
        # HTTPException immediately stops execution and sends a JSON error
        # response like: {"detail": "Book not found"}
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")
    return db_book


@app.post(
    "/books",
    response_model=schemas.BookResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Books"],
    summary="Create a new book",
)
def create_book(
    book: schemas.BookCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    """
    Create a new book. Requires a valid JWT (Authorization: Bearer <token>) —
    this is one of our protected endpoints, enforced by the
    `Depends(auth.get_current_user)` parameter. If the token is missing,
    expired, or invalid, `auth.get_current_user` raises a 401 before this
    function body ever runs.

    - All fields are validated automatically by the `BookCreate` Pydantic
      schema (e.g. price > 0, title/author not empty) BEFORE this function
      body even runs. If validation fails, FastAPI automatically returns
      a 422 Unprocessable Entity response.
    - If the client supplies their own `id` and it already exists, we raise
      a 400 Bad Request (duplicate ID) instead of letting the database
      throw a raw integrity error.
    - The new book is linked to `current_user`, so `GET /books` later shows
      whose account created it.
    """
    if book.id is not None and crud.book_id_exists(db, book.id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Book with id {book.id} already exists",
        )
    return crud.create_book(db, book, owner_id=current_user.id)


@app.put(
    "/books/{book_id}",
    response_model=schemas.BookResponse,
    status_code=status.HTTP_200_OK,
    tags=["Books"],
    summary="Update an existing book",
)
def update_book(
    book_id: int,
    book: schemas.BookUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    """
    Update an existing book by ID. Only the fields provided in the request
    body are changed; omitted fields keep their current value.

    Requires a valid JWT. Additionally, only the user who ORIGINALLY
    created the book may update it — this is the "associate books with
    the logged-in user" behavior: ownership isn't just recorded, it's
    enforced.

    Raises:
        404 Not Found -> if no book with the given ID exists.
        403 Forbidden -> if a different logged-in user tries to edit
                         someone else's book.
    """
    existing_book = crud.get_book(db, book_id)
    if existing_book is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")

    # existing_book.owner_id can be None for books created before auth
    # existed. We only block the edit if the book HAS an owner and it
    # isn't the current user — this avoids permanently locking out old data.
    if existing_book.owner_id is not None and existing_book.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update this book",
        )

    db_book = crud.update_book(db, book_id, book)
    return db_book


@app.delete(
    "/books/{book_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Books"],
    summary="Delete a book",
)
def delete_book(
    book_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    """
    Delete a book by ID. Requires a valid JWT, and only the book's owner
    may delete it (same reasoning as update_book above).

    Raises:
        404 Not Found  -> if no book with the given ID exists.
        403 Forbidden  -> if a different logged-in user tries to delete
                          someone else's book.

    Note: a 204 No Content response must NOT include a response body,
    so this function returns nothing (FastAPI handles that automatically).
    """
    existing_book = crud.get_book(db, book_id)
    if existing_book is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")

    if existing_book.owner_id is not None and existing_book.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this book",
        )

    crud.delete_book(db, book_id)
    return None


@app.get("/", tags=["Root"], summary="Health check / welcome route")
def root():
    """Simple root endpoint to confirm the API is running."""
    return {"message": "Book Management API is running. Visit /docs for interactive API docs."}