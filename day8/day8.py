
#database connection using os

import mysql.connector
from dotenv import load_dotenv
from fastapi import FastAPI,HTTPException,Depends,Query,Response
from mysql.connector import Error,MySQLConnection
from pydantic import BaseModel,ConfigDict,Field,model_validator
from decimal import Decimal
from pathlib import Path
from typing import Annotated,Literal
import os

# Load environment variables
env_path = Path(__file__).resolve().parent.parent / ".env"

if not env_path.exists():
    env_path = Path(__file__).resolve().parent / ".env"

load_dotenv(env_path)

app = FastAPI(title = "Ecommerce Product with Categories API - MYSQL")


#pydantic models

ProductName = Annotated[str,Field(min_length=2,max_length=50)]

Price = Annotated[Decimal,Field(gt=0,max_digits=10,
                                decimal_places=2)]

Stock = Annotated[int,Field(ge=0)]


class ProductInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name:ProductName
    price:Price
    stock:Stock


class Product(ProductInput):
    id : int


class ProductPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name:ProductName | None = None
    price :Price | None = None
    stock : Stock | None = None

    #this will enforce patch body to have min 1 field
    @model_validator(mode="after")
    def validate_changes(self):
        changes = self.model_dump(exclude_unset=True)

        if not changes:
            raise ValueError("Provide at least one field to update")

        if any(value is None for value in changes.values()):
            raise ValueError("Updated fields cannot be null")

        return self


class Category(BaseModel):
    id : int
    name : str


class CatalogProduct(Product):
    category_id : int | None
    category_name : str | None


#database connection

def get_db():
    try:
        connection = mysql.connector.connect(
            host = os.getenv("DB_HOST"),
            port = int(os.getenv("DB_PORT", "3306")),
            user = os.getenv('DB_USER'),
            password = os.getenv('DB_PASSWORD'),
            database = os.getenv('DB_NAME')
        )

        print("Database connected successfully")

    except Error as exc:
        print("DATABASE ERROR:", repr(exc))
        raise HTTPException(
            status_code=500,
            detail="database connection failed"
        ) from exc

    except (TypeError,ValueError) as exc:
        print("ENVIRONMENT VARIABLE ERROR:", repr(exc))
        raise HTTPException(
            status_code=500,
            detail="Invalid database configuration"
        ) from exc

    try:
        yield connection

    finally:
        connection.close()


Database = Annotated[MySQLConnection,Depends(get_db)]


CATALOG_SELECT = """
SELECT p.id,p.name,p.price,p.stock,p.category_id,
c.name AS category_name
FROM products AS p
LEFT JOIN categories AS c ON c.id = p.category_id""".strip()


SORT_OPTIONS = {
    "id_asc" : "p.id ASC",
    "price_asc":"p.price ASC,p.id ASC",
    "price_desc" :"p.price DESC,p.id ASC",
}

sortOrder = Literal["id_asc","price_asc","price_desc"]


#find products

def find_product(cursor,product_id:int):
    """find products"""

    cursor.execute(
        f"{CATALOG_SELECT} where p.id =%s",
        (product_id,)
    )

    product = cursor.fetchone()

    if product is None:
        raise HTTPException(status_code=404,detail="product not found")

    return product


#Category route

@app.get("/categories",response_model=list[Category])
def list_categories(db:Database):
    with db.cursor(dictionary=True) as cursor:
        cursor.execute("SELECT id,name from categories ORDER BY name")

        return cursor.fetchall()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app,port=8003)
