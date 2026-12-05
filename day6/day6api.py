#fastapi routes for products
import mysql.connector
from dotenv import dotenv_values
from fastapi import FastAPI,HTTPException,Depends
from pydantic import BaseModel,Field
from decimal import Decimal
from pathlib import Path
from typing import Annotated
#load the envoronment varable from .env file
env_file=Path(__file__).resolve().with_name(".env")
#print(env_file)
if not env_file.is_file():
    raise SystemExit(f".env file is not found at {env_file}")
config=dotenv_values(env_file)
#print(config)
required=("DB_USER","DB_PASSWORD","DB_NAME")
missing=[key for key in required if not config.get(key)]
if missing:
    raise SystemExit(f"Missing or empty settings in .env:{', '.join(missing)}")
app = FastAPI(title="E-Commerce product API-MYSQL")
class ProductInput(BaseModel):
    name:str|None= Field(min_length=2,max_length=100)
    price:Decimal|None = Field(gt=0,max_digits=10,decimal_places=2)
    stock:int|None = Field(ge=0)
class Product(ProductInput):
    id:int
#now we will give our DBConnection
def get_db():
    with mysql.connector.connect(
        host=config.get("DB_HOST"),
        port =int(config.get("DB_PORT")),
        user=config["DB_USER"],
        password=config["DB_PASSWORD"],
        database=config["DB_NAME"],
    )as connection:
        yield connection
Database = Annotated[mysql.connector.MySQLConnection,Depends(get_db)]
print(Database)
@app.get("/")
def home():
    return {"message":"Welcome to E-Commerce MYSQLAPI"}
@app.get("/products",response_model=list[Product])
def list_products(db:Database):
    with db.cursor(dictionary=True) as cursor:
        cursor.execute("SELECT id,name,price,stock FROM products ORDER BY id")
        return cursor.fetchall()
@app.post("/products",response_model=Product)
def create_product(data:ProductInput,db:Database):
    try:
        with db.cursor() as cursor:
            cursor.execute(
                "INSERT INTO products(name,price,stock) VALUES(%s,%s,%s)",
                (data.name,data.price,data.stock)
            )
            product_id = cursor.lastrowid
        db.commit()
    except mysql.connector.Error:
        db.rollback()
        raise
    return Product(id=product_id,**data.model_dump())
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app,port=8003)

