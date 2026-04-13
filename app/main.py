import os
import secrets
from datetime import timedelta

from fastapi import FastAPI, Depends, HTTPException, status, Request
from fastapi.openapi.docs import get_swagger_ui_html, get_redoc_html
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from pydantic import BaseModel

from app.database import get_db_connection, init_db
from app.models import User, TodoCreate, TodoUpdate, Todo, UserOut
from app.auth import (
    get_password_hash,
    verify_password,
    get_user,
    create_access_token,
    ACCESS_TOKEN_EXPIRE_MINUTES,
    get_current_username_docs,
    get_current_user,
    require_admin,
    require_user,
    require_guest
)

# -----------------
# Setup Environment & App
# -----------------
MODE = os.getenv("MODE", "DEV").upper()

limiter = Limiter(key_func=get_remote_address)

# Disable default docs immediately
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@app.on_event("startup")
def on_startup():
    init_db()

# -----------------
# Task 6.3 - Secure Documentation (DEV/PROD logic)
# -----------------
if MODE == "DEV":
    @app.get("/docs", include_in_schema=False)
    async def get_documentation(username: str = Depends(get_current_username_docs)):
        return get_swagger_ui_html(openapi_url="/openapi.json", title="Docs")

    @app.get("/openapi.json", include_in_schema=False)
    async def get_open_api_endpoint(username: str = Depends(get_current_username_docs)):
        return JSONResponse(get_openapi(title="FastAPI", version="1.0.0", routes=app.routes))

elif MODE == "PROD":
    @app.get("/docs", include_in_schema=False)
    async def fake_docs():
        raise HTTPException(status_code=404, detail="Not Found")
    
    @app.get("/redoc", include_in_schema=False)
    async def fake_redoc():
        raise HTTPException(status_code=404, detail="Not Found")
        
    @app.get("/openapi.json", include_in_schema=False)
    async def fake_openapi():
        raise HTTPException(status_code=404, detail="Not Found")

# -----------------
# Task 6.5 - Auth Endpoints (JWT + SQLite)
# -----------------

@app.post("/register", status_code=status.HTTP_201_CREATED)
@limiter.limit("1/minute")
async def register(request: Request, user: User):
    conn = get_db_connection()
    db_user = get_user(conn, user.username)
    if db_user:
        conn.close()
        raise HTTPException(status_code=409, detail="User already exists")
    
    hashed_pass = get_password_hash(user.password)
    # Default role user
    cursor = conn.cursor()
    cursor.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", 
                   (user.username, hashed_pass, "user"))
    conn.commit()
    conn.close()
    
    # Task 8.1 expected return
    return {"message": "New user created"}  # or User registered successfully!

@app.post("/login")
@limiter.limit("5/minute")
async def login(request: Request, user_cred: User):
    conn = get_db_connection()
    user_in_db = get_user(conn, user_cred.username)
    conn.close()
    
    if not user_in_db:
        raise HTTPException(status_code=404, detail="User not found")
        
    # Prevent timing attack on username validation (implicitly handled by searching db above)
    # But for strict requirement of task "secrets.compare_digest for username":
    is_valid_user = secrets.compare_digest(user_in_db.username.encode('utf8'), user_cred.username.encode('utf8'))
    
    if not is_valid_user or not verify_password(user_cred.password, user_in_db.hashed_password):
        raise HTTPException(status_code=401, detail="Authorization failed")
        
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user_in_db.username, "role": user_in_db.role}, 
        expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

# -----------------
# Task 6.4/7.1 - Protected Resource
# -----------------
@app.get("/protected_resource")
async def protected_resource(current_user: UserOut = Depends(require_guest)):
    return {"message": "Access granted", "user": current_user.username, "role": current_user.role}

@app.get("/admin/dashboard")
async def admin_dashboard(current_user: UserOut = Depends(require_admin)):
    return {"message": "Welcome to the admin dashboard"}

# -----------------
# Task 8.2 - Todos CRUD (SQLite)
# -----------------
@app.post("/todos", status_code=status.HTTP_201_CREATED)
async def create_todo(todo: TodoCreate):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO todos (title, description, completed) VALUES (?, ?, ?)",
        (todo.title, todo.description, False)
    )
    conn.commit()
    todo_id = cursor.lastrowid
    
    cursor.execute("SELECT id, title, description, completed FROM todos WHERE id = ?", (todo_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row)

@app.get("/todos/{todo_id}")
async def get_todo(todo_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, description, completed FROM todos WHERE id = ?", (todo_id,))
    row = cursor.fetchone()
    conn.close()
    
    if row is None:
        raise HTTPException(status_code=404, detail="Todo not found")
    return dict(row)

@app.put("/todos/{todo_id}")
async def update_todo(todo_id: int, todo: TodoUpdate):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM todos WHERE id = ?", (todo_id,))
    row = cursor.fetchone()
    
    if row is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Todo not found")
        
    cursor.execute(
        "UPDATE todos SET title = ?, description = ?, completed = ? WHERE id = ?",
        (todo.title, todo.description, todo.completed, todo_id)
    )
    conn.commit()
    cursor.execute("SELECT id, title, description, completed FROM todos WHERE id = ?", (todo_id,))
    updated_row = cursor.fetchone()
    conn.close()
    return dict(updated_row)

@app.delete("/todos/{todo_id}")
async def delete_todo(todo_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM todos WHERE id = ?", (todo_id,))
    if cursor.fetchone() is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Todo not found")
        
    cursor.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
    conn.commit()
    conn.close()
    return {"message": "Item deleted successfully!"}
