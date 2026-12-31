"""Authentication & Demo Guest session API (salted scrypt + HMAC-SHA256 bearer tokens)."""

import base64
from collections import defaultdict, deque
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import UserAccount

router = APIRouter(prefix="/api/auth", tags=["auth"])

_EPHEMERAL_SECRET = secrets.token_hex(32)
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_TOKEN_TTL_SECONDS = 7 * 24 * 3600  # 7 days


class _AuthRateLimiter:
    def __init__(self, max_requests: int, window_seconds: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, request: Request) -> None:
        ip = (request.client.host if request.client else "unknown") or "unknown"
        now = time.monotonic()
        q = self._hits[ip]
        cutoff = now - self.window_seconds
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= self.max_requests:
            raise HTTPException(status_code=429, detail="Too many authentication attempts. Please wait a minute.")
        q.append(now)


_auth_limiter = _AuthRateLimiter(max_requests=25, window_seconds=60.0)


def _signing_key() -> bytes:
    configured = get_settings().auth_secret.strip()
    return (configured or _EPHEMERAL_SECRET).encode("utf-8")


def _hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt_b64, dk_b64 = stored.split("$", 2)
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(dk_b64)
        actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64u_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode((data + pad).encode("ascii"))


def _create_token(payload: dict) -> str:
    full = {**payload, "exp": int(time.time()) + _TOKEN_TTL_SECONDS}
    body = _b64u_encode(json.dumps(full, separators=(",", ":")).encode("utf-8"))
    sig = _b64u_encode(hmac.new(_signing_key(), body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def _verify_token(token: str) -> dict | None:
    try:
        body, sig = token.split(".", 1)
        expected = _b64u_encode(hmac.new(_signing_key(), body.encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected):
            return None
        payload = json.loads(_b64u_decode(body).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


class SignupRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=200)
    password: str = Field(..., min_length=8, max_length=128)
    company: str | None = Field(default=None, max_length=160)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=200)
    password: str = Field(..., min_length=1, max_length=128)


class UserProfile(BaseModel):
    id: str
    name: str
    email: str
    company: str | None = None
    is_demo: bool = False


class AuthResponse(BaseModel):
    token: str
    user: UserProfile


def _profile_from_user(user: UserAccount) -> UserProfile:
    return UserProfile(
        id=user.id,
        name=user.name,
        email=user.email,
        company=user.company,
        is_demo=user.is_demo,
    )


@router.post("/signup", response_model=AuthResponse, status_code=201)
def signup(req: SignupRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    """Register a new operator account with salted scrypt password hashing."""
    _auth_limiter.check(request)
    email = req.email.strip().lower()
    if not _EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if db.query(UserAccount).filter(UserAccount.email == email).first():
        raise HTTPException(status_code=409, detail="An account with that email already exists. Try signing in instead.")

    user = UserAccount(
        id=f"USR-{uuid.uuid4().hex[:8].upper()}",
        name=req.name.strip(),
        email=email,
        company=(req.company or "").strip() or None,
        password_hash=_hash_password(req.password),
        is_demo=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    profile = _profile_from_user(user)
    return AuthResponse(token=_create_token(profile.model_dump()), user=profile)


@router.post("/login", response_model=AuthResponse)
def login(req: LoginRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    """Authenticate an operator account and issue a signed bearer token."""
    _auth_limiter.check(request)
    email = req.email.strip().lower()
    user = db.query(UserAccount).filter(UserAccount.email == email).first()
    if not user or not _verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    profile = _profile_from_user(user)
    return AuthResponse(token=_create_token(profile.model_dump()), user=profile)


@router.post("/demo", response_model=AuthResponse)
def start_demo_session() -> AuthResponse:
    """Issue a clearly labeled DEMO guest session so visitors & judges can explore immediately."""
    profile = UserProfile(
        id="DEMO-GUEST",
        name="Demo Explorer",
        email="demo@routemind.ai",
        company="RouteMind Interactive Demo",
        is_demo=True,
    )
    return AuthResponse(token=_create_token(profile.model_dump()), user=profile)


@router.get("/me", response_model=UserProfile)
def get_current_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> UserProfile:
    """Validate bearer token and return the active user or demo guest profile."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token.")
    token = authorization.split(" ", 1)[1].strip()
    payload = _verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Session expired or invalid. Please sign in again.")
    if payload.get("is_demo"):
        return UserProfile(
            id=str(payload.get("id", "DEMO-GUEST")),
            name=str(payload.get("name", "Demo Explorer")),
            email=str(payload.get("email", "demo@routemind.ai")),
            company=payload.get("company"),
            is_demo=True,
        )
    user = db.query(UserAccount).filter(UserAccount.id == payload.get("id")).first()
    if not user:
        raise HTTPException(status_code=401, detail="Account not found.")
    return _profile_from_user(user)


@router.post("/logout")
def logout() -> dict[str, str]:
    return {"status": "signed_out"}
