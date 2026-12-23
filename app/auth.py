import hashlib
import hmac
import secrets
import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import services
from app.db import SessionLocal
from app.models import Token, User
from app.rules import clean_allergens

router = APIRouter()
bearer = HTTPBearer(auto_error=False)
TOKEN_SECONDS = 30 * 24 * 3600


class Profile(BaseModel):
    city: str
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = []
    budget: int = Field(500, gt=0)
    address: str = ""


class Login(BaseModel):
    email: str = Field(pattern=r"^\S+@\S+\.\S+$")
    password: str = Field(min_length=8, max_length=128)


class Signup(Login):
    profile: Profile


def hash_password(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + ":" + digest.hex()


def check_password(password, stored):
    salt = bytes.fromhex(stored.split(":")[0])
    return hmac.compare_digest(hash_password(password, salt), stored)


def sha(token):
    return hashlib.sha256(token.encode()).hexdigest()


def issue_token(db, user_id):
    token = secrets.token_urlsafe(32)
    db.add(Token(token_hash=sha(token), user_id=user_id, expires_at=int(time.time()) + TOKEN_SECONDS))
    return token


def profile_fields(db, profile):
    services.city_centre(db, profile.city)  # rejects cities we do not serve
    return profile.model_dump() | {"allergens": sorted(clean_allergens(profile.allergens))}


def user_from_token(db, token):
    """Returns the user, or None. The MCP server will use this too."""
    row = db.get(Token, sha(token))
    if row is None or row.expires_at < time.time():
        return None
    return db.get(User, row.user_id)


def current_user_id(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    with SessionLocal() as db:
        user = user_from_token(db, credentials.credentials) if credentials else None
        if user is None:
            raise HTTPException(401, "missing or invalid token")
        return user.id


@router.post("/api/signup")
def signup(body: Signup):
    try:
        with SessionLocal.begin() as db:
            user = User(email=body.email.lower(), password_hash=hash_password(body.password),
                        **profile_fields(db, body.profile))
            db.add(user)
            db.flush()
            return {"token": issue_token(db, user.id)}
    except IntegrityError:
        raise HTTPException(409, "email already registered")


@router.post("/api/login")
def login(body: Login):
    with SessionLocal.begin() as db:
        user = db.scalar(select(User).where(User.email == body.email.lower()))
        if user is None or not check_password(body.password, user.password_hash):
            raise HTTPException(401, "wrong email or password")
        return {"token": issue_token(db, user.id)}


@router.post("/api/eval/token")
def eval_token(profile: Profile):
    with SessionLocal.begin() as db:
        user = User(**profile_fields(db, profile))
        db.add(user)
        db.flush()
        return {"token": issue_token(db, user.id)}


def view(user):
    return {f: getattr(user, f) for f in ("email", "address", "city", "diet", "allergens", "budget")}


@router.get("/api/profile")
def get_profile(user_id: int = Depends(current_user_id)):
    with SessionLocal() as db:
        return view(db.get(User, user_id))


@router.put("/api/profile")
def put_profile(profile: Profile, user_id: int = Depends(current_user_id)):
    with SessionLocal.begin() as db:
        user = db.get(User, user_id)
        for key, value in profile_fields(db, profile).items():
            setattr(user, key, value)
        return view(user)
