import os
import secrets
from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials, OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.database import get_db_connection
from app.models import UserInDB, TokenData

# Password Hashing setup
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Security setup
security_basic = HTTPBasic()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

# Environment / JWT Config
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "supersecret-dev-key")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def get_user(conn, username: str) -> Optional[UserInDB]:
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, password as hashed_password, role FROM users WHERE username = ?", (username,))
    row = cursor.fetchone()
    if row:
        return UserInDB(**dict(row))
    return None

# Task 6.3 - Basic Auth for documentation protection (DEV MODE)
def get_current_username_docs(credentials: HTTPBasicCredentials = Depends(security_basic)):
    expected_user = os.getenv("DOCS_USER", "valid_user")
    expected_password = os.getenv("DOCS_PASSWORD", "valid_password")
    
    is_user_ok = secrets.compare_digest(credentials.username.encode("utf8"), expected_user.encode("utf8"))
    is_pass_ok = secrets.compare_digest(credentials.password.encode("utf8"), expected_password.encode("utf8"))

    if not (is_user_ok and is_pass_ok):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username

# Task 6.4/6.5 - JWT generation
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

# Verify Current JWT User
def get_current_user(token: str = Depends(oauth2_scheme)) -> UserInDB:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        role: str = payload.get("role")
        if username is None:
            raise credentials_exception
        token_data = TokenData(username=username, role=role)
    except JWTError:
        raise credentials_exception
        
    conn = get_db_connection()
    user = get_user(conn, username=token_data.username)
    conn.close()
    
    if user is None:
        raise credentials_exception
    return user

# Task 7.1 - Role checking dependencies
def require_role(required_roles: list[str]):
    def role_checker(current_user: UserInDB = Depends(get_current_user)):
        if current_user.role not in required_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions"
            )
        return current_user
    return role_checker

require_admin = require_role(["admin"])
require_user = require_role(["admin", "user"])
require_guest = require_role(["admin", "user", "guest"])
