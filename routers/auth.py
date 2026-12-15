"""
Роутер авторизации: регистрация, вход, выход, подтверждение email, восстановление пароля.
"""
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field
import asyncpg
import bcrypt
from config import DATABASE_URL

router = APIRouter()


class RegisterRequest(BaseModel):
    email: str = Field(..., max_length=320)
    password: str = Field(..., min_length=8, max_length=128)
    fullName: str = Field(..., min_length=1, max_length=200)


class LoginRequest(BaseModel):
    email: str
    password: str


class ConfirmEmailRequest(BaseModel):
    email: str


class PasswordResetRequest(BaseModel):
    email: str
    newPassword: str = Field(..., min_length=8, max_length=128)


def get_db_url():
    return DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")


@router.post("/auth/register", status_code=201)
async def register(data: RegisterRequest):
    """Регистрация нового пользователя."""
    conn = await asyncpg.connect(get_db_url())
    try:
        exists = await conn.fetchval(
            "SELECT id FROM app.accounts WHERE email = $1",
            data.email.lower()
        )
        if exists:
            raise HTTPException(status_code=409, detail="EMAIL_ALREADY_EXISTS")

        password_hash = bcrypt.hashpw(data.password.encode(), bcrypt.gensalt()).decode()

        account_id = await conn.fetchval(
            """INSERT INTO app.accounts (email, password_hash, full_name, role, email_confirmed)
               VALUES ($1, $2, $3, 'USER', FALSE)
               RETURNING id""",
            data.email.lower(), password_hash, data.fullName
        )

        return {"data": {"accountId": str(account_id), "email": data.email.lower()}}
    finally:
        await conn.close()


@router.post("/auth/login")
async def login(data: LoginRequest, x_user_id: str = Header(None)):
    """Авторизация пользователя."""
    if x_user_id:
        raise HTTPException(status_code=403, detail="ALREADY_AUTHENTICATED")

    conn = await asyncpg.connect(get_db_url())
    try:
        account = await conn.fetchrow(
            "SELECT id, password_hash, email_confirmed, is_blocked, role, full_name FROM app.accounts WHERE email = $1",
            data.email.lower()
        )

        if not account:
            raise HTTPException(status_code=401, detail="INVALID_CREDENTIALS")

        if not bcrypt.checkpw(data.password.encode(), account["password_hash"].encode()):
            raise HTTPException(status_code=401, detail="INVALID_CREDENTIALS")

        if not account["email_confirmed"]:
            raise HTTPException(status_code=403, detail="EMAIL_NOT_CONFIRMED")

        if account["is_blocked"]:
            raise HTTPException(status_code=403, detail="ACCOUNT_BLOCKED")

        await conn.execute("UPDATE app.accounts SET is_logged_in = TRUE WHERE id = $1", account["id"])

        return {
            "data": {
                "id": str(account["id"]),
                "email": data.email.lower(),
                "fullName": account["full_name"],
                "role": account["role"]
            }
        }
    finally:
        await conn.close()


@router.post("/auth/confirm-email")
async def confirm_email(data: ConfirmEmailRequest):
    """Подтверждение email."""
    conn = await asyncpg.connect(get_db_url())
    try:
        account = await conn.fetchrow(
            "SELECT id, email_confirmed FROM app.accounts WHERE email = $1",
            data.email.lower()
        )

        if not account:
            raise HTTPException(status_code=404, detail="ACCOUNT_NOT_FOUND")

        if account["email_confirmed"]:
            raise HTTPException(status_code=409, detail="EMAIL_ALREADY_CONFIRMED")

        await conn.execute(
            "UPDATE app.accounts SET email_confirmed = TRUE WHERE id = $1",
            account["id"]
        )

        return {"data": {"emailConfirmed": True}}
    finally:
        await conn.close()


@router.post("/auth/password-reset")
async def password_reset(data: PasswordResetRequest):
    """Восстановление пароля."""
    conn = await asyncpg.connect(get_db_url())
    try:
        account = await conn.fetchrow(
            "SELECT id, email_confirmed FROM app.accounts WHERE email = $1",
            data.email.lower()
        )

        if not account:
            raise HTTPException(status_code=404, detail="ACCOUNT_NOT_FOUND")

        if not account["email_confirmed"]:
            raise HTTPException(status_code=403, detail="EMAIL_NOT_CONFIRMED")

        password_hash = bcrypt.hashpw(data.newPassword.encode(), bcrypt.gensalt()).decode()

        await conn.execute(
            """UPDATE app.accounts
               SET password_hash = $1, is_logged_in = FALSE
               WHERE id = $2""",
            password_hash, account["id"]
        )

        return {"data": {"passwordChanged": True}}
    finally:
        await conn.close()


@router.post("/auth/logout")
async def logout(x_user_id: str = Header(...)):
    """Выход из учётной записи."""
    conn = await asyncpg.connect(get_db_url())
    try:
        result = await conn.execute(
            "UPDATE app.accounts SET is_logged_in = FALSE WHERE id = $1 AND is_logged_in = TRUE",
            x_user_id
        )

        if result == "UPDATE 0":
            raise HTTPException(status_code=401, detail="UNAUTHORIZED")

        return {"data": {"loggedOut": True}}
    finally:
        await conn.close()


@router.get("/account")
async def get_account(x_user_id: str = Header(...)):
    """Получение данных своей учётной записи."""
    conn = await asyncpg.connect(get_db_url())
    try:
        account = await conn.fetchrow(
            """SELECT id, email, full_name, role, email_confirmed, is_logged_in
               FROM app.accounts WHERE id = $1 AND is_logged_in = TRUE""",
            x_user_id
        )

        if not account:
            raise HTTPException(status_code=401, detail="UNAUTHORIZED")

        return {
            "data": {
                "id": str(account["id"]),
                "email": account["email"],
                "fullName": account["full_name"],
                "role": account["role"],
                "emailConfirmed": account["email_confirmed"]
            }
        }
    finally:
        await conn.close()