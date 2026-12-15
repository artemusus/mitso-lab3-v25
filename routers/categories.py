"""Роутер категорий спортивного инвентаря."""
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field
from typing import Optional
import asyncpg
from config import DATABASE_URL

router = APIRouter()


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)


def get_db_url():
    return DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")


@router.get("/categories")
async def list_categories():
    """Список всех категорий."""
    conn = await asyncpg.connect(get_db_url())
    try:
        rows = await conn.fetch(
            """SELECT c.id, c.name, c.description,
                      COUNT(p.id) as "productCount"
               FROM app.categories c
               LEFT JOIN app.products p ON c.id = p.category_id
               GROUP BY c.id, c.name, c.description
               ORDER BY c.name"""
        )
        return {"data": [dict(r) for r in rows]}
    finally:
        await conn.close()


@router.get("/categories/{category_id}")
async def get_category(category_id: str):
    """Одна категория по ID."""
    conn = await asyncpg.connect(get_db_url())
    try:
        row = await conn.fetchrow(
            "SELECT id, name, description FROM app.categories WHERE id = $1",
            category_id
        )
        if not row:
            raise HTTPException(status_code=404, detail="CATEGORY_NOT_FOUND")
        return {"data": dict(row)}
    finally:
        await conn.close()


@router.post("/categories", status_code=201)
async def create_category(data: CategoryCreate, x_user_id: str = Header(...)):
    """Создание категории (OPERATOR, ADMIN)."""
    assert x_user_id
    conn = await asyncpg.connect(get_db_url())
    try:
        exists = await conn.fetchval(
            "SELECT id FROM app.categories WHERE name = $1", data.name
        )
        if exists:
            raise HTTPException(status_code=409, detail="CATEGORY_ALREADY_EXISTS")

        cat_id = await conn.fetchval(
            "INSERT INTO app.categories (name, description) VALUES ($1, $2) RETURNING id",
            data.name, data.description
        )
        return {"data": {"id": str(cat_id), "name": data.name, "description": data.description}}
    finally:
        await conn.close()


@router.patch("/categories/{category_id}")
async def update_category(category_id: str, data: CategoryUpdate, x_user_id: str = Header(...)):
    """Редактирование категории."""
    assert x_user_id
    conn = await asyncpg.connect(get_db_url())
    try:
        updates = []
        params = []
        if data.name is not None:
            updates.append(f"name = ${len(params)+1}")
            params.append(data.name)
        if data.description is not None:
            updates.append(f"description = ${len(params)+1}")
            params.append(data.description)

        if not updates:
            raise HTTPException(status_code=400, detail="VALIDATION_ERROR")

        params.append(category_id)
        await conn.execute(
            f"UPDATE app.categories SET {', '.join(updates)} WHERE id = ${len(params)}",
            *params
        )
        return {"data": {"updated": True}}
    finally:
        await conn.close()


@router.delete("/categories/{category_id}")
async def delete_category(category_id: str, x_user_id: str = Header(...)):
    """Удаление категории (ADMIN)."""
    assert x_user_id
    conn = await asyncpg.connect(get_db_url())
    try:
        result = await conn.execute("DELETE FROM app.categories WHERE id = $1", category_id)
        if result == "DELETE 0":
            raise HTTPException(status_code=404, detail="CATEGORY_NOT_FOUND")
        return {"data": {"deleted": True}}
    finally:
        await conn.close()