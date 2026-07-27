"""
schemas.py
----------
This module defines the Pydantic "schemas" — the shapes of data that flow
IN and OUT of the API. These are DIFFERENT from the SQLAlchemy models in
models.py:

    - models.py  -> describes the database table (used internally by SQLAlchemy).
    - schemas.py -> describes the JSON the client sends/receives (used by FastAPI
                    for request validation, response formatting, and auto-generated
                    OpenAPI/Swagger documentation).

We define three separate schemas, one for each purpose:

    BookCreate   -> what the client must send to CREATE a book (POST).
    BookUpdate   -> what the client may send to UPDATE a book (PUT). All fields
                    are optional here, so the client can update just one field
                    if they want (a "partial update" style, while still using PUT
                    as requested).
    BookResponse -> what the API sends BACK to the client (includes id & created_at,
                    which the client never provides itself).
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class BookBase(BaseModel):
    """
    Shared fields & validation rules common to creating and updating a book.
    BookCreate inherits from this directly. BookUpdate re-declares fields as
    Optional (see below) since a client updating a book shouldn't be forced
    to resend every field.
    """

    title: str = Field(..., min_length=1, description="Title of the book (cannot be empty)")
    author: str = Field(..., min_length=1, description="Author of the book (cannot be empty)")
    description: Optional[str] = Field(None, description="Optional longer description")
    price: float = Field(..., gt=0, description="Price must be greater than zero")
    published_year: int = Field(..., gt=0, description="Must be a valid positive year")

    # --- Custom validators -------------------------------------------------
    # `Field(min_length=1)` already stops an empty string "", but it does NOT
    # stop a string that is just whitespace, e.g. "   ". These validators add
    # that extra layer of protection, which is a common beginner gotcha.

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("title cannot be empty or blank")
        return v.strip()

    @field_validator("author")
    @classmethod
    def author_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("author cannot be empty or blank")
        return v.strip()


class BookCreate(BookBase):
    """
    Schema used for POST /books.

    Optionally allows the client to supply their own `id`. If omitted,
    SQLite will auto-generate one. If supplied and it already exists,
    the CRUD layer will raise a 400 "duplicate id" error.
    """

    id: Optional[int] = Field(None, description="Optional manual ID. Must be unique if provided.")


class BookUpdate(BaseModel):
    """
    Schema used for PUT /books/{id}.

    All fields are Optional so a client can send only the fields they want
    to change. Validation rules (gt=0, min_length=1) still apply to any
    field that IS provided.
    """

    title: Optional[str] = Field(None, min_length=1)
    author: Optional[str] = Field(None, min_length=1)
    description: Optional[str] = None
    price: Optional[float] = Field(None, gt=0)
    published_year: Optional[int] = Field(None, gt=0)

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not v.strip():
            raise ValueError("title cannot be empty or blank")
        return v.strip() if v else v

    @field_validator("author")
    @classmethod
    def author_must_not_be_blank(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not v.strip():
            raise ValueError("author cannot be empty or blank")
        return v.strip() if v else v


class BookResponse(BookBase):
    """
    Schema used for ALL responses returned to the client.

    Includes the database-generated `id` and `created_at` fields, which
    are never supplied by the client directly.
    """

    id: int
    created_at: datetime
    owner_id: Optional[int] = Field(None, description="ID of the user who created this book")

    class Config:
        # Allows Pydantic to build this schema directly from a SQLAlchemy
        # ORM object (e.g. `BookResponse.model_validate(book_orm_instance)`)
        # instead of requiring a plain dict. This is essential glue between
        # models.py (ORM) and the API's JSON responses.
        from_attributes = True