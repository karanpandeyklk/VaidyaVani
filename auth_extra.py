"""Email OTP authentication and Google sign-in for VaidyaVani."""

import os
import re
import time
import secrets
import hashlib
import datetime as dt
import httpx
import jwt

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from main import (
    User,
    db,
    hp,
    SECRET,
    me,
    is_account_active,
    PasswordResetRequest,
    ApprovedPasswordReset,
)

router = APIRouter()

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
DEMO_MODE = os.getenv("DEMO_MODE", "0") == "1"

# OTPs and pending registrations are held in memory.
# They expire after 10 minutes or when successfully used.
OTP_RECORDS = {}
PENDING_REGISTRATIONS = {}
OTP_REQUESTS = {}


def google_ready() -> bool:
    return bool(GOOGLE_CLIENT_ID) and not GOOGLE_CLIENT_ID.startswith("PASTE")


class RegisterStart(BaseModel):
    name: str
    phone: str
    email: str
    password: str
    language: str = "Hindi"
    lang_code: str = "hi-IN"
    caregiver: str = ""
    role: str = "patient"


class RegisterVerify(BaseModel):
    email: str
    otp: str


class SignIn(BaseModel):
    identifier: str
    password: str


class Forgot(BaseModel):
    identifier: str


class Reset(BaseModel):
    identifier: str
    otp: str
    new_password: str


class NewPw(BaseModel):
    new_password: str


class GoogleIn(BaseModel):
    credential: str
    role: str = "patient"
    language: str = "Hindi"
    lang_code: str = "hi-IN"


class PasswordResetHelp(BaseModel):
    message: str = ""


def normalize_email(value: str) -> str:
    return value.strip().lower()


def valid_email(value: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value))


def too_many_requests(key: str, limit: int = 3, window: int = 3600) -> bool:
    now = time.time()
    recent = [t for t in OTP_REQUESTS.get(key, []) if now - t < window]

    if len(recent) >= limit:
        OTP_REQUESTS[key] = recent
        return True

    recent.append(now)
    OTP_REQUESTS[key] = recent
    return False


def otp_digest(otp: str) -> str:
    return hashlib.sha256(otp.encode("utf-8")).hexdigest()


def send_email_otp(recipient: str, otp: str, purpose: str) -> None:
    api_key = os.getenv("BREVO_API_KEY", "").strip()
    sender_email = os.getenv("BREVO_SENDER_EMAIL", "").strip()
    sender_name = os.getenv("BREVO_SENDER_NAME", "VaidyaVani").strip()

    if not api_key or not sender_email:
        raise HTTPException(
            status_code=503,
            detail="Email service is not configured.",
        )

    payload = {
        "sender": {
            "name": sender_name,
            "email": sender_email,
        },
        "to": [
            {"email": recipient},
        ],
        "subject": f"Your VaidyaVani {purpose} verification code",
        "textContent": (
            f"Hello,\n\n"
            f"Your VaidyaVani verification code is: {otp}\n\n"
            f"This code is valid for 10 minutes.\n"
            f"Do not share this code with anyone.\n\n"
            f"If you did not request this code, ignore this email.\n\n"
            f"Regards,\nVaidyaVani Team"
        ),
    }

    try:
        response = httpx.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={
                "accept": "application/json",
                "api-key": api_key,
                "content-type": "application/json",
            },
            json=payload,
            timeout=20,
        )
    except httpx.RequestError as exc:
        print(f"BREVO API CONNECTION ERROR: {type(exc).__name__}")
        raise HTTPException(
            status_code=502,
            detail="Unable to send the email right now. Please try again later.",
        ) from exc

    if response.status_code not in (200, 201, 202):
        print(
            f"BREVO API ERROR: HTTP {response.status_code}: " f"{response.text[:300]}"
        )
        raise HTTPException(
            status_code=502,
            detail="Unable to send the email right now. Please try again later.",
        )


def send_admin_notification(subject: str, message: str) -> None:
    api_key = os.getenv("BREVO_API_KEY", "").strip()
    sender_email = os.getenv("BREVO_SENDER_EMAIL", "").strip()
    sender_name = os.getenv("BREVO_SENDER_NAME", "VaidyaVani").strip()
    admin_email = os.getenv("ADMIN_NOTIFICATION_EMAIL", "").strip()

    if not admin_email:
        print("ADMIN NOTIFICATION SKIPPED: ADMIN_NOTIFICATION_EMAIL is not configured.")
        return

    if not api_key or not sender_email:
        print("ADMIN NOTIFICATION FAILED: Brevo is not configured.")
        return

    payload = {
        "sender": {
            "name": sender_name,
            "email": sender_email,
        },
        "to": [{"email": admin_email}],
        "subject": subject,
        "textContent": message,
    }

    try:
        response = httpx.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={
                "accept": "application/json",
                "api-key": api_key,
                "content-type": "application/json",
            },
            json=payload,
            timeout=20,
        )

        if response.status_code not in (200, 201, 202):
            print(
                f"ADMIN NOTIFICATION ERROR: "
                f"HTTP {response.status_code}: {response.text[:300]}"
            )
        else:
            print("ADMIN NOTIFICATION SENT SUCCESSFULLY.")

    except httpx.RequestError as exc:
        print(f"ADMIN NOTIFICATION CONNECTION ERROR: {type(exc).__name__}")


def create_otp(email: str, purpose: str) -> str:
    otp = f"{secrets.randbelow(1_000_000):06d}"

    OTP_RECORDS[(purpose, email)] = {
        "digest": otp_digest(otp),
        "exp": time.time() + 600,
        "tries": 0,
    }

    return otp


def verify_otp(email: str, purpose: str, supplied_otp: str) -> None:
    key = (purpose, email)
    record = OTP_RECORDS.get(key)

    if not record or time.time() > record["exp"]:
        OTP_RECORDS.pop(key, None)
        raise HTTPException(
            status_code=400,
            detail="This code has expired. Please request a new one.",
        )

    record["tries"] += 1

    if record["tries"] > 5:
        OTP_RECORDS.pop(key, None)
        raise HTTPException(
            status_code=429,
            detail="Too many incorrect attempts. Please request a new code.",
        )

    if not secrets.compare_digest(
        record["digest"],
        otp_digest(supplied_otp.strip()),
    ):
        raise HTTPException(
            status_code=400,
            detail="Incorrect verification code.",
        )

    OTP_RECORDS.pop(key, None)


def login_payload(user: User):
    token = jwt.encode({"uid": user.id}, SECRET, algorithm="HS256")

    return {
        "token": token,
        "name": user.name,
        "role": user.role,
        "language": user.language,
        "lang_code": user.lang_code,
    }


@router.get("/api/config")
def config():
    return {
        "google_client_id": GOOGLE_CLIENT_ID if google_ready() else "",
        "demo": DEMO_MODE,
    }


# ---------------------------------------------------------------------
# Registration: send OTP, then create the account after verification.
# ---------------------------------------------------------------------


@router.post("/api/register/send-otp")
def register_send_otp(r: RegisterStart, s: Session = Depends(db)):
    email = normalize_email(r.email)
    phone = r.phone.strip()

    if not valid_email(email):
        raise HTTPException(
            status_code=400,
            detail="Enter a valid email address.",
        )

    if not r.name.strip():
        raise HTTPException(
            status_code=400,
            detail="Name is required.",
        )

    if not re.fullmatch(r"[6-9][0-9]{9}", phone):
        raise HTTPException(
            status_code=400,
            detail="Enter a valid 10-digit Indian mobile number.",
        )

    if len(r.password) < 6:
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 6 characters.",
        )

    if r.role != "patient":
        raise HTTPException(
            status_code=403,
            detail="Only patients can register publicly. Contact the administrator for staff accounts.",
        )

    if s.query(User).filter_by(phone=phone).first():
        raise HTTPException(
            status_code=400,
            detail="Phone already registered.",
        )

    if s.query(User).filter_by(email=email).first():
        raise HTTPException(
            status_code=400,
            detail="Email already registered.",
        )

    if too_many_requests("register:" + email):
        raise HTTPException(
            status_code=429,
            detail="Too many OTP requests. Try again in an hour.",
        )

    otp = create_otp(email, "register")

    PENDING_REGISTRATIONS[email] = {
        "name": r.name.strip(),
        "phone": phone,
        "password": hp(r.password),
        "role": "patient",
        "language": r.language,
        "lang_code": r.lang_code,
        "caregiver": r.caregiver,
    }

    try:
        send_email_otp(email, otp, "account creation")
    except Exception:
        OTP_RECORDS.pop(("register", email), None)
        PENDING_REGISTRATIONS.pop(email, None)
        raise

    return {
        "ok": True,
        "message": "Verification code sent to your email.",
    }


@router.post("/api/register/verify-otp")
def register_verify_otp(r: RegisterVerify, s: Session = Depends(db)):
    email = normalize_email(r.email)

    verify_otp(email, "register", r.otp)

    pending = PENDING_REGISTRATIONS.get(email)

    if not pending:
        raise HTTPException(
            status_code=400,
            detail="Registration session expired. Please register again.",
        )
    if pending.get("role") != "patient":
        PENDING_REGISTRATIONS.pop(email, None)
        raise HTTPException(
            status_code=403,
            detail="Only patient accounts can be registered publicly.",
        )

    if s.query(User).filter_by(phone=pending["phone"]).first():
        PENDING_REGISTRATIONS.pop(email, None)
        raise HTTPException(
            status_code=400,
            detail="Phone already registered.",
        )

    if s.query(User).filter_by(email=email).first():
        PENDING_REGISTRATIONS.pop(email, None)
        raise HTTPException(
            status_code=400,
            detail="Email already registered.",
        )

    user = User(
        name=pending["name"],
        phone=pending["phone"],
        email=email,
        password=pending["password"],
        role=pending["role"],
        language=pending["language"],
        lang_code=pending["lang_code"],
        caregiver=pending["caregiver"],
    )

    try:
        s.add(user)
        s.commit()
    except Exception:
        s.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to create account. Please try again.",
        )

    PENDING_REGISTRATIONS.pop(email, None)

    return {
        "ok": True,
        "message": "Email verified and account created.",
    }


# ---------------------------------------------------------------------
# Login: support both email and phone.
# ---------------------------------------------------------------------


@router.post("/api/signin")
def signin(r: SignIn, s: Session = Depends(db)):
    identifier = r.identifier.strip()

    if "@" in identifier:
        email = normalize_email(identifier)
        user = (
            s.query(User)
            .filter_by(
                email=email,
                password=hp(r.password),
            )
            .first()
        )

        # Compatibility with older Google accounts.
        if not user:
            user = (
                s.query(User)
                .filter_by(
                    phone="google:" + email,
                    password=hp(r.password),
                )
                .first()
            )
    else:
        user = (
            s.query(User)
            .filter_by(
                phone=identifier,
                password=hp(r.password),
            )
            .first()
        )

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Wrong email/phone or password.",
        )

    # Block deactivated accounts.
    if not is_account_active(s, user.id):
        raise HTTPException(
            status_code=403,
            detail="Your account has been deactivated. Contact the administrator.",
        )

    return login_payload(user)


@router.post("/api/set-password")
def set_password(r: NewPw, u: User = Depends(me), s: Session = Depends(db)):
    if len(r.new_password) < 6:
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 6 characters.",
        )

    user = s.get(User, u.id)
    user.password = hp(r.new_password)
    s.commit()

    return {"ok": True}


# ---------------------------------------------------------------------
# Forgot password: send OTP only to an email associated with an account.
# ---------------------------------------------------------------------


@router.post("/api/password-reset/request")
def request_password_reset(
    r: PasswordResetHelp,
    s: Session = Depends(db),
    user: User = Depends(me),
):
    if user.role == "admin":
        raise HTTPException(
            status_code=400,
            detail="Admin accounts should use the existing password reset process.",
        )

    pending = (
        s.query(PasswordResetRequest)
        .filter_by(
            user_id=user.id,
            status="pending",
        )
        .first()
    )

    if pending:
        raise HTTPException(
            status_code=409,
            detail="You already have a pending password reset request.",
        )

    reset_request = PasswordResetRequest(
        user_id=user.id,
        message=r.message.strip()[:500],
        status="pending",
    )

    s.add(reset_request)
    s.commit()

    return {
        "message": "Your password reset request has been sent to the administrator."
    }


@router.post("/api/forgot")
def forgot(r: Forgot, s: Session = Depends(db)):
    email = normalize_email(r.identifier)

    if not valid_email(email):
        raise HTTPException(
            status_code=400,
            detail="Enter your registered email address.",
        )

    if too_many_requests("forgot:" + email):
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Try again in an hour.",
        )

    user = s.query(User).filter_by(email=email).first()

    # Compatibility with older Google accounts created before email storage.
    if not user:
        user = s.query(User).filter_by(phone="google:" + email).first()

    # Avoid revealing whether an email has an account.
    if not user:
        return {
            "ok": True,
            "message": "If an account exists, a code will be sent.",
        }

    otp = create_otp(email, "reset")

    try:
        send_email_otp(email, otp, "password reset")
    except Exception:
        OTP_RECORDS.pop(("reset", email), None)
        raise

    return {
        "ok": True,
        "message": "If an account exists, a code will be sent.",
    }


@router.post("/api/reset")
def reset(r: Reset, s: Session = Depends(db)):
    email = normalize_email(r.identifier)

    if not valid_email(email):
        raise HTTPException(
            status_code=400,
            detail="Enter your registered email address.",
        )

    if len(r.new_password) < 6:
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 6 characters.",
        )

    verify_otp(email, "reset", r.otp)

    user = s.query(User).filter_by(email=email).first()

    if not user:
        user = s.query(User).filter_by(phone="google:" + email).first()

    if not user:
        raise HTTPException(
            status_code=400,
            detail="Unable to reset this account.",
        )

    user.password = hp(r.new_password)
    s.commit()

    return {
        "ok": True,
        "message": "Password changed successfully.",
    }


# ---------------------------------------------------------------------
# Google sign-in.
# ---------------------------------------------------------------------


@router.post("/api/google")
def google(g: GoogleIn, s: Session = Depends(db)):
    if not google_ready():
        raise HTTPException(
            status_code=503,
            detail="Google sign-in is not set up yet.",
        )

    try:
        response = httpx.get(
            "https://oauth2.googleapis.com/tokeninfo",
            params={"id_token": g.credential},
            timeout=15,
        )
    except httpx.RequestError as exc:
        print(f"GOOGLE TOKEN CHECK ERROR: {type(exc).__name__}")
        raise HTTPException(
            status_code=502,
            detail="Google sign-in is temporarily unavailable.",
        ) from exc

    if response.status_code != 200:
        raise HTTPException(
            status_code=401,
            detail="Google sign-in failed. Please try again.",
        )

    data = response.json()
    email = normalize_email(data.get("email", ""))

    if (
        data.get("aud") != GOOGLE_CLIENT_ID
        or str(data.get("email_verified")).lower() != "true"
        or not valid_email(email)
    ):
        raise HTTPException(
            status_code=401,
            detail="Google sign-in could not be verified.",
        )

    google_phone = "google:" + email
    user = s.query(User).filter_by(phone=google_phone).first()

    if not user:
        role = "patient"

        user = User(
            name=data.get("name") or email.split("@")[0],
            phone=google_phone,
            email=email,
            password=hp(secrets.token_hex(16)),
            role=role,
            language=g.language,
            lang_code=g.lang_code,
        )
        s.add(user)
        s.commit()

    elif not user.email:
        user.email = email
        s.commit()

    # Block deactivated Google accounts.
    if not is_account_active(s, user.id):
        raise HTTPException(
            status_code=403,
            detail="Your account has been deactivated. Contact the administrator.",
        )

    return login_payload(user)


# ---------------------------------------------------------------------
# Admin-approved password reset using a secure, single-use link.
# ---------------------------------------------------------------------


class ApprovedResetComplete(BaseModel):
    token: str
    new_password: str


def approved_reset_token(reset):
    """Reconstruct the same signed token while it remains valid."""
    expiry = int(reset.expires_at.replace(tzinfo=dt.timezone.utc).timestamp())

    payload = {
        "sub": str(reset.user_id),
        "rid": reset.request_id,
        "uid": reset.user_id,
        "purpose": "approved_password_reset",
        "exp": expiry,
    }

    return jwt.encode(payload, SECRET, algorithm="HS256")


def create_approved_reset_record(s, reset_request):
    """Create a secure, 24-hour password reset record."""

    expires_at = dt.datetime.utcnow().replace(microsecond=0) + dt.timedelta(hours=24)

    reset = ApprovedPasswordReset(
        request_id=reset_request.id,
        user_id=reset_request.user_id,
        token_hash="0" * 64,
        expires_at=expires_at,
    )

    s.add(reset)
    s.flush()

    token = approved_reset_token(reset)
    reset.token_hash = hashlib.sha256(token.encode()).hexdigest()

    return reset


@router.get("/api/password-reset/my-requests")
def my_password_reset_requests(
    s: Session = Depends(db),
    user: User = Depends(me),
):
    if user.role == "admin":
        raise HTTPException(403, "Not allowed.")

    requests = (
        s.query(PasswordResetRequest)
        .filter_by(user_id=user.id)
        .order_by(PasswordResetRequest.created_at.desc())
        .all()
    )

    result = []

    for request in requests:
        item = {
            "id": request.id,
            "status": request.status,
            "message": request.message,
            "created_at": (
                request.created_at.isoformat() if request.created_at else None
            ),
            "reset_url": None,
        }

        if request.status == "approved":
            reset = (
                s.query(ApprovedPasswordReset)
                .filter_by(
                    request_id=request.id,
                    user_id=user.id,
                )
                .first()
            )

            if reset and not reset.used_at and reset.expires_at > dt.datetime.utcnow():
                token = approved_reset_token(reset)

                token_hash = hashlib.sha256(token.encode()).hexdigest()

                if token_hash == reset.token_hash:
                    item["reset_url"] = "/?approved_reset=" + token

        result.append(item)

    return result


@router.post("/api/password-reset/approved/complete")
def complete_approved_password_reset(
    r: ApprovedResetComplete,
    s: Session = Depends(db),
):
    if len(r.new_password) < 6:
        raise HTTPException(
            400,
            "Password must be at least 6 characters.",
        )

    try:
        payload = jwt.decode(
            r.token,
            SECRET,
            algorithms=["HS256"],
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            400,
            "This reset link is invalid or has expired.",
        )

    if payload.get("purpose") != "approved_password_reset":
        raise HTTPException(400, "Invalid reset link.")

    user_id = payload.get("uid")
    request_id = payload.get("rid")

    if not isinstance(user_id, int) or not isinstance(request_id, int):
        raise HTTPException(400, "Invalid reset link.")

    reset_request = s.get(PasswordResetRequest, request_id)

    if (
        not reset_request
        or reset_request.user_id != user_id
        or reset_request.status != "approved"
    ):
        raise HTTPException(
            400,
            "This password reset request is no longer valid.",
        )

    reset = (
        s.query(ApprovedPasswordReset)
        .filter_by(
            request_id=request_id,
            user_id=user_id,
        )
        .first()
    )

    if not reset or reset.used_at or reset.expires_at <= dt.datetime.utcnow():
        raise HTTPException(
            400,
            "This reset link has expired or has already been used.",
        )

    token_hash = hashlib.sha256(r.token.encode()).hexdigest()

    if token_hash != reset.token_hash:
        raise HTTPException(400, "Invalid reset link.")

    user = s.get(User, user_id)

    if not user:
        raise HTTPException(404, "User account not found.")

    user.password = hp(r.new_password)
    reset.used_at = dt.datetime.utcnow()
    reset_request.status = "completed"

    s.commit()

    return {
        "ok": True,
        "message": "Password changed successfully.",
        "status": "completed",
    }
