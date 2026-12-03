# Synchronous execution and asynchrnous
#Sync --> function waits for an operation to finish
#Aync-->can suspend while waiting for an awaitable operation
# import time 
# def task(name):
#     #to illustrate basic execution
#     time.sleep(2)
#     print(name,'Completed')
# task("order for vyshu:")
# task("order for vyshnavi:")

#concurrent mechanism 
# import asyncio 
# async def task(name):
#     await asyncio.sleep(2)
#     print(name,'completed')
# async def main():
#     await asyncio.gather(task('order: A'),task('order:B'))
# asyncio.run(main())


#use async def with non-blocking,awaiting libraries..-->FASTAPI
#FASTAPI runs ordinary routes functions,in a thread pool...
#pydantic-->python data validation and serilization library

from fastapi import FastAPI
import uvicorn
#create an abject 
app = FastAPI(title='welcome')
@app.get('/')
def home():
    return{'message':'welcome to journey of FASTAPI'}
if __name__ == '__main__':
    uvicorn.run(app)


