"""Роутер товаров (спортивный инвентарь)."""
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field
from typing import Optional
import asyncpg
from config import DATABASE_URL

router = APIRouter()


class ProductCreate(BaseModel):
    name: str = Field(..., max_length=200)
    brand: str = Field(..., max_length=100)
    categoryId: str
    price: float = Field(..., gt=0)
    weight: Optional[float] = None
    size: Optional[str] = None
    material: Optional[str] = None
    color: Optional[str] = None
    quantity: int = Field(..., ge=0)
    status: str


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=200)
    brand: Optional[str] = Field(None, max_length=100)
    categoryId: Optional[str] = None
    price: Optional[float] = None
    weight: Optional[float] = None
    size: Optional[str] = None
    material: Optional[str] = None
    color: Optional[str] = None
    quantity: Optional[int] = None
    status: Optional[str] = None


class QuantityUpdate(BaseModel):
    quantity: int = Field(..., ge=0)


class StatusUpdate(BaseModel):
    status: str


def get_db_url():
    return DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")


@router.get("/products")
async def list_products(
    category_id: Optional[str] = None,
    brand: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    status: Optional[str] = None
):
    """Список товаров с фильтрацией."""
    conn = await asyncpg.connect(get_db_url())
    try:
        query = """SELECT p.id, p.name, p.brand, p.category_id as "categoryId",
                          p.price, p.status_code as status, p.size,
                          p.weight, p.quantity, p.created_at as "createdAt"
                   FROM app.products p WHERE 1=1"""
        params = []

        if category_id:
            params.append(category_id)
            query += f" AND p.category_id = ${len(params)}"
        if brand:
            params.append(brand)
            query += f" AND p.brand ILIKE ${len(params)}"
        if min_price is not None:
            params.append(min_price)
            query += f" AND p.price >= ${len(params)}"
        if max_price is not None:
            params.append(max_price)
            query += f" AND p.price <= ${len(params)}"
        if status:
            params.append(status)
            query += f" AND p.status_code = ${len(params)}"

        query += " ORDER BY p.name"
        rows = await conn.fetch(query, *params)
        return {"data": [dict(r) for r in rows]}
    finally:
        await conn.close()


@router.get("/products/{product_id}")
async def get_product(product_id: str):
    """Один товар по ID."""
    conn = await asyncpg.connect(get_db_url())
    try:
        row = await conn.fetchrow(
            """SELECT p.id, p.name, p.brand, p.category_id as "categoryId",
                      p.price, p.status_code as status, p.size,
                      p.weight, p.material, p.color, p.quantity,
                      p.created_at as "createdAt"
               FROM app.products p WHERE p.id = $1""",
            product_id
        )
        if not row:
            raise HTTPException(status_code=404, detail="PRODUCT_NOT_FOUND")
        return {"data": dict(row)}
    finally:
        await conn.close()


@router.post("/products", status_code=201)
async def create_product(data: ProductCreate, x_user_id: str = Header(...)):
    """Создание товара (OPERATOR, ADMIN)."""
    assert x_user_id  # используется middleware для проверки прав
    conn = await asyncpg.connect(get_db_url())
    try:
        product_id = await conn.fetchval(
            """INSERT INTO app.products
               (name, brand, category_id, price, weight, size, material, color, quantity, status_code)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
               RETURNING id""",
            data.name, data.brand, data.categoryId, data.price,
            data.weight, data.size, data.material, data.color,
            data.quantity, data.status
        )
        return {"data": {"id": str(product_id), "name": data.name}}
    finally:
        await conn.close()


@router.patch("/products/{product_id}")
async def update_product(product_id: str, data: ProductUpdate, x_user_id: str = Header(...)):
    """Редактирование товара."""
    assert x_user_id
    conn = await asyncpg.connect(get_db_url())
    try:
        updates = []
        params = []

        if data.quantity is not None and data.quantity < 0:
            raise HTTPException(status_code=400, detail="VALIDATION_ERROR")
        if data.price is not None and data.price <= 0:
            raise HTTPException(status_code=400, detail="VALIDATION_ERROR")

        field_map = {
            "name": data.name,
            "brand": data.brand,
            "category_id": data.categoryId,
            "price": data.price,
            "weight": data.weight,
            "size": data.size,
            "material": data.material,
            "color": data.color,
            "quantity": data.quantity,
            "status_code": data.status
        }

        for db_field, value in field_map.items():
            if value is not None:
                params.append(value)
                updates.append(f"{db_field} = ${len(params)}")

        if not updates:
            raise HTTPException(status_code=400, detail="VALIDATION_ERROR")

        params.append(product_id)
        await conn.execute(
            f"UPDATE app.products SET {', '.join(updates)} WHERE id = ${len(params)}",
            *params
        )
        return {"data": {"updated": True}}
    finally:
        await conn.close()


@router.delete("/products/{product_id}")
async def delete_product(product_id: str, x_user_id: str = Header(...)):
    """Удаление товара (ADMIN)."""
    assert x_user_id
    conn = await asyncpg.connect(get_db_url())
    try:
        result = await conn.execute("DELETE FROM app.products WHERE id = $1", product_id)
        if result == "DELETE 0":
            raise HTTPException(status_code=404, detail="PRODUCT_NOT_FOUND")
        return {"data": {"deleted": True}}
    finally:
        await conn.close()


@router.get("/product-statuses")
async def list_product_statuses():
    """Справочник статусов товаров."""
    conn = await asyncpg.connect(get_db_url())
    try:
        rows = await conn.fetch(
            "SELECT code, title FROM app.product_statuses ORDER BY sort_order"
        )
        return {"data": [dict(r) for r in rows]}
    finally:
        await conn.close()


@router.patch("/products/{product_id}/status")
async def update_product_status(product_id: str, data: StatusUpdate, x_user_id: str = Header(...)):
    """Изменение статуса товара."""
    assert x_user_id
    conn = await asyncpg.connect(get_db_url())
    try:
        await conn.execute(
            "UPDATE app.products SET status_code = $1 WHERE id = $2",
            data.status, product_id
        )
        return {"data": {"id": product_id, "status": data.status}}
    finally:
        await conn.close()


@router.patch("/products/{product_id}/quantity")
async def update_product_quantity(product_id: str, data: QuantityUpdate, x_user_id: str = Header(...)):
    """Изменение количества на складе."""
    assert x_user_id
    quantity = data.quantity

    conn = await asyncpg.connect(get_db_url())
    try:
        await conn.execute(
            "UPDATE app.products SET quantity = $1 WHERE id = $2",
            quantity, product_id
        )
        return {"data": {"id": product_id, "quantity": quantity}}
    finally:
        await conn.close()