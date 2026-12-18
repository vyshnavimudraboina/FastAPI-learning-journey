
from typing import Annotated

from fastapi import APIRouter, HTTPException
from mysql.connector import Error, IntegrityError, errorcode
from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    EmailStr,
    StringConstraints
)
from pwdlib import PasswordHash
from database import Database
import hmac
import secrets
import logging
import os
import smtplib
import ssl
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage


# Create authentication router
router = APIRouter(prefix="/auth", tags=["Auth"])

# Initialize password hasher
password_hasher = PasswordHash.recommended()
logger = logging.getLogger("uvicorn.error")

# OTP validations
OTP_LIFETIME = timedelta(minutes=5)
OTP_RESEND_DELAY = timedelta(seconds=60)
OTP_MAX_ATTEMPTS = 5

SEND_OTP_RESPONSE = {
    "message": "if the account needs verification, a code will be sent"
}


# Registration input validation
class RegisterInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=2,
            max_length=50
        )
    ]

    email: Annotated[
        EmailStr,
        Field(max_length=254)
    ]

    password: str = Field(
        min_length=8,
        max_length=50
    )


# Public user response model
class RegisteredUser(BaseModel):
    id: int
    name: str
    email: EmailStr
    is_verified: bool


class SendOTPInput(BaseModel):
    email: EmailStr


class VerifyOTPInput(BaseModel):
    email: EmailStr
    otp: str = Field(pattern=r"^[0-9]{6}$")


class UserOutput(BaseModel):
    id: int
    name: str
    email: EmailStr
    is_verified: bool


class LoginInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=100)


# Database and OTP helpers
@contextmanager
def transaction(db):
    db.start_transaction()
    try:
        with db.cursor(dictionary=True) as cursor:
            yield cursor
        db.commit()
    except Exception:
        db.rollback()
        raise


def utc_now():
    # OTP columns store UTC in MySQL datetime fields
    return datetime.now(timezone.utc).replace(
        tzinfo=None,
        microsecond=0
    )


# OTP function
def hash_otp(user_id: int, otp: str) -> str:
    secret = os.getenv("OTP_SECRET", "").strip()

    if not secret:
        logger.error("OTP_SECRET is missing")
        raise HTTPException(
            status_code=503,
            detail="Email verification is not available"
        )

    return hmac.digest(
        secret.encode("utf-8"),
        f"{user_id}:{otp}".encode("utf-8"),
        "sha256",
    ).hex()


# Send OTP email function
def send_otp_email(email: str, otp: str):
    host = os.getenv("SMTP_HOST", "").strip()
    port = os.getenv("SMTP_PORT", "").strip()
    username = os.getenv("SMTP_USER", "").strip()
    password = "".join(
        os.getenv("SMTP_APP_PASSWORD", "").strip()
    )

    settings = {
        "SMTP_HOST": host,
        "SMTP_PORT": port,
        "SMTP_USER": username,
        "SMTP_APP_PASSWORD": password
    }

    # Validate SMTP settings
    missing = [
        name for name, value in settings.items() if not value
    ]

    print(missing)

    if missing:
        raise ValueError(
            f"Missing SMTP Settings: {', '.join(missing)}"
        )

    message = EmailMessage()
    message["From"] = username
    message["To"] = email
    message["Subject"] = "myshop Email Verification"

    # Email body
    message.set_content(
        f"your myshop verification code is {otp}.\n\n"
        "this OTP is secure and make sure to login early. "
        "Expires 5 minutes"
    )

    with smtplib.SMTP(host, int(port), timeout=15) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(username, password)
        smtp.send_message(message)


# User registration endpoint
@router.post(
    "/register",
    response_model=RegisteredUser,
    status_code=201
)
def register(user: RegisterInput, db: Database):

    # Convert email to lowercase
    email = user.email.lower()

    # Hash the password before storing it
    hashed_password = password_hasher.hash(user.password)

    try:
        # Open database cursor
        with db.cursor() as cursor:

            # Insert new user into MySQL
            cursor.execute(
                """
                INSERT INTO users (name, email, password_hash)
                VALUES (%s, %s, %s)
                """,
                (user.name, email, hashed_password)
            )

            # Prepare public user response
            result = RegisteredUser(
                id=cursor.lastrowid,
                name=user.name,
                email=email,
                is_verified=False
            )

        # Save transaction
        db.commit()

    # Handle duplicate email errors
    except IntegrityError as exc:
        db.rollback()

        if exc.errno == errorcode.ER_DUP_ENTRY:
            raise HTTPException(
                status_code=409,
                detail="An account with this email already exists"
            ) from exc

        raise

    # Handle other MySQL errors
    except Error:
        db.rollback()
        raise

    # Return registered user details
    return result


# Send OTP endpoint
@router.post("/send-otp")
def send_otp(payload: SendOTPInput, db: Database):

    email = str(payload.email).lower()

    with transaction(db) as cursor:

        cursor.execute(
            """
            SELECT id, is_verified, otp_sent_at
            FROM users
            WHERE email = %s FOR UPDATE
            """,
            (email,),
        )

        user = cursor.fetchone()

        if user is None or user["is_verified"]:
            return SEND_OTP_RESPONSE

        now = utc_now()
        sent_at = user["otp_sent_at"]

        if sent_at is not None and now < sent_at + OTP_RESEND_DELAY:
            return SEND_OTP_RESPONSE

        otp = f"{secrets.randbelow(1_000_000):06d}"

        cursor.execute(
            """
            UPDATE users
            SET otp_hash = %s,
                otp_sent_at = %s,
                otp_expires_at = %s,
                otp_attempts = 0
            WHERE id = %s
            """,
            (
                hash_otp(user["id"], otp),
                now,
                now + OTP_LIFETIME,
                user["id"]
            ),
        )

        try:
            send_otp_email(email, otp)

            # Added success message
            print("OTP SENT SUCCESSFULLY")

        except (OSError, ValueError, smtplib.SMTPException) as error:

            logger.exception(
                "OTP Mail delivery failed for user ID %s",
                user["id"]
            )

            raise HTTPException(
                status_code=502,
                detail="Could not send Verification mail"
            ) from error

    return SEND_OTP_RESPONSE
@router.post("/send-otp")
def send_otp(payload:SendOTPInput,db:Database):
    email = str(payload.email).lower()
    with transaction(db) as cursor:
        cursor.execute(
            """SELECT id,is_verified,otp_sent_at
            FROM users where email =%s FOR UPDATE""",
            (email,),
        )
        user= cursor.fetchone()
        if user is None or user["is_verified"]:
            return SEND_OTP_RESPONSE
        now = utc_now()
        sent_at=user["otp_sent_at"]
        if sent_at is not None and now < sent_at + OTP_RESEND_DELAY:
            return SEND_OTP_RESPONSE
        otp = f"{secrets.randbelow(1_000_000):06d}"
        cursor.execute(
            """UPDATE USERS
            SET otp_hash=%s,
            otp_sent_at=%s,
            otp_expires_at=%s,
            otp_attempts=0 where id=%s""",
            (hash_otp(user["id"],otp),now,
             now+OTP_LIFETIME,user["id"]),
        )
        try:
            send_otp_email(email,otp)
        except(OSError,ValueError)as error:
            logger.exception("OTP Mail delivery failed \
            for user ID %s",user["id"])
            raise HTTPException(
                status_code=502,
                detail="Could not send Verification mail"
            )from error
    return SEND_OTP_RESPONSE

@router.post('/verify-otp')
def verify_otp(payload:VerifyOTPInput,db:Database):
    email = str(payload.email).lower()
    with transaction(db) as cursor:
        cursor.execute(
            """SELECT id,is_verified,otp_hash,otp_attempts,
            otp_expires_at
            FROM USERS where email = %s FOR UPDATE
            """,(email,),
        )
        user= cursor.fetchone()
        if user is None or user["is_verified"] or not user["otp_hash"]:
            raise HTTPException(status_code=400,
                                detail="Invalid or Expired verification code")
        expires_at = user["otp_expires_at"]
        if expires_at is None or utc_now() >= expires_at:
            raise HTTPException(status_code=400,
                                detail="Code Expired,request a new one")
        if user["otp_attempts"] >= OTP_MAX_ATTEMPTS:
            raise HTTPException(status_code=429,
                                detail="Too many atempts.")
        matches = hmac.compare_digest(
            user['otp_hash'],
            hash_otp(user["id"],payload.otp)
        )
        if matches:
            cursor.execute(
                """UPDATE USERS
                SET IS_VERIFIED = 1,otp_hash=NULL,
                otp_expires_at=NULL,otp_attempts=0
                where id=%s""",(user["id"],),
            )
        else:
            cursor.execute(
                """UPDATE USERS SET 
                otp_attempts = otp_attempts+1 where
                id = %s""",(user["id"],),
            )
    #Raise the transaction commits so failed attempt is saved
    if not matches:
        raise HTTPException(status_code=400,
                            detail="Incorrect Verification code")
    return {"message":"Email Verified Successfully",
            "is_verified":True}    

@router.post('/login',response_model=UserOutput)
def login(payload:LoginInput,db:Database):
    email = str(payload.email).lower()
    with db.cursor(dictionary=True) as cursor:
        cursor.execute(
            """SELECT id,name,email,password_hash,is_verified
            from USERS where email = %s""",(email,),

    )
        user = cursor.fetchone()
    if user is None or not password_hasher.verify(payload.password,user["password_hash"]):
        raise HTTPException(status_code=401,detail="invalid email or password")
    if not user["is_verified"]:
        raise HTTPException(status_code=403,detail="verify your email before loging")
    return UserOutput(
        id = user["id"],
        name = user["name"],
        email=user["email"],
        is_verified=True
    )




















