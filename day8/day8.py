
# database connection using os

import mysql.connector
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Depends, Query, Response
from mysql.connector import Error, MySQLConnection
from pydantic import BaseModel, ConfigDict, Field, model_validator
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal
import os

# Load environment variables
env_path = Path(__file__).resolve().parent / ".env"

if not env_path.exists():
    env_path = Path(__file__).resolve().parent / ".env"

load_dotenv(env_path)

app = FastAPI(title="Ecommerce Product with Categories API - MYSQL")


# pydantic models

ProductName = Annotated[str, Field(min_length=2, max_length=50)]

Price = Annotated[
    Decimal,
    Field(gt=0, max_digits=10, decimal_places=2)
]

Stock = Annotated[int, Field(ge=0)]


class ProductInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: ProductName
    price: Price
    stock: Stock


class Product(ProductInput):
    id: int


class ProductPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: ProductName | None = None
    price: Price | None = None
    stock: Stock | None = None

    # This will enforce PATCH body to have minimum 1 field
    @model_validator(mode="after")
    def validate_changes(self):
        changes = self.model_dump(exclude_unset=True)

        if not changes:
            raise ValueError("Provide at least one field to update")

        if any(value is None for value in changes.values()):
            raise ValueError("Updated fields cannot be null")

        return self


class Category(BaseModel):
    id: int
    name: str


class CatalogProduct(Product):
    category_id: int | None
    category_name: str | None


# database connection

def get_db():
    try:
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME")
        )

        print("Database connected successfully")

    except Error as exc:
        print("DATABASE ERROR:", repr(exc))
        raise HTTPException(
            status_code=500,
            detail="database connection failed"
        ) from exc

    except (TypeError, ValueError) as exc:
        print("ENVIRONMENT VARIABLE ERROR:", repr(exc))
        raise HTTPException(
            status_code=500,
            detail="Invalid database configuration"
        ) from exc

    try:
        yield connection

    finally:
        connection.close()


Database = Annotated[MySQLConnection, Depends(get_db)]


CATALOG_SELECT = """
SELECT p.id, p.name, p.price, p.stock, p.category_id,
c.name AS category_name
FROM products AS p
LEFT JOIN categories AS c ON c.id = p.category_id
""".strip()


SORT_OPTIONS = {
    "id_asc": "p.id ASC",
    "price_asc": "p.price ASC, p.id ASC",
    "price_desc": "p.price DESC, p.id ASC",
}


SortOrder = Literal["id_asc", "price_asc", "price_desc"]


# find products

def find_product(cursor, product_id: int):
    """find products"""

    cursor.execute(
        f"{CATALOG_SELECT} WHERE p.id = %s",
        (product_id,)
    )

    product = cursor.fetchone()

    if product is None:
        raise HTTPException(
            status_code=404,
            detail="product not found"
        )

    return product


# Category route

@app.get("/categories", response_model=list[Category])
def list_categories(db: Database):

    with db.cursor(dictionary=True) as cursor:
        cursor.execute(
            "SELECT id, name FROM categories ORDER BY name"
        )

        return cursor.fetchall()


# Products route

@app.get("/products", response_model=list[CatalogProduct])
def list_products(
    db: Database,
    category_id: Annotated[int | None, Query(ge=1)] = None,
    q: Annotated[str | None, Query(min_length=1, max_length=50)] = None,
    max_price: Annotated[Decimal | None, Query(gt=0)] = None,
    in_stock: bool | None = None,
    sort: SortOrder = "id_asc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 10,
):

    conditions = []
    values = []

    if category_id is not None:
        conditions.append("p.category_id = %s")
        values.append(category_id)

    if q is not None and q.strip():
        conditions.append("LOCATE(LOWER(%s), LOWER(p.name)) > 0")
        values.append(q.strip())

    if max_price is not None:
        conditions.append("p.price <= %s")
        values.append(max_price)

    if in_stock is not None:
        conditions.append(
            "p.stock > 0" if in_stock else "p.stock = 0"
        )

    sql = CATALOG_SELECT

    if conditions:
        sql += " WHERE " + " AND ".join(conditions)

    offset = (page - 1) * page_size

    sql += f" ORDER BY {SORT_OPTIONS[sort]} LIMIT %s OFFSET %s"

    values.extend([page_size, offset])

    with db.cursor(dictionary=True) as cursor:
        cursor.execute(sql, tuple(values))

        return cursor.fetchall()
# Get single product

@app.get('/products/{product_id}', response_model=CatalogProduct)
def get_product(product_id: int, db: Database):

    with db.cursor(dictionary=True) as cursor:
        return find_product(cursor, product_id)
# Create product

@app.post('/products', response_model=CatalogProduct, status_code=201)
def create_product(product: ProductInput, db: Database):

    with db.cursor(dictionary=True) as cursor:

        cursor.execute(
            """
            INSERT INTO products (name, price, stock)
            VALUES (%s, %s, %s)
            """,
            (product.name, product.price, product.stock)
        )

        product_id = cursor.lastrowid

        db.commit()

        return find_product(cursor, product_id)
# Update product

@app.put('/products/{product_id}', response_model=CatalogProduct)
def update_product(
    product_id: int,
    product: ProductInput,
    db: Database
):

    with db.cursor(dictionary=True) as cursor:

        find_product(cursor, product_id)

        cursor.execute(
            """
            UPDATE products
            SET name = %s, price = %s, stock = %s
            WHERE id = %s
            """,
            (product.name, product.price, product.stock, product_id)
        )

        db.commit()

        return find_product(cursor, product_id)
# Partially update product
@app.patch('/products/{product_id}', response_model=CatalogProduct)
def patch_product(product_id: int, product: ProductPatch, db: Database):
    changes = product.model_dump(exclude_unset=True)

    fields = []
    values = []

    for field, value in changes.items():
        fields.append(f"{field} = %s")
        values.append(value)

    values.append(product_id)

    with db.cursor(dictionary=True) as cursor:
        find_product(cursor, product_id)

        cursor.execute(
            f"""
            UPDATE products
            SET {', '.join(fields)}
            WHERE id = %s
            """,
            tuple(values)
        )

        db.commit()
        return find_product(cursor, product_id)
@app.delete("/products/{product_id}",status_code=204)
def delete_product(product_id:int,db:Database):
    try:
        with db.cursor() as cursor:
            cursor.execute("delete from products where id=%s",(product_id,))
            if cursor.rowcount==0:
                raise HTTPException(status_code=404,detail="Product not found")
            db.commit()
    except (mysql.connector.Error,HTTPException):
        db.rollback()
        raise
    return Response(status_code=204)

# Run application 

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, port=8003)
