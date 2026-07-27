# Book Management API

A RESTful API for managing a collection of books, built with FastAPI, SQLAlchemy, and SQLite — extended with an AI chat feature backed by the OpenAI API.

This project was built to practice REST API design, database integration with an ORM, request/response validation using Pydantic, and integrating a third-party LLM API into a backend service.

## Overview

**Book management:**

- Listing all books
- Getting a single book by ID
- Searching books by title and/or author
- Creating a new book
- Updating an existing book
- Deleting a book

Data is stored in a local SQLite database (`books.db`). The table is created automatically the first time the app runs.

**AI chat:**

- `POST /chat` — send a prompt (and optional conversation history) to an OpenAI model and get a reply back
- `POST /chat/stream` — same thing, but the reply streams back piece by piece instead of all at once
- A minimal test frontend at `/ui` for trying the chat feature in a browser without Swagger/Postman

**Authentication:**

- `POST /signup` — create a user account (password stored as a bcrypt hash, never in plain text)
- `POST /login` — verify credentials and receive a JWT access token
- Creating, updating, and deleting books requires a valid token; reading books stays public
- Only the user who created a book can update or delete it

## Folder Structure

```
book_api/
│
├── main.py            # FastAPI app, Book routes, and where the chat router gets plugged in
├── database.py         # SQLAlchemy engine, session, and Base setup
├── models.py            # ORM model for the books table
├── schemas.py             # Pydantic schemas for Book request/response validation
├── crud.py                 # Book database logic (create/read/update/delete)
│
├── config.py                # Loads environment variables (e.g. OPENAI_API_KEY) in one place
├── chat_schemas.py            # Pydantic schemas for the chat feature (ChatRequest/ChatResponse)
├── llm_service.py               # All communication with the OpenAI API lives here
├── chat_router.py                 # POST /chat and POST /chat/stream endpoints
├── static/
│   └── index.html                   # Minimal browser test page for the chat feature (served at /ui)
│
├── auth.py                    # Password hashing, JWT creation/verification, get_current_user dependency
├── auth_schemas.py              # Pydantic schemas for signup/login (UserCreate/UserResponse/Token)
├── auth_router.py                 # POST /signup and POST /login endpoints
│
├── .env                # Local secrets (OPENAI_API_KEY) — never committed
├── .env.example          # Template showing which env vars are needed, no real values
├── .gitignore               # Excludes .env, venv/, books.db, __pycache__, etc.
├── requirements.txt           # Dependencies
├── README.md                    # This file
└── books.db                       # SQLite database (created automatically)
```

Each file has one job: `database.py` handles the DB connection, `models.py` defines the table, `schemas.py`/`chat_schemas.py` define what the API accepts and returns, `crud.py`/`llm_service.py` hold the actual logic (database queries vs. OpenAI calls), and `main.py` wires routes to that logic. The Book routes stayed exactly where they were; the chat feature was added as new files plus two extra lines in `main.py` (one import, one `include_router` call), so nothing already working had to be touched.

## Setup

1. Create a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate      # on Windows: venv\Scripts\activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Set up your environment variables. Copy the example file and fill in your real key:

```bash
cp .env.example .env
```

Then open `.env` and set your actual OpenAI key, and generate your own random JWT secret (don't reuse an example value from anywhere — it needs to be unique to your deployment):

```
OPENAI_API_KEY=sk-your-real-key-here
OPENAI_MODEL=gpt-4o-mini
JWT_SECRET_KEY=paste-a-long-random-string-here
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

Generate a random secret with:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

`.env` is already listed in `.gitignore`, so this file — and your real key/secret — never gets pushed to GitHub. `OPENAI_MODEL` and `ACCESS_TOKEN_EXPIRE_MINUTES` are optional; they default to `gpt-4o-mini` and `30` respectively if left out.

**If you have an existing `books.db` from before authentication was added:** delete it once. SQLAlchemy's `create_all()` only creates missing tables, it doesn't add new columns to existing ones — and `Book` now has a new `owner_id` column. Deleting `books.db` lets it be recreated from scratch with the correct schema (you'll lose any books already in it, but it's just local demo data).

```bash
rm -f books.db
```

4. Run the server:

```bash
uvicorn main:app --reload
```

The API will be running at `http://127.0.0.1:8000`. Interactive docs (Swagger UI) are at `http://127.0.0.1:8000/docs`.

## Endpoints

| Method | Endpoint | Description | Status on success |
|---|---|---|---|
| GET | /books | Get all books | 200 |
| GET | /books/{id} | Get one book by ID | 200 |
| GET | /books/search?title=&author= | Search by title/author | 200 |
| POST | /books | Create a book | 201 |
| PUT | /books/{id} | Update a book | 200 |
| DELETE | /books/{id} | Delete a book | 204 |

Errors:

- 404 if a book ID doesn't exist
- 400 if a manually-supplied ID on create already exists
- 422 if the request body fails validation (empty title, price <= 0, etc.)

All error responses look like:

```json
{ "detail": "Book not found" }
```

**Chat:**

| Method | Endpoint | Description | Status on success |
|---|---|---|---|
| POST | /chat | Send a prompt, get a full reply back | 200 |
| POST | /chat/stream | Send a prompt, get the reply streamed piece by piece | 200 |

Chat errors:

| Situation | Status Code |
|---|---|
| Empty/blank/too-long prompt | 422 |
| `OPENAI_API_KEY` missing on the server | 500 |
| OpenAI rejects the API key (invalid/revoked) | 401 |
| OpenAI rate limit hit | 429 |
| OpenAI unreachable / times out / returns an error | 503 |
| Anything else unexpected | 500 |

None of these expose the actual OpenAI error text, your API key, or a Python traceback — they always return a fixed, safe message like `{"detail": "The AI service returned an error."}`.

**Authentication:**

| Method | Endpoint | Description | Status on success |
|---|---|---|---|
| POST | /signup | Create a user account | 201 |
| POST | /login | Log in, get a JWT access token | 200 |

Auth errors:

| Situation | Status Code |
|---|---|
| Username already taken (signup) | 400 |
| Username too short / password under 6 characters | 422 |
| Wrong username or password (login) | 401 |
| Missing/malformed/expired token on a protected route | 401 |
| Valid token, but not the book's owner (update/delete) | 403 |

**Which Book routes need a token:**

| Route | Auth required? |
|---|---|
| GET /books, /books/{id}, /books/search | No — public |
| POST /books | Yes — any logged-in user |
| PUT /books/{id}, DELETE /books/{id} | Yes — only the book's original owner |

## Example requests

**Create a book (POST /books)**

Request body:
```json
{
  "title": "Learning Python",
  "author": "Mark Lutz",
  "description": "A guide to the Python language",
  "price": 39.99,
  "published_year": 2013
}
```

Response (201):
```json
{
  "id": 1,
  "title": "Learning Python",
  "author": "Mark Lutz",
  "description": "A guide to the Python language",
  "price": 39.99,
  "published_year": 2013,
  "created_at": "2026-07-22T13:00:02.045112"
}
```

**Update a book (PUT /books/1)** — only the fields you want to change:

```json
{ "price": 45.50 }
```

**Search (GET /books/search?title=python)** returns a list of matching books using a case-insensitive partial match on title and/or author.

**Delete (DELETE /books/1)** returns 204 with no body.

You can test all of this either in Swagger UI (`/docs`, click "Try it out" on any endpoint) or in Postman (set method + URL, put the JSON in Body → raw → JSON).

**Chat — a single message (POST /chat)**

Request body:
```json
{ "prompt": "What is FastAPI?" }
```

Response (200):
```json
{ "response": "FastAPI is a modern Python web framework for building APIs..." }
```

**Chat — with conversation history (POST /chat)**

The client resends the earlier turns each time; the server itself doesn't store anything between requests.

Request body:
```json
{
  "prompt": "What is my name?",
  "history": [
    { "role": "user", "content": "My name is Kashaf." },
    { "role": "assistant", "content": "Nice to meet you, Kashaf." }
  ]
}
```

Response (200):
```json
{ "response": "Your name is Kashaf." }
```

**Chat — validation error (POST /chat)**

Request body:
```json
{ "prompt": "" }
```

Response (422):
```json
{
  "detail": [
    {
      "type": "string_too_short",
      "loc": ["body", "prompt"],
      "msg": "String should have at least 1 character"
    }
  ]
}
```

You can also try the chat feature without Swagger/Postman at all — open `http://127.0.0.1:8000/ui` in a browser once the server is running, for a simple chat box.

**Sign up (POST /signup)**

Request body:
```json
{ "username": "alice", "password": "alicepass123" }
```

Response (201):
```json
{ "id": 1, "username": "alice", "created_at": "2026-07-27T20:31:29.209299" }
```

**Log in (POST /login)**

This endpoint expects **form-encoded** data, not JSON (that's what makes Swagger's "Authorize" button work automatically — see the Swagger section below). With curl:

```bash
curl -X POST http://127.0.0.1:8000/login -d "username=alice&password=alicepass123"
```

Response (200):
```json
{ "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...", "token_type": "bearer" }
```

**Create a book while logged in (POST /books)**

Include the token from `/login` in an `Authorization` header:

```bash
curl -X POST http://127.0.0.1:8000/books \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <your_access_token>" \
  -d '{"title":"Alice Book","author":"Alice Author","price":19.99,"published_year":2021}'
```

Response (201) — note `owner_id` is now set automatically from the token:
```json
{
  "title": "Alice Book",
  "author": "Alice Author",
  "description": null,
  "price": 19.99,
  "published_year": 2021,
  "id": 1,
  "created_at": "2026-07-27T20:31:30.430712",
  "owner_id": 1
}
```

**Testing in Swagger UI (/docs)**

1. Call `POST /signup` once to create a user, via "Try it out".
2. Click the green **Authorize** button (top right of the page).
3. Enter your username and password in the popup (leave client_id/client_secret blank) and click Authorize.
4. From then on, every protected endpoint (`POST /books`, `PUT /books/{id}`, `DELETE /books/{id}`) will automatically include your token — just click "Try it out" and Execute as normal.

## Notes on a few design choices

- `/books/search` is defined before `/books/{book_id}` in `main.py`. If it weren't, FastAPI would try to match "search" as the `book_id` path parameter and fail, since routes are matched in the order they're declared.
- `PUT` only updates the fields sent in the request body (`exclude_unset=True` in `crud.py`), so you don't have to resend the whole object to change one field.
- `check_same_thread=False` is set on the SQLite connection because FastAPI can handle requests across multiple threads; this is SQLite-specific and wouldn't be needed with Postgres/MySQL.
- Chat conversation history is **stateless on the server** — the client sends the previous turns back with each request (`history` in `ChatRequest`), rather than the server keeping a session in memory or a database. This is the simplest approach that still supports multi-turn conversations, and avoids needing to manage session IDs, expiry, or storage for a first implementation.
- The system prompt in `llm_service.py` is sent as a separate `"system"` message rather than being concatenated into the user's text. Models are trained to treat system instructions and user content as distinct roles; mixing them into one string makes the instructions easier for the model to ignore or get confused by.
- `get_ai_response_stream()` in `llm_service.py` deliberately isn't a generator function itself — it does the setup (getting the client, validating the API key) eagerly, and only returns an inner generator for the actual token streaming. This is so a missing API key raises an error immediately, catchable as a normal HTTP error, rather than only surfacing after the streaming response has already started.
- Reading books (`GET /books`, `/books/{id}`, `/books/search`) stays public, but creating/updating/deleting requires login. Within that, update/delete are further restricted to the book's original owner — associating books with a user is only meaningful if that association is actually enforced, not just recorded.
- Books created before authentication existed have `owner_id = None`. `update_book`/`delete_book` only block the request if the book HAS an owner and it isn't the current user — so old, ownerless data doesn't get permanently locked out.
- `/login` uses `OAuth2PasswordRequestForm` (form fields), not a JSON body. This is a FastAPI convention that makes Swagger UI's "Authorize" button work without any extra configuration — a deliberate trade-off of "slightly less RESTful-looking" for "testable directly in /docs with one click."
- Login returns the same error message ("Incorrect username or password") whether the username doesn't exist or the password is wrong. This stops a client from being able to tell the two cases apart, which would otherwise let someone enumerate valid usernames.

## Security notes

- `.env` holds your real `OPENAI_API_KEY` and is listed in `.gitignore` — it should never be committed. `.env.example` is the committed template that shows which variables are needed, with blank values.
- The API key is only ever read in `config.py` (via an environment variable) and used inside `llm_service.py` to build the OpenAI client — it's never hardcoded, logged, or included in any API response.
- Errors from the chat feature always return a fixed, generic message (see the Chat errors table above) instead of the raw OpenAI error or a Python traceback, so internal details never leak to the client.
- Passwords are never stored in plain text — `auth.hash_password()` runs them through bcrypt (via `passlib`) before they ever reach the database. `UserResponse` has no password field at all, hashed or otherwise, so it's structurally impossible for a password to leak through the API.
- `JWT_SECRET_KEY` signs every token issued by `/login`. If this value leaked, someone could forge valid tokens for any user — so it lives only in `.env` (gitignored), is loaded through `config.py`, and is never hardcoded anywhere in the codebase.
- Tokens expire after `ACCESS_TOKEN_EXPIRE_MINUTES` (default 30). After that, `auth.get_current_user` rejects the token with a 401 asking the user to log in again, rather than treating an old token as valid forever.

## Request flow

For `POST /books`, roughly what happens end to end:

1. Client sends a POST with a JSON body.
2. FastAPI validates the body against `schemas.BookCreate`. If validation fails, it returns 422 before the route function even runs.
3. `get_db()` provides a database session for this request.
4. `main.py` checks for a duplicate ID (if one was supplied) and raises a 400 if it exists.
5. `crud.create_book()` converts the validated data into a `models.Book` object, adds it to the session, commits, and refreshes it so the generated `id` and `created_at` are filled in.
6. The object is returned back through `main.py`, serialized into JSON via `schemas.BookResponse`, and sent to the client with status 201.
7. The database session is closed once the request finishes.

Every other Book endpoint follows the same general path: request → validation → `crud.py` → `models.py` → SQLite → back up through the same layers.

For `POST /chat`, the equivalent flow is:

1. Client sends a POST with `{"prompt": "...", "history": [...]}`.
2. FastAPI validates the body against `chat_schemas.ChatRequest`. Empty, blank, or overly long prompts are rejected with a 422 before the route runs.
3. `chat_router.chat()` calls `llm_service.get_ai_response()`.
4. `llm_service.py` builds the structured message list (system prompt + history + new prompt) and calls the OpenAI API.
5. If OpenAI returns an error, times out, or the key is missing/invalid, `llm_service.py` raises `LLMServiceError` with a safe message and the right status code.
6. Back in `chat_router.py`, that error is turned into an `HTTPException`, or, on success, the reply is wrapped in `ChatResponse` and returned with status 200.

For `POST /books` now that it's protected, the flow gains two extra steps at the front:

1. Client sends the request with `Authorization: Bearer <token>`.
2. FastAPI's `OAuth2PasswordBearer` extracts the token and passes it to `auth.get_current_user`, which is injected via `Depends(auth.get_current_user)` on the route. This runs BEFORE the route body — if the token is missing, malformed, expired, or doesn't match a real user, the request stops here with a 401.
3. `get_current_user` decodes the JWT, checks its signature and expiry, looks up the matching `User` row, and returns it as `current_user`.
4. The route body runs as before (duplicate-ID check, `crud.create_book`), except now it also passes `owner_id=current_user.id` so the new book is linked to whoever created it.

## Testing checklist

| # | Test | Request | Expected result |
|---|---|---|---|
| 1 | Normal prompt | `{"prompt": "What is FastAPI?"}` | 200, a real AI reply |
| 2 | Empty prompt | `{"prompt": ""}` | 422 validation error |
| 3 | Missing API key | Remove `OPENAI_API_KEY` from `.env`, restart the server | 500, generic "not configured" message |
| 4 | Invalid API key | Set `OPENAI_API_KEY` to a bogus value, restart the server | 401 or 503, generic message, no crash |
| 5 | Conversation history | Send two requests, second one includes the first as `history` | AI's second reply correctly references the first message |
| 6 | Existing Book API | Run through `/books` GET/POST/PUT/DELETE as before | All behave exactly as before this feature was added |
| 7 | Sign up | `POST /signup` with a new username/password | 201, user created, no password in the response |
| 8 | Duplicate signup | `POST /signup` with the same username again | 400 "Username already registered" |
| 9 | Wrong login | `POST /login` with a bad password | 401 "Incorrect username or password" |
| 10 | Unauthenticated write | `POST /books` with no `Authorization` header | 401 "Not authenticated" |
| 11 | Create as owner | `POST /books` with a valid token | 201, response includes your `owner_id` |
| 12 | Edit someone else's book | Log in as a second user, `PUT` the first user's book | 403 "You do not have permission..." |
| 13 | Expired token | Set `ACCESS_TOKEN_EXPIRE_MINUTES=0` temporarily, log in, wait a moment, then call a protected route | 401 "Token has expired, please log in again" |

Note: because `config.py` loads `.env` once when the server starts, changes to `.env` (tests 3 and 4) require restarting `uvicorn` to take effect.

## GitHub submission steps

Before pushing, double check `.env` won't be committed:

```bash
git status
```

`.env` should **not** appear in the list of files to be committed (it's excluded by `.gitignore`). If it does show up, that means it was already tracked before `.gitignore` was added — run `git rm --cached .env` first to untrack it without deleting the actual file.

Then commit and push as usual:

```bash
git add .
git commit -m "Add LLM chat integration"
git push
```

To double check no secret slipped into a past commit, you can search your commit history for it:

```bash
git log -p | grep -i "OPENAI_API_KEY"
```

This should only ever show the blank `.env.example` line, never a real key.