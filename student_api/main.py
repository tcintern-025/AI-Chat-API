"""
Student Management API
-----------------------
A FastAPI project demonstrating:
  - Project setup
  - Routing
  - Path parameters
  - Query parameters
  - Request & response models (Pydantic)
  - Proper HTTP status codes
  - Full CRUD (GET, POST, PUT, DELETE)

Run with:
    uvicorn main:app --reload

Then open:
    http://127.0.0.1:8000/          -> the web UI
    http://127.0.0.1:8000/docs      -> interactive Swagger docs
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Student Management API",
    description="A simple, well-structured API for managing student records.",
    version="1.0.0",
)

# Allow the front-end (or any client) to call the API freely during development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Domain / Pydantic models
# ---------------------------------------------------------------------------

class CourseEnum(str, Enum):
    """A closed set of courses -- keeps input validated and filter-friendly."""
    computer_science = "Computer Science"
    business = "Business"
    design = "Design"
    mathematics = "Mathematics"
    engineering = "Engineering"
    literature = "Literature"


class StudentBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=80, examples=["Amina Raza"])
    email: EmailStr = Field(..., examples=["amina.raza@example.com"])
    age: int = Field(..., ge=5, le=100, examples=[21])
    course: CourseEnum = Field(..., examples=[CourseEnum.computer_science])
    gpa: float = Field(0.0, ge=0.0, le=4.0, examples=[3.7])


class StudentCreate(StudentBase):
    """Fields required when creating a new student (id is server-generated)."""
    pass


class StudentUpdate(BaseModel):
    """All fields optional -- allows partial updates via PUT."""
    name: Optional[str] = Field(None, min_length=2, max_length=80)
    email: Optional[EmailStr] = None
    age: Optional[int] = Field(None, ge=5, le=100)
    course: Optional[CourseEnum] = None
    gpa: Optional[float] = Field(None, ge=0.0, le=4.0)


class Student(StudentBase):
    """Full student record returned by the API."""
    id: int


class DeleteResponse(BaseModel):
    message: str
    id: int


# ---------------------------------------------------------------------------
# In-memory "database"
# ---------------------------------------------------------------------------

students_db: dict[int, Student] = {
    1: Student(id=1, name="Amina Raza", email="amina.raza@example.com", age=21,
               course=CourseEnum.computer_science, gpa=3.8),
    2: Student(id=2, name="Hassan Ali", email="hassan.ali@example.com", age=23,
               course=CourseEnum.business, gpa=3.2),
    3: Student(id=3, name="Zara Khan", email="zara.khan@example.com", age=20,
               course=CourseEnum.design, gpa=3.9),
    4: Student(id=4, name="Bilal Ahmed", email="bilal.ahmed@example.com", age=22,
               course=CourseEnum.engineering, gpa=3.5),
}
_next_id = max(students_db.keys()) + 1


def _generate_id() -> int:
    global _next_id
    new_id = _next_id
    _next_id += 1
    return new_id


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/api/students", response_model=list[Student], tags=["Students"])
def get_students(
    course: Optional[CourseEnum] = Query(None, description="Filter by course"),
    search: Optional[str] = Query(None, min_length=1, description="Search by name (case-insensitive)"),
    min_gpa: Optional[float] = Query(None, ge=0.0, le=4.0, description="Minimum GPA"),
):
    """Return all students, optionally filtered by course, name search, or minimum GPA."""
    results = list(students_db.values())

    if course is not None:
        results = [s for s in results if s.course == course]
    if search:
        results = [s for s in results if search.lower() in s.name.lower()]
    if min_gpa is not None:
        results = [s for s in results if s.gpa >= min_gpa]

    return results


@app.get("/api/students/{student_id}", response_model=Student, tags=["Students"])
def get_student(student_id: int):
    """Return a single student by their ID."""
    student = students_db.get(student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                             detail=f"Student with id {student_id} not found.")
    return student


@app.post("/api/students", response_model=Student, status_code=status.HTTP_201_CREATED, tags=["Students"])
def create_student(student: StudentCreate):
    """Add a new student. Pydantic validates the payload automatically."""
    if any(s.email == student.email for s in students_db.values()):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                             detail="A student with this email already exists.")

    new_id = _generate_id()
    new_student = Student(id=new_id, **student.model_dump())
    students_db[new_id] = new_student
    return new_student


@app.put("/api/students/{student_id}", response_model=Student, tags=["Students"])
def update_student(student_id: int, update: StudentUpdate):
    """Update one or more fields of an existing student."""
    existing = students_db.get(student_id)
    if existing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                             detail=f"Student with id {student_id} not found.")

    update_data = update.model_dump(exclude_unset=True)
    updated_student = existing.model_copy(update=update_data)
    students_db[student_id] = updated_student
    return updated_student


@app.delete("/api/students/{student_id}", response_model=DeleteResponse, tags=["Students"])
def delete_student(student_id: int):
    """Remove a student by ID."""
    if student_id not in students_db:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                             detail=f"Student with id {student_id} not found.")
    del students_db[student_id]
    return DeleteResponse(message="Student deleted successfully.", id=student_id)


@app.get("/api/stats", tags=["Stats"])
def get_stats():
    """Small aggregate endpoint the front-end uses for its summary cards."""
    total = len(students_db)
    avg_gpa = round(sum(s.gpa for s in students_db.values()) / total, 2) if total else 0
    by_course: dict[str, int] = {}
    for s in students_db.values():
        by_course[s.course.value] = by_course.get(s.course.value, 0) + 1
    top_course = max(by_course, key=by_course.get) if by_course else None
    return {
        "total_students": total,
        "average_gpa": avg_gpa,
        "courses_offered": len(by_course),
        "top_course": top_course,
        "by_course": by_course,
    }


# ---------------------------------------------------------------------------
# Front-end (served last so /api routes above take precedence)
# ---------------------------------------------------------------------------

app.mount("/", StaticFiles(directory="static", html=True), name="static")