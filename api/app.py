from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from uuid import uuid4
import sqlite3
import uvicorn
from contextlib import asynccontextmanager, contextmanager


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database on startup"""
    init_db()
    yield


app = FastAPI(
    title="Task API",
    description="A simple task/reminder API backed by a local SQLite database (`tasks.db`).",
    version="0.1.0",
    lifespan=lifespan,
    openapi_tags=[{"name": "tasks", "description": "Create, read, update and delete tasks."}],
)

NOT_FOUND = {404: {"description": "Task not found"}}


class DeleteResponse(BaseModel):
    message: str = Field(examples=["Task deleted"])


@app.get("/", include_in_schema=False)
def root():
    """Send visitors of the bare URL to the Swagger UI."""
    return RedirectResponse(url="/docs")

# Database file path
DB_PATH = "tasks.db"


class Task(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()), description="Unique task ID (auto-generated if omitted)")
    title: str = Field(description="Short title of the task", examples=["Buy groceries"])
    description: Optional[str] = Field(default=None, description="Optional longer details", examples=["Milk, eggs, bread"])
    completed: bool = Field(default=False, description="Whether the task is done")
    due_date: Optional[datetime] = Field(default=None, description="Optional due date (ISO 8601)")
    created_at: datetime = Field(default_factory=datetime.now, description="When the task was created")
    updated_at: datetime = Field(default_factory=datetime.now, description="When the task was last updated")


class TaskUpdate(BaseModel):
    """Only the fields you send are changed."""
    title: Optional[str] = Field(default=None, examples=["Buy groceries"])
    description: Optional[str] = None
    completed: Optional[bool] = Field(default=None, examples=[True])
    due_date: Optional[datetime] = None


@contextmanager
def get_db():
    """Context manager for database connections"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Enable column access by name
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Initialize the database and create the tasks table if it doesn't exist"""
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                description TEXT,
                completed INTEGER NOT NULL DEFAULT 0,
                due_date TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)


@app.get("/tasks", response_model=list[Task], tags=["tasks"], summary="List all tasks")
def get_tasks():
    with get_db() as conn:
        cursor = conn.execute("SELECT * FROM tasks")
        rows = cursor.fetchall()
        tasks = []
        for row in rows:
            task_dict = dict(row)
            # Convert string dates back to datetime objects
            if task_dict["due_date"]:
                task_dict["due_date"] = datetime.fromisoformat(task_dict["due_date"])
            task_dict["created_at"] = datetime.fromisoformat(task_dict["created_at"])
            task_dict["updated_at"] = datetime.fromisoformat(task_dict["updated_at"])
            task_dict["completed"] = bool(task_dict["completed"])
            tasks.append(Task(**task_dict))
        return tasks


@app.post("/tasks", response_model=Task, tags=["tasks"], summary="Create a task")
def create_task(task: Task):
    with get_db() as conn:
        # Convert datetime objects to ISO format strings for storage
        task_dict = task.model_dump()
        task_dict["due_date"] = task_dict["due_date"].isoformat() if task_dict["due_date"] else None
        task_dict["created_at"] = task_dict["created_at"].isoformat()
        task_dict["updated_at"] = task_dict["updated_at"].isoformat()
        task_dict["completed"] = 1 if task_dict["completed"] else 0
        
        conn.execute("""
            INSERT INTO tasks (id, title, description, completed, due_date, created_at, updated_at)
            VALUES (:id, :title, :description, :completed, :due_date, :created_at, :updated_at)
        """, task_dict)
        
        return task


@app.get("/tasks/{task_id}", response_model=Task, tags=["tasks"], summary="Get a task by ID", responses=NOT_FOUND)
def get_task(task_id: str):
    with get_db() as conn:
        cursor = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
        row = cursor.fetchone()
        
        if row is None:
            raise HTTPException(status_code=404, detail="Task not found")
        
        task_dict = dict(row)
        # Convert string dates back to datetime objects
        if task_dict["due_date"]:
            task_dict["due_date"] = datetime.fromisoformat(task_dict["due_date"])
        task_dict["created_at"] = datetime.fromisoformat(task_dict["created_at"])
        task_dict["updated_at"] = datetime.fromisoformat(task_dict["updated_at"])
        task_dict["completed"] = bool(task_dict["completed"])
        
        return Task(**task_dict)


@app.put("/tasks/{task_id}", response_model=Task, tags=["tasks"], summary="Update a task by ID", responses=NOT_FOUND)
def update_task(task_id: str, updated_task: TaskUpdate):
    with get_db() as conn:
        cursor = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
        row = cursor.fetchone()
        
        if row is None:
            raise HTTPException(status_code=404, detail="Task not found")
        
        task_dict = dict(row)
        task_dict.update(updated_task.model_dump(exclude_unset=True))
        task_dict["id"] = task_id
        task_dict["updated_at"] = datetime.now().isoformat()
        if isinstance(task_dict["due_date"], datetime):
            task_dict["due_date"] = task_dict["due_date"].isoformat()
        task_dict["completed"] = 1 if task_dict["completed"] else 0
        
        conn.execute("""
            UPDATE tasks 
            SET title = :title, description = :description, completed = :completed,
                due_date = :due_date, updated_at = :updated_at
            WHERE id = :id
        """, task_dict)
        
        # Fetch and return updated task
        cursor = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
        row = cursor.fetchone()
        task_dict = dict(row)
        if task_dict["due_date"]:
            task_dict["due_date"] = datetime.fromisoformat(task_dict["due_date"])
        task_dict["created_at"] = datetime.fromisoformat(task_dict["created_at"])
        task_dict["updated_at"] = datetime.fromisoformat(task_dict["updated_at"])
        task_dict["completed"] = bool(task_dict["completed"])
        
        return Task(**task_dict)


@app.delete("/tasks/{task_id}", response_model=DeleteResponse, tags=["tasks"], summary="Delete a task by ID", responses=NOT_FOUND)
def delete_task(task_id: str):
    with get_db() as conn:
        cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Task not found")
        
        return {"message": "Task deleted"}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
