"""VaidyaVani - AI healthcare communication assistant (FastAPI backend)."""

from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import os
from dotenv import load_dotenv

# Load environment variables before importing modules that read them.
load_dotenv(override=True)

import re
import json
import base64
import hashlib
import datetime as dt

import jwt
import httpx

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Header,
)

from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from pydantic import BaseModel

from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Text,
    Date,
    DateTime,
    Boolean,
    ForeignKey,
    inspect,
    text,
)

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import declarative_base, sessionmaker, Session

from rag.rag_service import get_relevant_context

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SECRET = os.getenv("SECRET_KEY", "dev-secret")
OPENAI_KEY = os.getenv("OPENAI_API_KEY", "")
OMODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

os.makedirs("data", exist_ok=True)

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///data/vaidyavani.db",
)

if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgres://",
        "postgresql://",
        1,
    )

engine = create_engine(
    DATABASE_URL,
    **(
        {"connect_args": {"check_same_thread": False}}
        if DATABASE_URL.startswith("sqlite")
        else {}
    ),
)

SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


# ---------------------------------------------------------------------------
# Database models
# ---------------------------------------------------------------------------


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    phone = Column(String, unique=True)
    email = Column(String, unique=True, nullable=True)
    password = Column(String)
    role = Column(String, default="patient")
    language = Column(String, default="Hindi")
    lang_code = Column(String, default="hi-IN")
    caregiver = Column(String, default="")

    # Patient profile details
    date_of_birth = Column(Date, nullable=True)
    sex = Column(String(20), nullable=True)
    address = Column(Text, nullable=True)
    blood_group = Column(String(5), nullable=True)


class Prescription(Base):
    __tablename__ = "prescriptions"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    language = Column(String)
    data = Column(Text)
    created = Column(
        String,
        default=lambda: dt.datetime.now().isoformat(),
    )


class Reminder(Base):
    __tablename__ = "reminders"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    medicine = Column(String)
    time = Column(String)
    taken_on = Column(String, default="")
    alerted_on = Column(String, default="")


class DoseLog(Base):
    __tablename__ = "dose_logs"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    reminder_id = Column(Integer)
    day = Column(String)


class PatientAssignment(Base):
    __tablename__ = "patient_assignments"

    id = Column(Integer, primary_key=True)

    patient_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)

    worker_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    assigned_by = Column(Integer, ForeignKey("users.id"), nullable=False)

    assigned_at = Column(String, default=lambda: dt.datetime.now().isoformat())


class DoctorAssignment(Base):
    __tablename__ = "doctor_assignments"

    id = Column(Integer, primary_key=True)

    patient_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)

    doctor_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    assigned_by = Column(Integer, ForeignKey("users.id"), nullable=False)

    assigned_at = Column(String, default=lambda: dt.datetime.now().isoformat())


class AccountStatus(Base):
    __tablename__ = "account_status"

    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    is_active = Column(Boolean, default=True, nullable=False)
    updated_at = Column(
        DateTime, default=dt.datetime.utcnow, onupdate=dt.datetime.utcnow
    )
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)


class PasswordResetRequest(Base):
    __tablename__ = "password_reset_requests"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    message = Column(Text, nullable=True)
    status = Column(String, default="pending", nullable=False)
    created_at = Column(DateTime, default=dt.datetime.utcnow)
    reviewed_at = Column(DateTime, nullable=True)
    reviewed_by = Column(Integer, ForeignKey("users.id"), nullable=True)


class ApprovedPasswordReset(Base):
    __tablename__ = "approved_password_resets"

    id = Column(Integer, primary_key=True)

    request_id = Column(
        Integer, ForeignKey("password_reset_requests.id"), unique=True, nullable=False
    )

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    token_hash = Column(String(64), nullable=False)

    expires_at = Column(DateTime, nullable=False)

    used_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=dt.datetime.utcnow)


class SupportRequest(Base):
    __tablename__ = "support_requests"

    id = Column(Integer, primary_key=True)
    name = Column(String(150), nullable=False)
    phone = Column(String(15), nullable=False)
    gender = Column(String(30), nullable=False)
    category = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    status = Column(String(30), default="Pending")
    created_at = Column(String, default=lambda: dt.datetime.now().isoformat())


# Create tables that do not already exist.
Base.metadata.create_all(engine)


# ---------------------------------------------------------------------------
# Database schema compatibility
# ---------------------------------------------------------------------------


def ensure_profile_columns():
    """
    Add missing patient profile columns to existing SQLite/PostgreSQL
    users tables without removing existing data.
    """

    inspector = inspect(engine)

    if not inspector.has_table("users"):
        return

    existing_columns = {column["name"] for column in inspector.get_columns("users")}

    required_columns = {
        "date_of_birth": "DATE",
        "sex": "VARCHAR(20)",
        "address": "TEXT",
        "blood_group": "VARCHAR(5)",
        "email": "VARCHAR(255)",
    }

    with engine.begin() as connection:

        for column_name, column_type in required_columns.items():

            if column_name not in existing_columns:

                connection.execute(
                    text(
                        f"ALTER TABLE users " f"ADD COLUMN {column_name} {column_type}"
                    )
                )


ensure_profile_columns()

app = FastAPI(title="VaidyaVani")
bearer_scheme = HTTPBearer(auto_error=False)

# ---------------------------------------------------------------------------
# Database and authentication helpers
# ---------------------------------------------------------------------------


def db():
    session = SessionLocal()

    try:
        yield session
    finally:
        session.close()


def is_account_active(s: Session, user_id: int) -> bool:
    status = s.get(AccountStatus, user_id)
    return status is None or status.is_active


def hp(password):
    return hashlib.sha256((password + SECRET).encode()).hexdigest()


def me(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    s: Session = Depends(db),
) -> User:
    try:
        if not credentials:
            raise ValueError("Missing authorization header")

        token = credentials.credentials

        uid = jwt.decode(token, SECRET, algorithms=["HS256"])["uid"]

        user = s.get(User, uid)

        if user is None:
            raise ValueError("User not found")

        if not is_account_active(s, user.id):
            raise ValueError("Account is deactivated")

        return user

    except Exception as e:
        print("AUTHENTICATION ERROR:", repr(e))
        raise HTTPException(status_code=401, detail="Please log in again")


# ---------------------------------------------------------------------------
# Time helpers
# ---------------------------------------------------------------------------

TIME_RE = re.compile(r"^\s*([01]?\d|2[0-3])\s*:\s*([0-5]\d)\s*$")


def parse_time(value):
    """Return hour and minute for a valid HH:MM string."""

    if not isinstance(value, str):
        return None

    match = TIME_RE.match(value)

    if not match:
        return None

    return int(match.group(1)), int(match.group(2))


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------


class Reg(BaseModel):
    name: str
    phone: str
    password: str
    language: str = "Hindi"
    lang_code: str = "hi-IN"
    caregiver: str = ""
    role: str = "patient"


class Login(BaseModel):
    phone: str
    password: str


class ProfileUpdate(BaseModel):
    name: str | None = None
    phone: str | None = None
    date_of_birth: dt.date | None = None
    sex: str | None = None
    address: str | None = None
    blood_group: str | None = None


class Ask(BaseModel):
    question: str
    prescription_id: int | None = None


class ReminderCreate(BaseModel):
    medicine: str
    time: str


class HelpRequestIn(BaseModel):
    name: str
    phone: str
    gender: str
    category: str
    description: str


# ---------------------------------------------------------------------------
# Authentication APIs
# ---------------------------------------------------------------------------


@app.post("/api/support")
def create_support_request(
    r: HelpRequestIn,
    s: Session = Depends(db),
):
    name = r.name.strip()
    phone = r.phone.strip()
    description = r.description.strip()

    if not name or not description:
        raise HTTPException(400, "Please fill all required fields")

    if not re.fullmatch(r"[6-9][0-9]{9}", phone):
        raise HTTPException(400, "Enter a valid 10-digit mobile number")

    if r.gender not in ("Male", "Female", "Other", "Prefer not to say"):
        raise HTTPException(400, "Invalid gender")

    if r.category not in ("Login Issue", "Account Creation", "OTP Issue", "Other"):
        raise HTTPException(400, "Invalid issue category")

    request = SupportRequest(
        name=name,
        phone=phone,
        gender=r.gender,
        category=r.category,
        description=description,
        status="Pending",
    )

    s.add(request)
    s.commit()
    s.refresh(request)

    return {"ok": True, "message": "Support request submitted successfully"}


@app.post("/api/register")
def register(
    r: Reg,
    s: Session = Depends(db),
):
    raise HTTPException(
        status_code=403,
        detail="Email verification required. Please register using email OTP.",
    )

    if r.role not in ("patient", "doctor", "worker"):
        raise HTTPException(
            status_code=403,
            detail="Invalid registration role",
        )

    if s.query(User).filter_by(phone=r.phone).first():
        raise HTTPException(
            status_code=400,
            detail="Phone already registered",
        )

    user_data = r.model_dump(exclude={"password"})

    user = User(
        **user_data,
        password=hp(r.password),
    )

    s.add(user)
    s.commit()

    return {"ok": True}


@app.post("/api/login")
def login(
    r: Login,
    s: Session = Depends(db),
):

    user = (
        s.query(User)
        .filter_by(
            phone=r.phone,
            password=hp(r.password),
        )
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Wrong phone or password",
        )
    if not is_account_active(s, user.id):
        raise HTTPException(
            status_code=403,
            detail="Your account has been deactivated. Contact the administrator.",
        )
    token = jwt.encode(
        {"uid": user.id},
        SECRET,
        algorithm="HS256",
    )

    return {
        "token": token,
        "name": user.name,
        "role": user.role,
        "language": user.language,
        "lang_code": user.lang_code,
    }


# ---------------------------------------------------------------------------
# Patient Profile APIs
# ---------------------------------------------------------------------------


@app.get("/api/profile")
def get_profile(
    u: User = Depends(me),
):

    return {
        "id": u.id,
        "name": u.name,
        "phone": u.phone,
        "role": u.role,
        "language": u.language,
        "lang_code": u.lang_code,
        "caregiver": u.caregiver,
        "date_of_birth": (u.date_of_birth.isoformat() if u.date_of_birth else None),
        "sex": u.sex,
        "address": u.address,
        "blood_group": u.blood_group,
    }


@app.put("/api/profile")
def update_profile(
    r: ProfileUpdate,
    u: User = Depends(me),
    s: Session = Depends(db),
):

    updates = r.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No profile details provided",
        )

    # Validate name.
    if "name" in updates:

        if updates["name"] is None or not updates["name"].strip():
            raise HTTPException(
                status_code=400,
                detail="Name cannot be empty",
            )

        u.name = updates["name"].strip()

    # Validate phone.
    if "phone" in updates:

        if updates["phone"] is None or not updates["phone"].strip():
            raise HTTPException(
                status_code=400,
                detail="Phone number cannot be empty",
            )

        new_phone = updates["phone"].strip()

        existing_user = (
            s.query(User)
            .filter(
                User.phone == new_phone,
                User.id != u.id,
            )
            .first()
        )

        if existing_user:
            raise HTTPException(
                status_code=400,
                detail="Phone number already registered",
            )

        u.phone = new_phone

    # Validate date of birth.
    if "date_of_birth" in updates:

        dob = updates["date_of_birth"]

        if dob is not None and dob > dt.date.today():
            raise HTTPException(
                status_code=400,
                detail="Date of birth cannot be in the future",
            )

        u.date_of_birth = dob

    # Validate sex.
    if "sex" in updates:

        sex = updates["sex"]

        if sex is not None:

            sex = sex.strip().title()

            allowed_sex = (
                "Male",
                "Female",
                "Other",
            )

            if sex not in allowed_sex:
                raise HTTPException(
                    status_code=400,
                    detail="Sex must be Male, Female or Other",
                )

        u.sex = sex

    # Validate address.
    if "address" in updates:

        address = updates["address"]

        if address is not None:
            address = address.strip()

            if len(address) > 1000:
                raise HTTPException(
                    status_code=400,
                    detail="Address is too long",
                )

        u.address = address

    # Validate blood group.
    if "blood_group" in updates:

        blood_group = updates["blood_group"]

        if blood_group is not None:

            blood_group = blood_group.strip().upper()

            allowed_groups = (
                "A+",
                "A-",
                "B+",
                "B-",
                "AB+",
                "AB-",
                "O+",
                "O-",
            )

            if blood_group not in allowed_groups:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid blood group",
                )

        u.blood_group = blood_group

    try:

        s.commit()
        s.refresh(u)

    except IntegrityError:

        s.rollback()

        raise HTTPException(
            status_code=400,
            detail="Phone number already registered",
        )

    return {
        "ok": True,
        "message": "Profile updated successfully",
        "profile": {
            "id": u.id,
            "name": u.name,
            "phone": u.phone,
            "date_of_birth": (u.date_of_birth.isoformat() if u.date_of_birth else None),
            "sex": u.sex,
            "address": u.address,
            "blood_group": u.blood_group,
        },
    }


# ---------------------------------------------------------------------------
# Prescription reading
# ---------------------------------------------------------------------------

PROMPT = """You are a medical-communication assistant for rural Indian patients.
Read this prescription image and reply with ONLY JSON (no markdown):
{"readable": true/false, "confidence": "high|medium|low", "diagnosis": "...",
 "medicines": [{"name": "...", "dose": "...", "times": ["08:00","20:00"], "with_food": "after|before|any",
   "days": 5, "simple_explanation": "<one plain sentence in LANG>"}],
 "extra_instructions": "<in LANG>", "summary": "<3-4 simple sentences in LANG, spoken style, for a person with low health literacy>",
 "warnings": ["<in LANG>"]}
Rules: never invent medicines not visible; if unclear set confidence low and readable false;
convert timings (morning/night/BD/TDS) to 24h times in HH:MM format (for example "08:00"); every entry in "times"
must be a clock time, never words like "any" or "as needed"; write all explanations in LANG using simple words."""


def gem(parts, system=None, json_mode=False):
    """Send text/image content to the configured OpenAI chat model."""

    if not OPENAI_KEY:
        raise HTTPException(
            status_code=500,
            detail="OPENAI_API_KEY is missing from the environment",
        )

    content = []

    for part in parts:

        if "text" in part:
            content.append(
                {
                    "type": "text",
                    "text": part["text"],
                }
            )

        else:
            mime_type, image_data = part["image"]

            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime_type};base64,{image_data}"},
                }
            )

    messages = [{"role": "system", "content": system}] if system else []

    messages.append(
        {
            "role": "user",
            "content": content,
        }
    )

    body = {
        "model": OMODEL,
        "messages": messages,
    }

    if json_mode:
        body["response_format"] = {"type": "json_object"}

    try:

        response = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENAI_KEY}",
                "Content-Type": "application/json",
            },
            json=body,
            timeout=90,
        )

        response.raise_for_status()

        return response.json()["choices"][0]["message"]["content"]

    except httpx.HTTPStatusError as exc:

        detail = exc.response.text[:300]

        raise HTTPException(
            status_code=502,
            detail=f"OpenAI error: {detail}",
        )

    except httpx.RequestError:

        raise HTTPException(
            status_code=502,
            detail="Could not connect to the OpenAI service",
        )


@app.post("/api/prescriptions")
async def upload(
    file: UploadFile = File(...),
    u: User = Depends(me),
    s: Session = Depends(db),
):

    raw = await file.read()

    if not raw:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty",
        )

    image_data = base64.standard_b64encode(raw).decode()

    mime_type = (
        file.content_type
        if file.content_type
        in (
            "image/jpeg",
            "image/png",
            "image/webp",
        )
        else "image/jpeg"
    )

    try:

        response_text = gem(
            [
                {"image": (mime_type, image_data)},
                {"text": PROMPT.replace("LANG", u.language)},
            ],
            json_mode=True,
        )

        cleaned_text = response_text.strip().strip("`").removeprefix("json").strip()

        data = json.loads(cleaned_text)

    except (json.JSONDecodeError, ValueError) as exc:

        raise HTTPException(
            status_code=502,
            detail=f"AI could not read this prescription: {exc}",
        )

    prescription = Prescription(
        user_id=u.id,
        language=u.language,
        data=json.dumps(data, ensure_ascii=False),
    )

    s.add(prescription)

    if data.get("readable", True):

        for medicine in data.get("medicines") or []:

            medicine_name = medicine.get("name") or "Medicine"

            for time_value in medicine.get("times") or []:

                parsed = parse_time(time_value)

                if parsed is None:
                    continue

                reminder_time = f"{parsed[0]:02d}:{parsed[1]:02d}"

                s.add(
                    Reminder(
                        user_id=u.id,
                        medicine=medicine_name,
                        time=reminder_time,
                    )
                )

    s.commit()

    return {
        "id": prescription.id,
        **data,
    }


# ---------------------------------------------------------------------------
# RAG-powered AI question answering API
# ---------------------------------------------------------------------------


@app.post("/api/ask")
def ask(
    q: Ask,
    u: User = Depends(me),
    s: Session = Depends(db),
):

    if not q.question.strip():
        raise HTTPException(
            status_code=400,
            detail="Please enter a question",
        )

    prescription_context = ""

    if q.prescription_id is not None:

        prescription = s.get(
            Prescription,
            q.prescription_id,
        )

        if prescription is None or prescription.user_id != u.id:
            raise HTTPException(
                status_code=404,
                detail="Prescription not found",
            )

    else:

        prescription = (
            s.query(Prescription)
            .filter_by(user_id=u.id)
            .order_by(Prescription.id.desc())
            .first()
        )

    if prescription:
        prescription_context = str(prescription.data)

    retrieval_query = q.question

    if prescription_context:
        retrieval_query += "\nPrescription information: "
        retrieval_query += prescription_context

    try:

        medical_context, sources = get_relevant_context(
            retrieval_query,
            top_k=3,
        )

    except Exception:

        raise HTTPException(
            status_code=503,
            detail=(
                "Medical knowledge search is temporarily unavailable. "
                "Please try again."
            ),
        )

    if not prescription_context and not medical_context:

        return {
            "answer": (
                "Sorry, the available medical documents and prescription "
                "information do not contain enough information to answer "
                "this question. Please consult your doctor."
            ),
            "sources": [],
        }

    system_prompt = (
        f"You are VaidyaVani, a medical information assistant "
        f"for rural India. Answer in {u.language} using simple "
        "language and at most 4 short sentences. "
        "STRICT SOURCE RULES: "
        "Use only the supplied prescription and medical reference "
        "information. Never invent medicine names, doses, symptoms, "
        "treatments, or medical facts. "
        "The prescription tells you what medicines were recorded. "
        "It does not automatically tell you what each medicine is for. "
        "Explain a medicine's purpose only when the medical reference "
        "information supports that explanation. "
        "If prescription information is available but medical references "
        "do not explain a medicine, clearly say that its purpose cannot "
        "be confirmed from the available documents. Ask the patient to "
        "confirm with their doctor or pharmacist. "
        "If no prescription is available, do not pretend that one "
        "was uploaded. "
        "Never diagnose a patient or change medicine doses. "
        "When the patient asks for exact prescription details, "
        "report only the information explicitly present in the prescription. "
        "Do not add general medication advice, standard dosage schedules, "
        "course-completion instructions, or inferred timings. "
        "Never fill in missing dosage information. "
        "If any detail is unclear or missing, explicitly say it is not "
        "clearly available in the uploaded prescription. "
        "For emergency warning signs such as heavy bleeding, "
        "breathlessness, or unconsciousness, advise immediate emergency "
        "medical help and calling 108 in India. "
        "Always advise patients to confirm medical decisions "
        "with their doctor."
    )

    user_message = f"""
Patient's prescription:
{prescription_context if prescription_context else "No prescription available."}

Relevant medical reference information:
{medical_context if medical_context else "No relevant medical reference information was found."}

Patient's question:
{q.question}
"""

    answer = gem(
        [{"text": user_message}],
        system=system_prompt,
    )

    return {
        "answer": answer,
        "sources": sources,
    }


# ---------------------------------------------------------------------------
# Reminder APIs
# ---------------------------------------------------------------------------


@app.get("/api/reminders")
def get_reminders(
    u: User = Depends(me),
    s: Session = Depends(db),
):
    # Always calculate reminder times using Indian Standard Time.
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
    now = dt.datetime.now(ist)

    today = now.date().isoformat()
    current_minutes = now.hour * 60 + now.minute

    reminders = (
        s.query(Reminder).filter_by(user_id=u.id).order_by(Reminder.time.asc()).all()
    )

    result = []

    for reminder in reminders:
        parsed = parse_time(reminder.time)

        if reminder.taken_on == today:
            status = "taken"

        elif parsed is None:
            status = "upcoming"

        else:
            scheduled_minutes = parsed[0] * 60 + parsed[1]
            minutes_passed = current_minutes - scheduled_minutes

            if minutes_passed < 0:
                status = "upcoming"
            elif minutes_passed <= 60:
                status = "due"
            else:
                status = "missed"

        result.append(
            {
                "id": reminder.id,
                "medicine": reminder.medicine,
                "time": reminder.time,
                "taken_on": reminder.taken_on,
                "alerted_on": reminder.alerted_on,
                "status": status,
            }
        )

    return result


@app.post("/api/reminders")
def create_reminder(
    r: ReminderCreate,
    u: User = Depends(me),
    s: Session = Depends(db),
):

    if not r.medicine.strip():
        raise HTTPException(
            status_code=400,
            detail="Medicine name is required",
        )

    parsed = parse_time(r.time)

    if parsed is None:
        raise HTTPException(
            status_code=400,
            detail="Invalid time. Use HH:MM format.",
        )

    reminder = Reminder(
        user_id=u.id,
        medicine=r.medicine.strip(),
        time=f"{parsed[0]:02d}:{parsed[1]:02d}",
    )

    s.add(reminder)
    s.commit()
    s.refresh(reminder)

    return {
        "ok": True,
        "id": reminder.id,
        "medicine": reminder.medicine,
        "time": reminder.time,
        "taken_on": reminder.taken_on,
    }


@app.post("/api/reminders/{rid}/taken")
def taken(
    rid: int,
    u: User = Depends(me),
    s: Session = Depends(db),
):

    reminder = s.get(Reminder, rid)

    if reminder is None or reminder.user_id != u.id:
        raise HTTPException(
            status_code=404,
            detail="Reminder not found",
        )

    today = dt.date.today().isoformat()
    reminder.taken_on = today

    existing_log = (
        s.query(DoseLog)
        .filter_by(
            reminder_id=reminder.id,
            day=today,
        )
        .first()
    )

    if not existing_log:

        s.add(
            DoseLog(
                user_id=u.id,
                reminder_id=reminder.id,
                day=today,
            )
        )

    s.commit()

    return {"ok": True}


# ---------------------------------------------------------------------------
# Alerts API
# ---------------------------------------------------------------------------


@app.get("/api/alerts")
def alerts(
    u: User = Depends(me),
    s: Session = Depends(db),
):

    today = dt.date.today().isoformat()

    user_alerts = (
        s.query(Reminder)
        .filter_by(
            user_id=u.id,
            alerted_on=today,
        )
        .all()
    )

    return [f"{reminder.medicine} at {reminder.time}" for reminder in user_alerts]


# ---------------------------------------------------------------------------
# Admin dashboard API
# ---------------------------------------------------------------------------


@app.get("/api/admin/stats")
def stats(
    u: User = Depends(me),
    s: Session = Depends(db),
):

    if u.role not in ("admin", "worker"):
        raise HTTPException(
            status_code=403,
            detail="Not allowed",
        )

    prescriptions = s.query(Prescription).all()
    by_language = {}

    for prescription in prescriptions:

        language = prescription.language

        by_language[language] = by_language.get(language, 0) + 1

    today = dt.date.today().isoformat()
    all_reminders = s.query(Reminder).all()

    adherence = (
        round(
            100
            * sum(reminder.taken_on == today for reminder in all_reminders)
            / len(all_reminders)
        )
        if all_reminders
        else 0
    )

    return {
        "patients": s.query(User).filter_by(role="patient").count(),
        "prescriptions": sum(by_language.values()),
        "by_language": by_language,
        "adherence_today_pct": adherence,
    }


# ---------------------------------------------------------------------------
# Frontend and static files
# ---------------------------------------------------------------------------


@app.get("/")
def index():
    return FileResponse("static/index.html")


@app.get("/sw.js")
def sw():
    return FileResponse(
        "static/sw.js",
        media_type="application/javascript",
    )


@app.get("/.well-known/assetlinks.json")
def assetlinks():
    return FileResponse("static/assetlinks.json")


app.mount(
    "/static",
    StaticFiles(directory="static"),
    name="static",
)


# ---------------------------------------------------------------------------
# Additional routers
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Additional routers
# ---------------------------------------------------------------------------

from auth_extra import router as auth_router

app.include_router(auth_router)

from dashboard import router as dash_router

app.include_router(dash_router)
