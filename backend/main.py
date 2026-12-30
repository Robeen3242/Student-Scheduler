from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from typing import Literal
from datetime import date 
from pydantic import BaseModel, Field

import pandas as pd
import os

if __package__:
    from .prediction import DEFAULT_MODEL_PATH, InsufficientHistory, PredictionService, PredictionSuccess
else:
    from prediction import DEFAULT_MODEL_PATH, InsufficientHistory, PredictionService, PredictionSuccess

RATINGS_FILE = "ratings.csv"
TASK_FILE = "tasks.csv"

@asynccontextmanager
async def lifespan(app):
    try:
        app.state.prediction_service = PredictionService.load(os.getenv('BURNOUT_MODEL_PATH', str(DEFAULT_MODEL_PATH)))
    except (OSError, ValueError, KeyError, AttributeError):
        # Scheduling/ratings still work if deployment has no usable model bundle.
        app.state.prediction_service = None
    yield


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class DailyRating(BaseModel):
    date: date
    stress: int = Field(ge=0, le=10)
    energy: int = Field(ge=0, le=10)
    mood: int = Field(ge=0, le=10)
    burnout: int = Field(ge=0, le=10)
    sleep: int = Field(ge=0, le=10)
    time_spent: float = Field(ge=0, le=24)
    break_day: bool = False

Recurrence = Literal["once", "daily", "weekly", "biweekly", "monthly"];

class ScheduleOccurrence(BaseModel):
    id: str
    taskId: str
    date_due: str
    note: str | None = None
    isCompleted: bool
    isCancelled: bool

class ScheduleTask(BaseModel):
    taskId: str
    title: str
    description: str
    courseId: str | None = None
    recurrence: Recurrence
    priority: int
    exam: bool = False
    occurrences: list[ScheduleOccurrence]

class Course(BaseModel):
    id: str
    name: str

daily_ratings: dict[str, DailyRating] = {}
tasks: list[ScheduleTask] = []
courses: list[Course] = []


@app.get('/predictions/burnout', response_model=PredictionSuccess | InsufficientHistory)
def predict_burnout(request: Request, as_of: date = Query(...)):
    """Read application ratings through an explicit calendar date; never persist or train."""
    if as_of == date.max:
        raise HTTPException(status_code=422, detail='The requested date must allow a next calendar day.')
    service = request.app.state.prediction_service
    if service is None:
        raise HTTPException(status_code=503, detail='Prediction model unavailable. Ask the developer to build/load a compatible bundle.')
    ratings = [rating.model_dump() for rating in list(daily_ratings.values())]
    try:
        return service.predict(ratings, as_of)
    except (ValueError, KeyError):
        raise HTTPException(status_code=500, detail='Prediction could not be computed from the saved ratings.')

@app.post("/ratings")
async def create_rating(rating: DailyRating):
    day = rating.date.isoformat()
    daily_ratings[day] = rating
    save_ratings_to_csv()
    return {"message": "saved", "rating": rating}


@app.get("/ratings")
async def get_ratings():
    return {"ratings": list(daily_ratings.values())}


@app.put("/tasks/{task_id}")
async def update_task(task_id: str, task: ScheduleTask):
    for index, saved_task in enumerate(tasks):
        if saved_task.taskId == task_id:
            tasks[index] = task
            save_tasks_to_csv()
            return {"message": "task updated", "task": task}

    tasks.append(task)
    save_tasks_to_csv()
    return {"message": "task saved", "task": task}


@app.get("/tasks")
async def get_tasks():
    return {"tasks": tasks}


@app.post("/courses")
async def create_course(course: Course):
    for index, saved_course in enumerate(courses):
        if saved_course.id == course.id:
            courses[index] = course
            return {"message": "course updated", "course": course}
    courses.append(course)
    return {"message": "course saved", "course": course}


@app.get("/courses")
async def get_courses():
    return {"courses": courses}


@app.delete("/courses/{course_id}")
async def delete_course(course_id: str):
    courses[:] = [course for course in courses if course.id != course_id]

    for task in tasks:
        if task.courseId == course_id:
            task.courseId = None

    save_tasks_to_csv()

    return {"message": "course deleted", "courses": courses}


@app.put("/tasks/{task_id}")
async def update_task(task_id: str, task: ScheduleTask):
    for index, saved_task in enumerate(tasks):
        if saved_task.taskId == task_id:
            tasks[index] = task
            return {"message": "task updated", "task": task}
    tasks.append(task)
    return {"message": "task saved", "task": task}

def save_ratings_to_csv():
    rows = [rating.model_dump() for rating in daily_ratings.values()]
    df = pd.DataFrame(rows)
    df.to_csv(RATINGS_FILE, index=False)

def save_tasks_to_csv():
    rows = []
    for task in tasks:
        for occurrence in task.occurrences:
            row = {
                "taskId": task.taskId,
                "title": task.title,
                "description": task.description,
                "courseId": task.courseId,
                "recurrence": task.recurrence,
                "priority": task.priority,
                "exam": task.exam,
                "occurrenceId": occurrence.id,
                "date_due": occurrence.date_due,
                "note": occurrence.note,
                "isCompleted": occurrence.isCompleted,
                "isCancelled": occurrence.isCancelled
            }
            rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(TASK_FILE, index=False)
