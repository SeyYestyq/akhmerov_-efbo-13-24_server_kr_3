from pydantic import BaseModel, Field
from typing import Optional

# -----------------
# User Models
# -----------------

class UserBase(BaseModel):
    username: str

class User(UserBase):
    password: str

class UserInDB(UserBase):
    id: int
    hashed_password: str
    role: str = "user"

class UserOut(UserBase):
    # Safe model to return to client (no passwords)
    id: int
    role: str

# -----------------
# Token Models
# -----------------
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None
    role: Optional[str] = None

# -----------------
# Todo Models
# -----------------

class TodoBase(BaseModel):
    title: str
    description: Optional[str] = None

class TodoCreate(TodoBase):
    pass

class TodoUpdate(TodoBase):
    completed: bool

class Todo(TodoBase):
    id: int
    completed: bool

    class Config:
        from_attributes = True
