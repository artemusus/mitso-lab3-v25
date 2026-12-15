"""Роутер заказов."""
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field
from typing import Optional
import asyncpg
from config import DATABASE_URL

router = APIRouter()


class OrderCreate(BaseModel):
    productId: str
    quantity: int = Field(..., ge=1)
    size: Optional[str] = None
    contactPhone: str
    contactName: str
    deliveryAddress: Optional[str] = None


def get_db_url():
    return DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")


@router.post("/orders", status_code=201)
async def create_order(data: OrderCreate, x_user_id: str = Header(...)):
    """Создание заказа (USER)."""
    assert x_user_id
    conn = await asyncpg.connect(get_db_url())
    try:
        product = await conn.fetchrow(
            "SELECT price, quantity, status_code FROM app.products WHERE id = $1",
            data.productId
        )
        if not product:
            raise HTTPException(status_code=404, detail="PRODUCT_NOT_FOUND")

        if product["quantity"] < data.quantity:
            raise HTTPException(status_code=400, detail="INSUFFICIENT_STOCK")

        await conn.execute(
            "UPDATE app.products SET quantity = quantity - $1 WHERE id = $2",
            data.quantity, data.productId
        )

        total_price = float(product["price"]) * data.quantity

        order_id = await conn.fetchval(
            """INSERT INTO app.orders
               (user_id, status_code, contact_name, contact_phone, delivery_address, total_price, reserved_quantity)
               VALUES ($1, 'created', $2, $3, $4, $5, $6)
               RETURNING id""",
            x_user_id, data.contactName, data.contactPhone,
            data.deliveryAddress, total_price, data.quantity
        )

        await conn.execute(
            """INSERT INTO app.order_items
               (order_id, product_id, quantity, price_at_order, size)
               VALUES ($1, $2, $3, $4, $5)""",
            order_id, data.productId, data.quantity, float(product["price"]), data.size
        )

        return {
            "data": {
                "orderId": str(order_id),
                "status": "created",
                "reservedQuantity": data.quantity
            }
        }
    finally:
        await conn.close()


@router.get("/orders/my")
async def list_my_orders(x_user_id: str = Header(...)):
    """Список своих заказов (USER)."""
    assert x_user_id
    conn = await asyncpg.connect(get_db_url())
    try:
        rows = await conn.fetch(
            """SELECT o.id, o.status_code as status, o.total_price as "totalPrice",
                      o.contact_name as "contactName", o.contact_phone as "contactPhone",
                      o.delivery_address as "deliveryAddress", o.created_at as "createdAt"
               FROM app.orders o WHERE o.user_id = $1
               ORDER BY o.created_at DESC""",
            x_user_id
        )
        return {"data": [dict(r) for r in rows]}
    finally:
        await conn.close()


@router.get("/orders/my/{order_id}")
async def get_my_order(order_id: str, x_user_id: str = Header(...)):
    """Один свой заказ."""
    assert x_user_id
    conn = await asyncpg.connect(get_db_url())
    try:
        row = await conn.fetchrow(
            """SELECT o.id, o.status_code as status, o.total_price as "totalPrice",
                      o.contact_name as "contactName", o.contact_phone as "contactPhone",
                      o.delivery_address as "deliveryAddress", o.created_at as "createdAt"
               FROM app.orders o WHERE o.id = $1 AND o.user_id = $2""",
            order_id, x_user_id
        )
        if not row:
            raise HTTPException(status_code=404, detail="ORDER_NOT_FOUND")
        return {"data": dict(row)}
    finally:
        await conn.close()


@router.post("/orders/my/{order_id}/cancel")
async def cancel_my_order(order_id: str, x_user_id: str = Header(...)):
    """Отмена своего заказа."""
    assert x_user_id
    conn = await asyncpg.connect(get_db_url())
    try:
        order = await conn.fetchrow(
            "SELECT id, status_code, reserved_quantity FROM app.orders WHERE id = $1 AND user_id = $2",
            order_id, x_user_id
        )
        if not order:
            raise HTTPException(status_code=404, detail="ORDER_NOT_FOUND")

        if order["status_code"] != "created":
            raise HTTPException(status_code=409, detail="ORDER_STATUS_CONFLICT")

        items = await conn.fetch(
            "SELECT product_id, quantity FROM app.order_items WHERE order_id = $1",
            order_id
        )
        for item in items:
            await conn.execute(
                "UPDATE app.products SET quantity = quantity + $1 WHERE id = $2",
                item["quantity"], item["product_id"]
            )

        await conn.execute(
            "UPDATE app.orders SET status_code = 'cancelled' WHERE id = $1",
            order_id
        )
        return {"data": {"cancelled": True}}
    finally:
        await conn.close()


@router.get("/orders")
async def list_all_orders(x_user_id: str = Header(...)):
    """Список всех заказов (OPERATOR, ADMIN)."""
    assert x_user_id
    conn = await asyncpg.connect(get_db_url())
    try:
        rows = await conn.fetch(
            """SELECT o.id, o.user_id as "userId", o.status_code as status,
                      o.total_price as "totalPrice", o.contact_name as "contactName",
                      o.contact_phone as "contactPhone", o.created_at as "createdAt"
               FROM app.orders o ORDER BY o.created_at DESC"""
        )
        return {"data": [dict(r) for r in rows]}
    finally:
        await conn.close()


@router.get("/orders/{order_id}")
async def get_order(order_id: str, x_user_id: str = Header(...)):
    """Один любой заказ (OPERATOR, ADMIN)."""
    assert x_user_id
    conn = await asyncpg.connect(get_db_url())
    try:
        row = await conn.fetchrow(
            """SELECT o.id, o.user_id as "userId", o.status_code as status,
                      o.total_price as "totalPrice", o.contact_name as "contactName",
                      o.contact_phone as "contactPhone", o.delivery_address as "deliveryAddress",
                      o.created_at as "createdAt"
               FROM app.orders o WHERE o.id = $1""",
            order_id
        )
        if not row:
            raise HTTPException(status_code=404, detail="ORDER_NOT_FOUND")
        return {"data": dict(row)}
    finally:
        await conn.close()


@router.post("/orders/{order_id}/confirm")
async def confirm_order(order_id: str, x_user_id: str = Header(...)):
    """Подтверждение заказа (OPERATOR, ADMIN)."""
    assert x_user_id
    conn = await asyncpg.connect(get_db_url())
    try:
        order = await conn.fetchrow(
            "SELECT id, status_code FROM app.orders WHERE id = $1", order_id
        )
        if not order:
            raise HTTPException(status_code=404, detail="ORDER_NOT_FOUND")
        if order["status_code"] != "created":
            raise HTTPException(status_code=409, detail="ORDER_STATUS_CONFLICT")

        await conn.execute(
            "UPDATE app.orders SET status_code = 'confirmed' WHERE id = $1", order_id
        )
        return {"data": {"confirmed": True}}
    finally:
        await conn.close()


@router.post("/orders/{order_id}/issue")
async def issue_order(order_id: str, x_user_id: str = Header(...)):
    """Выдача заказа (OPERATOR, ADMIN)."""
    assert x_user_id
    conn = await asyncpg.connect(get_db_url())
    try:
        order = await conn.fetchrow(
            "SELECT id, status_code FROM app.orders WHERE id = $1", order_id
        )
        if not order:
            raise HTTPException(status_code=404, detail="ORDER_NOT_FOUND")
        if order["status_code"] != "confirmed":
            raise HTTPException(status_code=409, detail="ORDER_STATUS_CONFLICT")

        await conn.execute(
            "UPDATE app.orders SET status_code = 'issued' WHERE id = $1", order_id
        )
        return {"data": {"issued": True}}
    finally:
        await conn.close()


@router.post("/orders/{order_id}/cancel")
async def cancel_order_by_operator(order_id: str, x_user_id: str = Header(...)):
    """Отмена заказа оператором."""
    assert x_user_id
    conn = await asyncpg.connect(get_db_url())
    try:
        order = await conn.fetchrow(
            "SELECT id, status_code FROM app.orders WHERE id = $1", order_id
        )
        if not order:
            raise HTTPException(status_code=404, detail="ORDER_NOT_FOUND")
        if order["status_code"] not in ["created", "confirmed"]:
            raise HTTPException(status_code=409, detail="ORDER_STATUS_CONFLICT")

        items = await conn.fetch(
            "SELECT product_id, quantity FROM app.order_items WHERE order_id = $1", order_id
        )
        for item in items:
            await conn.execute(
                "UPDATE app.products SET quantity = quantity + $1 WHERE id = $2",
                item["quantity"], item["product_id"]
            )

        await conn.execute(
            "UPDATE app.orders SET status_code = 'cancelled' WHERE id = $1", order_id
        )
        return {"data": {"cancelled": True}}
    finally:
        await conn.close()