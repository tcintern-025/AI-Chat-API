"""
database.py
-----------
This module is responsible for ALL database configuration.

It sets up:
    1. The SQLAlchemy "engine"       -> the low-level object that knows how to talk to SQLite.
    2. The "SessionLocal" factory    -> used to create a new database session per request.
    3. The declarative "Base" class  -> the parent class all ORM models (tables) inherit from.
    4. A FastAPI dependency (get_db) -> injects a database session into each endpoint
                                        and guarantees the session is closed afterwards.

Why a separate file?
    Keeping database setup isolated from business logic (crud.py) and API routes (main.py)
    makes the project easier to test, maintain, and reason about.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# ---------------------------------------------------------------------------
# 1. DATABASE URL
# ---------------------------------------------------------------------------
# SQLite stores the entire database in a single file (books.db) in this folder.
# The three slashes (sqlite:///) mean "relative path from where the app is run".
# SQLite will AUTOMATICALLY create this file the first time the engine connects
# and a table is created — no manual setup needed.
SQLALCHEMY_DATABASE_URL = "sqlite:///./books.db"

# ---------------------------------------------------------------------------
# 2. ENGINE
# ---------------------------------------------------------------------------
# The engine is the core interface to the database.
# `connect_args={"check_same_thread": False}` is required ONLY for SQLite because,
# by default, SQLite only allows one thread to use a connection. FastAPI can
# handle multiple requests concurrently (each potentially on a different thread),
# so we relax this restriction. (Not needed for Postgres/MySQL.)
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
)

# ---------------------------------------------------------------------------
# 3. SESSION FACTORY
# ---------------------------------------------------------------------------
# SessionLocal is a "factory" that produces new Session objects when called.
# - autocommit=False -> we explicitly control when changes are saved (db.commit()).
# - autoflush=False  -> SQLAlchemy won't auto-sync pending changes before every query,
#                       giving us more predictable control inside CRUD functions.
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# ---------------------------------------------------------------------------
# 4. DECLARATIVE BASE
# ---------------------------------------------------------------------------
# All ORM models (see models.py) will inherit from this Base class.
# SQLAlchemy uses it to keep track of every table definition so it can later
# generate `CREATE TABLE` statements automatically (Base.metadata.create_all()).
Base = declarative_base()


def get_db():
    """
    FastAPI dependency that provides a database session to path operation functions.

    Usage in an endpoint:
        def read_books(db: Session = Depends(get_db)):
            ...

    The `yield` pattern ensures that:
        - A fresh session is created for every incoming request.
        - The session is always closed afterwards (even if an error occurs),
          thanks to the try/finally block. This prevents connection leaks.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()