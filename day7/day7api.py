
# FastAPI E-Commerce Product Inventory with MySQL

import mysql.connector
from dotenv import dotenv_values
from fastapi import FastAPI, HTTPException, Depends, Response
from pydantic import BaseModel, Field
from decimal import Decimal
from pathlib import Path
from typing import Annotated


# Load environment variables
env_file = Path(__file__).resolve().with_name(".env")

if not env_file.is_file():
    raise SystemExit(f".env file is not found at {env_file}")

config = dotenv_values(env_file)

required = ("DB_USER", "DB_PASSWORD", "DB_NAME")
missing = [key for key in required if not config.get(key)]

if missing:
    raise SystemExit(f"Missing settings: {', '.join(missing)}")


app = FastAPI(title="Day 7 - E-Commerce Product API")


# Product Model
class ProductInput(BaseModel):
    model_config = {"extra": "forbid"}

    name: str | None = Field(default=None, min_length=2, max_length=100)
    price: Decimal | None = Field(
        default=None, gt=0, max_digits=10, decimal_places=2
    )
    stock: int | None = Field(default=None, ge=0)


class Product(ProductInput):
    id: int


# MySQL Database Connection
def get_db():
    with mysql.connector.connect(
        host=config.get("DB_HOST", "127.0.0.1"),
        port=int(config.get("DB_PORT", "3306")),
        user=config["DB_USER"],
        password=config["DB_PASSWORD"],
        database=config["DB_NAME"],
    ) as connection:
        yield connection


Database = Annotated[
    mysql.connector.MySQLConnection,
    Depends(get_db)
]


@app.get("/")
def home():
    return {"message": "Welcome to Day 7 E-Commerce MySQL API"}


# GET - List all products
@app.get("/products", response_model=list[Product])
def list_products(db: Database):
    with db.cursor(dictionary=True) as cursor:
        cursor.execute(
            "SELECT id, name, price, stock FROM products ORDER BY id"
        )
        return cursor.fetchall()


# POST - Create product
@app.post("/products", response_model=Product)
def create_product(data: ProductInput, db: Database):
    if any(value is None for value in data.model_dump().values()):
        raise HTTPException(status_code=422, detail="All fields are required")

    try:
        with db.cursor() as cursor:
            cursor.execute(
                "INSERT INTO products(name, price, stock) VALUES(%s, %s, %s)",
                (data.name, data.price, data.stock)
            )
            product_id = cursor.lastrowid

        db.commit()

    except mysql.connector.Error:
        db.rollback()
        raise

    return Product(id=product_id, **data.model_dump())


# Common function for PUT and PATCH
def save_product(product_id: int, changes: dict, db: Database) -> Product:
    try:
        with db.cursor(dictionary=True, buffered=True) as cursor:

            cursor.execute(
                """
                SELECT id, name, price, stock
                FROM products
                WHERE id = %s
                FOR UPDATE
                """,
                (product_id,)
            )

            current = cursor.fetchone()

            if current is None:
                raise HTTPException(
                    status_code=404,
                    detail="Product not found"
                )

            updated = Product.model_validate({**current, **changes})

            cursor.execute(
                """
                UPDATE products
                SET name=%s, price=%s, stock=%s
                WHERE id=%s
                """,
                (
                    updated.name,
                    updated.price,
                    updated.stock,
                    product_id
                )
            )

        db.commit()
        return updated

    except (mysql.connector.Error, HTTPException):
        db.rollback()
        raise


# PUT - Replace all product details
@app.put("/products/{product_id}", response_model=Product)
def replace_product(
    product_id: int,
    data: ProductInput,
    db: Database
):
    values = data.model_dump()

    if any(value is None for value in values.values()):
        raise HTTPException(
            status_code=422,
            detail="All three fields are required for PUT"
        )

    return save_product(product_id, values, db)


# PATCH - Update selected fields
@app.patch("/products/{product_id}", response_model=Product)
def update_product(
    product_id: int,
    data: ProductInput,
    db: Database
):
    changes = data.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=400,
            detail="Send at least one field to update"
        )

    if any(value is None for value in changes.values()):
        raise HTTPException(
            status_code=422,
            detail="Omit fields which you want to keep"
        )

    return save_product(product_id, changes, db)


# DELETE - Delete product
@app.delete("/products/{product_id}", status_code=204)
def delete_product(product_id: int, db: Database):
    try:
        with db.cursor() as cursor:
            cursor.execute(
                "DELETE FROM products WHERE id=%s",
                (product_id,)
            )

            if cursor.rowcount == 0:
                raise HTTPException(
                    status_code=404,
                    detail="Product not found"
                )

        db.commit()

    except (mysql.connector.Error, HTTPException):
        db.rollback()
        raise

    return Response(status_code=204)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8003)
