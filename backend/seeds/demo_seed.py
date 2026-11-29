"""Carga reproducible de datos de demostración en el esquema `demo`."""

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.core.config import Settings, get_settings
from app.core.event_loop import use_selector_event_loop
from app.db.models import Role, User
from app.modules.auth.passwords import hash_password
from faker import Faker
from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    Text,
    bindparam,
    insert,
    text,
    update,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlmodel import col, select

metadata = MetaData(schema="demo")

categories = Table(
    "categories",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("name", String(80), nullable=False),
    Column("description", Text),
)
customers = Table(
    "customers",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("email", String(320), nullable=False),
    Column("full_name", String(160), nullable=False),
    Column("country", String(80), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)
products = Table(
    "products",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("category_id", Integer, nullable=False),
    Column("sku", String(40), nullable=False),
    Column("name", String(160), nullable=False),
    Column("unit_price", Numeric(12, 2), nullable=False),
    Column("is_active", Boolean, nullable=False),
)
orders = Table(
    "orders",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("customer_id", Integer, nullable=False),
    Column("order_date", DateTime(timezone=True), nullable=False),
    Column("status", String(20), nullable=False),
    Column("total_amount", Numeric(14, 2), nullable=False),
)
order_items = Table(
    "order_items",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("order_id", BigInteger, nullable=False),
    Column("product_id", Integer, nullable=False),
    Column("quantity", Integer, nullable=False),
    Column("unit_price", Numeric(12, 2), nullable=False),
    Column("line_total", Numeric(14, 2), nullable=False),
)
payments = Table(
    "payments",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("order_id", BigInteger, nullable=False),
    Column("method", String(30), nullable=False),
    Column("amount", Numeric(14, 2), nullable=False),
    Column("status", String(20), nullable=False),
    Column("paid_at", DateTime(timezone=True)),
)
shipments = Table(
    "shipments",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("order_id", BigInteger, nullable=False),
    Column("carrier", String(60), nullable=False),
    Column("tracking_number", String(60), nullable=False),
    Column("status", String(20), nullable=False),
    Column("shipped_at", DateTime(timezone=True)),
    Column("delivered_at", DateTime(timezone=True)),
)

CATEGORY_NAMES = (
    "Electrónica",
    "Hogar",
    "Deportes",
    "Moda",
    "Libros",
    "Belleza",
    "Jardinería",
    "Automotriz",
)
ORDER_STATUSES = ("pending", "paid", "shipped", "completed", "cancelled")
PAYMENT_METHODS = ("card", "bank_transfer", "cash", "wallet")
CARRIERS = ("DHL", "FedEx", "UPS", "Correos")
DEMO_USERS = (
    ("viewer@querylens.test", "viewer"),
    ("analyst@querylens.test", "analyst"),
    ("admin@querylens.test", "admin"),
)
INSERT_BATCH = 2000
MONEY = Decimal("0.01")
CUSTOMER_START_DATE = datetime(2022, 1, 1, tzinfo=UTC)
ORDER_START_DATE = datetime(2023, 1, 1, tzinfo=UTC)
DATA_END_DATE = datetime(2026, 11, 28, tzinfo=UTC)


def money(value: Decimal | float) -> Decimal:
    """Redondea importes a dos decimales como los almacena PostgreSQL."""
    return Decimal(str(value)).quantize(MONEY, rounding=ROUND_HALF_UP)


async def insert_returning_ids(
    session: AsyncSession,
    table: Table,
    rows: list[dict[str, object]],
) -> list[int]:
    """Inserta un lote y devuelve los identificadores generados."""
    result = await session.execute(insert(table).values(rows).returning(table.c.id))
    return [int(row[0]) for row in result.all()]


async def seed_categories(session: AsyncSession, fake: Faker) -> list[int]:
    """Carga las categorías fijas del dataset."""
    rows = [
        {"name": name, "description": f"Productos de {name.lower()} para demostración"}
        for name in CATEGORY_NAMES
    ]
    del fake
    return await insert_returning_ids(session, categories, rows)


async def seed_customers(session: AsyncSession, fake: Faker, count: int) -> list[int]:
    """Genera clientes con correos únicos y deterministas."""
    rows: list[dict[str, object]] = []
    for index in range(count):
        rows.append(
            {
                "email": f"cliente{index + 1:06d}@example.com",
                "full_name": fake.name(),
                "country": fake.country(),
                "created_at": fake.date_time_between(
                    start_date=CUSTOMER_START_DATE, end_date=DATA_END_DATE
                ).replace(tzinfo=UTC),
            }
        )
    return await insert_returning_ids(session, customers, rows)


async def seed_products(
    session: AsyncSession, fake: Faker, category_ids: Sequence[int], count: int
) -> list[tuple[int, Decimal]]:
    """Genera productos con precios estables por semilla."""
    rows: list[dict[str, object]] = []
    prices: list[Decimal] = []
    for index in range(count):
        price = money(Decimal(fake.random_int(min=500, max=90000)) / 100)
        prices.append(price)
        rows.append(
            {
                "category_id": category_ids[index % len(category_ids)],
                "sku": f"SKU-{index + 1:06d}",
                "name": f"{fake.word().capitalize()} {fake.word()}",
                "unit_price": price,
                "is_active": index % 20 != 0,
            }
        )
    ids = await insert_returning_ids(session, products, rows)
    return list(zip(ids, prices, strict=True))


async def seed_orders(
    session: AsyncSession,
    fake: Faker,
    settings: Settings,
    customer_ids: Sequence[int],
    catalog: Sequence[tuple[int, Decimal]],
) -> int:
    """Genera órdenes, items, pagos y envíos en lotes acotados."""
    total = settings.seed_orders
    created = 0
    while created < total:
        batch_size = min(INSERT_BATCH, total - created)
        order_rows: list[dict[str, object]] = []
        dates: list[datetime] = []
        statuses: list[str] = []
        for _ in range(batch_size):
            date = fake.date_time_between(
                start_date=ORDER_START_DATE, end_date=DATA_END_DATE
            ).replace(tzinfo=UTC)
            dates.append(date)
            status = fake.random_element(ORDER_STATUSES)
            statuses.append(status)
            order_rows.append(
                {
                    "customer_id": fake.random_element(customer_ids),
                    "order_date": date,
                    "status": status,
                    "total_amount": money(0),
                }
            )
        order_ids = await insert_returning_ids(session, orders, order_rows)

        item_rows: list[dict[str, object]] = []
        payment_rows: list[dict[str, object]] = []
        shipment_rows: list[dict[str, object]] = []
        totals: list[dict[str, object]] = []
        for order_id, date, status in zip(order_ids, dates, statuses, strict=True):
            order_total = Decimal("0")
            for _ in range(fake.random_int(min=1, max=4)):
                product_id, unit_price = fake.random_element(catalog)
                quantity = fake.random_int(min=1, max=5)
                line_total = money(unit_price * quantity)
                order_total += line_total
                item_rows.append(
                    {
                        "order_id": order_id,
                        "product_id": product_id,
                        "quantity": quantity,
                        "unit_price": unit_price,
                        "line_total": line_total,
                    }
                )
            totals.append({"oid": order_id, "total": money(order_total)})

            payment_status = (
                "failed"
                if status == "cancelled"
                else "pending"
                if status == "pending"
                else "succeeded"
            )
            payment_rows.append(
                {
                    "order_id": order_id,
                    "method": fake.random_element(PAYMENT_METHODS),
                    "amount": money(order_total),
                    "status": payment_status,
                    "paid_at": date + timedelta(hours=1) if payment_status == "succeeded" else None,
                }
            )

            if status in {"shipped", "completed"}:
                shipped_at = date + timedelta(days=1)
                delivered_at = shipped_at + timedelta(days=fake.random_int(min=1, max=6))
                shipment_rows.append(
                    {
                        "order_id": order_id,
                        "carrier": fake.random_element(CARRIERS),
                        "tracking_number": f"TRK-{order_id:012d}",
                        "status": "delivered" if status == "completed" else "shipped",
                        "shipped_at": shipped_at,
                        "delivered_at": delivered_at if status == "completed" else None,
                    }
                )

        for table, rows in (
            (order_items, item_rows),
            (payments, payment_rows),
            (shipments, shipment_rows),
        ):
            if rows:
                await session.execute(insert(table).values(rows))
        await session.execute(
            update(orders)
            .where(orders.c.id == bindparam("oid"))
            .values(total_amount=bindparam("total")),
            totals,
        )
        await session.commit()
        created += batch_size
    return created


async def reset_demo(session: AsyncSession) -> None:
    """Vacía las tablas y reinicia sus identidades conservando la estructura."""
    names = ", ".join(
        f"demo.{table.name}"
        for table in (shipments, payments, order_items, orders, products, customers, categories)
    )
    await session.execute(text(f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"))
    await session.commit()


async def refresh_views(session: AsyncSession) -> None:
    """Actualiza la vista materializada después de cargar los datos."""
    await session.execute(text("REFRESH MATERIALIZED VIEW demo.mv_top_products"))
    await session.commit()


async def seed_demo_users(session: AsyncSession, password: str) -> list[str]:
    """Crea o actualiza los usuarios demo con un rol por cada perfil."""
    roles: dict[str, Role] = {}
    for name in ("viewer", "analyst", "admin"):
        result = await session.execute(select(Role).where(col(Role.name) == name))
        role = result.scalars().one_or_none()
        if role is None:
            role = Role(name=name)
            session.add(role)
            await session.flush()
        roles[name] = role

    hashed_password = hash_password(password)
    for email, role_name in DEMO_USERS:
        result = await session.execute(select(User).where(col(User.email) == email))
        user = result.scalars().one_or_none()
        if user is None:
            user = User(email=email, hashed_password=hashed_password, roles=[roles[role_name]])
            session.add(user)
        else:
            user.hashed_password = hashed_password
            user.is_active = True
            user.roles = [roles[role_name]]
    await session.commit()
    return [email for email, _role_name in DEMO_USERS]


async def run_seed(settings: Settings, orders: int, reset: bool, seed: int | None) -> int:
    """Ejecuta la carga completa y devuelve la cantidad de órdenes creadas."""
    from app.db.session import create_engine

    effective = settings.model_copy(update={"seed_orders": orders}) if orders else settings
    if seed is not None:
        effective = effective.model_copy(update={"seed_random_seed": seed})
    fake = Faker()
    fake.seed_instance(effective.seed_random_seed)

    engine = create_engine(effective)
    factory = async_sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)
    try:
        async with factory() as session:
            if reset:
                await reset_demo(session)
            category_ids = await seed_categories(session, fake)
            customer_ids = await seed_customers(session, fake, 1000)
            catalog = await seed_products(session, fake, category_ids, 200)
            created = await seed_orders(session, fake, effective, customer_ids, catalog)
            await seed_demo_users(session, effective.seed_demo_password.get_secret_value())
            await refresh_views(session)
            return created
    finally:
        await engine.dispose()


def parse_args() -> argparse.Namespace:
    """Lee las opciones de línea de comandos del cargador."""
    parser = argparse.ArgumentParser(description="Carga datos reproducible del esquema demo")
    parser.add_argument("--orders", type=int, default=None, help="cantidad de órdenes a generar")
    parser.add_argument("--seed", type=int, default=None, help="semilla de Faker")
    parser.add_argument("--reset", action="store_true", help="vacía las tablas antes de cargar")
    return parser.parse_args()


async def main() -> None:
    """Punto de entrada del cargador de datos."""
    args = parse_args()
    settings = get_settings()
    created = await run_seed(settings, args.orders, args.reset, args.seed)
    emails = ", ".join(email for email, _role in DEMO_USERS)
    print(f"Seed completado: {created} órdenes generadas")
    print(f"Usuarios demo actualizados: {emails}")
    print("Contraseña demo: valor de SEED_DEMO_PASSWORD")


if __name__ == "__main__":
    use_selector_event_loop()
    asyncio.run(main())
