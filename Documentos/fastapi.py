
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2AuthorizationCodeBearer, OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt

from pydantic import BaseModel, datetime,  timedelta, timezone
import bcrypt

SECRET_KEY = "misecreto"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

app = FastAPI()
auth2_scheme = OAuth2AuthorizationCodeBearer(tokenUrl="token")

db_user = {
    "admin": {
        "username": "admin",
        "full_name": "Admin User",
        "email": "admin@example.com",
        "hashed_password": bcrypt.hashpw("admin".encode("utf-8"), bcrypt.gensalt()).decode("utf-8"),
        "disabled": False,
        "roles": ["admin"],
    },
    "user": {
        "username": "user",
        "full_name": "Normal User",
        "email": "user@example.com",
        "hashed_password": bcrypt.hashpw("user".encode("utf-8"), bcrypt.gensalt()).decode("utf-8"),
        "disabled": False,
        "roles": ["user"],
    }
}

class User(BaseModel):
    username: str
    full_name: str
    email: str
    disabled: bool
    roles: list[str]
class UserInDB(User):
    hashed_password: str
class Token(BaseModel):
    access_token: str
    token_type: str