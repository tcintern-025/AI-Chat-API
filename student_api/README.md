# The Student Ledger — FastAPI Student Management API

A Student Management API built with **FastAPI** and **Pydantic**, paired with a
styled single-page front end ("Varsity Ledger" theme — forest green, gold, and
parchment) so you can see the API working without touching `/docs`.

## Features

- **Routing & path parameters** — `GET /api/students/{id}`
- **Query parameters** — `GET /api/students?course=...&search=...&min_gpa=...`
- **Request & response models** — separate `StudentCreate`, `StudentUpdate`,
  and `Student` Pydantic models
- **Full CRUD** — `GET`, `POST`, `PUT`, `DELETE`
- **Proper HTTP status codes** — `200`, `201`, `204`-style delete response,
  `404` for missing records, `422` for validation errors, `400` for duplicate
  emails
- **Validation** — name length, age range, GPA range (0.0–4.0), a closed set
  of courses (`Enum`), and real e-mail format checking via `EmailStr`
- **A styled front end** at `/` — search, filter by course, add/edit/delete,
  and a small live stats strip, all talking to the JSON API

## Project structure

```
student-api/
├── main.py              # FastAPI app: models, routes, in-memory "database"
├── requirements.txt
└── static/
    ├── index.html        # UI markup
    ├── style.css          # "Varsity Ledger" design system
    └── script.js          # fetch() calls + rendering
```

## Setup

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
uvicorn main:app --reload
```

- Web UI: <http://127.0.0.1:8000/>
- Interactive API docs (Swagger): <http://127.0.0.1:8000/docs>
- Alternative docs (ReDoc): <http://127.0.0.1:8000/redoc>

## Endpoints

| Method | Path                    | Description                          | Success | Error cases          |
|--------|-------------------------|---------------------------------------|---------|-----------------------|
| GET    | `/api/students`         | List students (filter/search/min GPA) | 200     | —                     |
| GET    | `/api/students/{id}`    | Get one student                       | 200     | 404 not found         |
| POST   | `/api/students`         | Create a student                      | 201     | 422 invalid, 400 dup. email |
| PUT    | `/api/students/{id}`    | Partially update a student            | 200     | 404 not found, 422    |
| DELETE | `/api/students/{id}`    | Delete a student                      | 200     | 404 not found         |
| GET    | `/api/stats`            | Summary stats used by the UI          | 200     | —                     |

### Example: create a student

```bash
curl -X POST http://127.0.0.1:8000/api/students \
  -H "Content-Type: application/json" \
  -d '{
        "name": "Ayesha Malik",
        "email": "ayesha.malik@example.com",
        "age": 21,
        "course": "Design",
        "gpa": 3.6
      }'
```

## Notes

- Data is stored **in memory** (a Python dict) and resets whenever the server
  restarts — this keeps the example focused on FastAPI/Pydantic concepts. Swap
  `students_db` for a real database (SQLite via SQLModel, Postgres, etc.) when
  you're ready to persist data.
- `course` is a Pydantic `Enum`, so invalid course names are rejected
  automatically with a `422` response, and the dropdown in the UI always
  matches what the API accepts.