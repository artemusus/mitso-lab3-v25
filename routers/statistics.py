"""Роутер статистики (ADMIN)."""
from fastapi import APIRouter, Header
import asyncpg
from config import DATABASE_URL

router = APIRouter()


def get_db_url():
    return DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")


@router.get("/statistics")
async def get_statistics(x_user_id: str = Header(...)):
    """Статистика продаж и остатков (ADMIN)."""
    assert x_user_id
    conn = await asyncpg.connect(get_db_url())
    try:
        total_sales = await conn.fetchval(
            "SELECT COALESCE(SUM(total_price), 0) FROM app.orders WHERE status_code = 'issued'"
        )
        total_orders = await conn.fetchval(
            "SELECT COUNT(*) FROM app.orders"
        )
        total_products = await conn.fetchval(
            "SELECT COUNT(*) FROM app.products"
        )
        in_stock = await conn.fetchval(
            "SELECT COALESCE(SUM(quantity), 0) FROM app.products WHERE status_code = 'in_stock'"
        )
        reserved = await conn.fetchval(
            "SELECT COALESCE(SUM(reserved_quantity), 0) FROM app.orders WHERE status_code = 'created'"
        )

        return {
            "data": {
                "totalSales": float(total_sales),
                "totalOrders": total_orders,
                "totalProducts": total_products,
                "inStock": in_stock,
                "reserved": reserved
            }
        }
    finally:
        await conn.close()