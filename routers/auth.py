import os
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Literal
import jwt
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from database import supabase

router = APIRouter(prefix="/api/auth", tags=["Auth & Users (2 Role)"])

JWT_SECRET = os.getenv("JWT_SECRET", "rahasia-wms-default")
JWT_ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    hashed = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${hashed}"


def verify_password(password: str, stored_hash: str) -> bool:
    if not stored_hash or "$" not in stored_hash:
        return False
    salt, hashed = stored_hash.split("$", 1)
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return secrets.compare_digest(check, hashed)


class RegisterRequest(BaseModel):
    nama: str
    email: str
    password: str
    role: Literal["Admin Gudang", "Staf Gudang"] = "Staf Gudang"


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post("/register")
def register_user(payload: RegisterRequest):
    existing = supabase.table("users").select("id").eq("email", payload.email).execute()
    if existing.data:
        raise HTTPException(status_code=400, detail="Email sudah terdaftar")

    res = (
        supabase.table("users")
        .insert(
            {
                "nama": payload.nama,
                "email": payload.email,
                "role": payload.role,
                "password_hash": hash_password(payload.password),
            }
        )
        .execute()
    )
    user = res.data[0]
    user.pop("password_hash", None)
    return {"message": "Akun berhasil dibuat", "user": user}


@router.post("/login")
def login_user(payload: LoginRequest):
    res = supabase.table("users").select("*").eq("email", payload.email).execute()
    if not res.data:
        raise HTTPException(status_code=401, detail="Email atau password salah")

    user = res.data[0]
    if not verify_password(payload.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Email atau password salah")

    exp = datetime.now(timezone.utc) + timedelta(hours=24)
    token = jwt.encode(
        {"sub": user["id"], "email": user["email"], "role": user["role"], "exp": exp},
        JWT_SECRET,
        algorithm=JWT_ALGORITHM,
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "nama": user["nama"],
            "email": user["email"],
            "role": user["role"],
        },
    }


@router.get("/users")
def list_users():
    return supabase.table("users").select("id, nama, email, role, created_at").order("created_at", desc=True).execute().data