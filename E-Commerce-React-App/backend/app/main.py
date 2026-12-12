from fastapi import FastAPI
from .database import Database
app=FastAPI(title="E-commerce Project")
@app.get("/test-db")
def test_db(db:Database):
    cursor=db.cursor()
    cursor.execute("SELECT 1")
    result=cursor.fetchone()
    return {"status":"Connected to MySQL","result":result}
if __name__=="__main__":
    import uvicorn 
    uvicorn.run(app,port=8005)