
"""VaidyaVani - AI healthcare communication assistant (FastAPI backend)."""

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
    ForeignKey,
)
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
    password = Column(String)
    role = Column(String, default="patient")
    language = Column(String, default="Hindi")
    lang_code = Column(String, default="hi-IN")
    caregiver = Column(String, default="")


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


Base.metadata.create_all(engine)

app = FastAPI(title="VaidyaVani")


# ---------------------------------------------------------------------------
# Database and authentication helpers
# ---------------------------------------------------------------------------

def db():
    session = SessionLocal()

    try:
        yield session
    finally:
        session.close()


def hp(password):
    return hashlib.sha256(
        (password + SECRET).encode()
    ).hexdigest()


def me(
    authorization: str = Header(None),
    s: Session = Depends(db),
) -> User:

    try:
        if not authorization:
            raise ValueError("Missing authorization header")

        parts = authorization.split()

        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise ValueError("Invalid authorization header")

        uid = jwt.decode(
            parts[1],
            SECRET,
            algorithms=["HS256"],
        )["uid"]

        user = s.get(User, uid)

        if user is None:
            raise ValueError("User not found")

        return user

    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Please log in again",
        )


# ---------------------------------------------------------------------------
# Time helpers
# ---------------------------------------------------------------------------

TIME_RE = re.compile(
    r"^\s*([01]?\d|2[0-3])\s*:\s*([0-5]\d)\s*$"
)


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


class Ask(BaseModel):
    question: str
    prescription_id: int | None = None


class ReminderCreate(BaseModel):
    medicine: str
    time: str


# ---------------------------------------------------------------------------
# Authentication APIs
# ---------------------------------------------------------------------------

@app.post("/api/register")
def register(
    r: Reg,
    s: Session = Depends(db),
):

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

    user = s.query(User).filter_by(
        phone=r.phone,
        password=hp(r.password),
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Wrong phone or password",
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
            content.append({
                "type": "text",
                "text": part["text"],
            })

        else:
            mime_type, image_data = part["image"]

            content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:{mime_type};base64,{image_data}"
                },
            })

    messages = (
        [{"role": "system", "content": system}]
        if system else []
    )

    messages.append({
        "role": "user",
        "content": content,
    })

    body = {
        "model": OMODEL,
        "messages": messages,
    }

    if json_mode:
        body["response_format"] = {
            "type": "json_object"
        }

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
        if file.content_type in (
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

        cleaned_text = (
            response_text.strip()
            .strip("`")
            .removeprefix("json")
            .strip()
        )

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

                reminder_time = (
                    f"{parsed[0]:02d}:{parsed[1]:02d}"
                )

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
    # 1. Validate the question.
    if not q.question.strip():
        raise HTTPException(
            status_code=400,
            detail="Please enter a question",
        )

    # 2. Retrieve the patient's prescription.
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

    # 3. Search medical PDFs using both the question
    # and the prescription information.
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

    # 4. Stop only if BOTH prescription and medical
    # reference information are unavailable.
    if not prescription_context and not medical_context:
        return {
            "answer": (
                "Sorry, the available medical documents and prescription "
                "information do not contain enough information to answer "
                "this question. Please consult your doctor."
            ),
            "sources": [],
        }

    # 5. Strict medical instructions.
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

    # 6. Prepare the user's message.
    user_message = f"""
Patient's prescription:
{prescription_context if prescription_context else "No prescription available."}

Relevant medical reference information:
{medical_context if medical_context else "No relevant medical reference information was found."}

Patient's question:
{q.question}
"""

    # 7. Generate the AI answer.
    answer = gem(
        [{"text": user_message}],
        system=system_prompt,
    )

    # 8. Return the answer and references.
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
    reminders = (
        s.query(Reminder)
        .filter_by(user_id=u.id)
        .order_by(Reminder.time.asc())
        .all()
    )

    return [
        {
            "id": reminder.id,
            "medicine": reminder.medicine,
            "time": reminder.time,
            "taken_on": reminder.taken_on,
            "alerted_on": reminder.alerted_on,
        }
        for reminder in reminders
    ]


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

    existing_log = s.query(DoseLog).filter_by(
        reminder_id=reminder.id,
        day=today,
    ).first()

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

    return [
        f"{reminder.medicine} at {reminder.time}"
        for reminder in user_alerts
    ]


# ---------------------------------------------------------------------------
# Admin dashboard API
# ---------------------------------------------------------------------------

@app.get("/api/admin/stats")
def stats(
    u: User = Depends(me),
    s: Session = Depends(db),
):

    if u.role not in ("admin", "worker", "doctor"):
        raise HTTPException(
            status_code=403,
            detail="Not allowed",
        )

    prescriptions = s.query(Prescription).all()
    by_language = {}

    for prescription in prescriptions:
        language = prescription.language

        by_language[language] = (
            by_language.get(language, 0) + 1
        )

    today = dt.date.today().isoformat()
    all_reminders = s.query(Reminder).all()

    adherence = (
        round(
            100 * sum(
                reminder.taken_on == today
                for reminder in all_reminders
            ) / len(all_reminders)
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
    return FileResponse(
        "static/assetlinks.json",
        media_type="application/json",
    )


app.mount(
    "/static",
    StaticFiles(directory="static"),
    name="static",
)


# ---------------------------------------------------------------------------
# Additional routers
# ---------------------------------------------------------------------------

from auth_extra import router

app.include_router(router)

from dashboard import router as dash_router

app.include_router(dash_router)
