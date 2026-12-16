from typing import Annotated
from fastapi import APIRouter,HTTPException
from mysql.connector import Error,IntegrityError,errorcode
from pydantic import BaseModel,Field,ConfigDict,EmailStr,StringConstraints
from pwdlib import PasswordHash  #pip install pwdlib
from database import Database
#Registration endpoint...
router = APIRouter(prefix="/auth",tags=["Auth"])
hasher = PasswordHash.recommended()

class RegisterInput(BaseModel):
    model_config = ConfigDict(extra = "forbid")
    name: Annotated[str,
                    StringConstraints(
                        strip_whitespace=True,min_length=2,
                        max_length=50
                    ),]
    email:Annotated[EmailStr,Field(max_length=254)]
    password:str = Field(min_length=8,max_length=50)

class RegisteredUser(BaseModel):
    id:int
    name : str
    email : EmailStr
    is_verified : bool

@router.post("/register",response_model=RegisteredUser,
             status_code=201)
def register(user:RegisterInput,db:Database):
    email = user.email.lower()
    hashed_password = hasher.hash(user.password)
    try:
        with db.cursor() as cursor:
            cursor.execute(
                """INSERT INTO USERS(name,email,password_hash)
                VALUES (%s,%s,%s)
                """,(user.name,email,hashed_password),
            )
            result = RegisteredUser(
                id=cursor.lastrowid,
                name=user.name,
                email=email,is_verified=False,
            )
        db.commit()
    except IntegrityError as exec:
        db.rollback()
        if exec.errno == errorcode.ER_DUP_ENTRY:
            raise HTTPException(
                status_code=409,
                detail="An account with this email already exists"
            )from exec
    except Error:
        db.rollback()
        raise
    return result
#Validateinput --> hashpassword --> insertion mysql --> commit
#-->return the public user fields --> react can receive
