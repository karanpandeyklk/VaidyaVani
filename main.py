"""VaidyaVani - AI healthcare communication assistant (FastAPI backend)."""
from dotenv import load_dotenv
load_dotenv(override=True)
import os, re, json, base64, hashlib, datetime as dt
import jwt, httpx
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, Header
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, Text, ForeignKey, Boolean
from sqlalchemy.orm import declarative_base, sessionmaker, Session

SECRET = os.getenv("SECRET_KEY", "dev-secret")
OPENAI_KEY = os.getenv("OPENAI_API_KEY", "")
OMODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
os.makedirs("data", exist_ok=True)
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///data/vaidyavani.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
engine = create_engine(DATABASE_URL, **({"connect_args": {"check_same_thread": False}} if DATABASE_URL.startswith("sqlite") else {}))
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    name = Column(String); phone = Column(String, unique=True)
    password = Column(String); role = Column(String, default="patient")  # patient|worker|admin
    language = Column(String, default="Hindi"); lang_code = Column(String, default="hi-IN")
    caregiver = Column(String, default="")

class Prescription(Base):
    __tablename__ = "prescriptions"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    language = Column(String); data = Column(Text)  # JSON from AI
    created = Column(String, default=lambda: dt.datetime.now().isoformat())

class Reminder(Base):
    __tablename__ = "reminders"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    medicine = Column(String); time = Column(String)  # "HH:MM"
    taken_on = Column(String, default="")             # date string when taken
    alerted_on = Column(String, default="")           # date caregiver alerted

class DoseLog(Base):
    __tablename__ = "dose_logs"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    reminder_id = Column(Integer)
    day = Column(String)   # YYYY-MM-DD
Base.metadata.create_all(engine)
app = FastAPI(title="VaidyaVani")

def db():
    s = SessionLocal()
    try: yield s
    finally: s.close()

def hp(p): return hashlib.sha256((p + SECRET).encode()).hexdigest()

# --- Time helpers -----------------------------------------------------------
# The AI can return values like "any" instead of a clock time. Only real HH:MM
# values (00:00 to 23:59) become reminders, and they are stored as zero-padded
# "HH:MM" so sorting by time works.
TIME_RE = re.compile(r"^\s*([01]?\d|2[0-3])\s*:\s*([0-5]\d)\s*$")

def parse_time(value):
    """Return (hour, minute) for a valid 'HH:MM' string, otherwise None."""
    if not isinstance(value, str):
        return None
    match = TIME_RE.match(value)
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))

def me(authorization: str = Header(None), s: Session = Depends(db)) -> User:
    try:
        uid = jwt.decode(authorization.split()[1], SECRET, algorithms=["HS256"])["uid"]
        return s.get(User, uid)
    except Exception:
        raise HTTPException(401, "Please log in again")

class Reg(BaseModel):
    name: str; phone: str; password: str
    language: str = "Hindi"; lang_code: str = "hi-IN"
    caregiver: str = ""; role: str = "patient"
class Login(BaseModel): phone: str; password: str
class Ask(BaseModel): question: str; prescription_id: int | None = None

@app.post("/api/register")
def register(r: Reg, s: Session = Depends(db)):
    if s.query(User).filter_by(phone=r.phone).first(): raise HTTPException(400, "Phone already registered")
    u = User(**r.model_dump(exclude={"password"}), password=hp(r.password)); s.add(u); s.commit()
    return {"ok": True}

@app.post("/api/login")
def login(r: Login, s: Session = Depends(db)):
    u = s.query(User).filter_by(phone=r.phone, password=hp(r.password)).first()
    if not u: raise HTTPException(401, "Wrong phone or password")
    tok = jwt.encode({"uid": u.id}, SECRET, algorithm="HS256")
    return {"token": tok, "name": u.name, "role": u.role, "language": u.language, "lang_code": u.lang_code}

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
    """parts: list of {"text":..} or {"image": (mime, base64)}"""
    content = []
    for p in parts:
        if "text" in p: content.append({"type": "text", "text": p["text"]})
        else: content.append({"type": "image_url", "image_url": {"url": f"data:{p['image'][0]};base64,{p['image'][1]}"}})
    msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": content}]
    body = {"model": OMODEL, "messages": msgs}
    if json_mode: body["response_format"] = {"type": "json_object"}
    r = httpx.post("https://api.openai.com/v1/chat/completions",
                   headers={"Authorization": f"Bearer {OPENAI_KEY}"}, json=body, timeout=90)
    if r.status_code != 200:
        raise HTTPException(502, f"OpenAI error {r.status_code}: {r.text[:300]}")
    return r.json()["choices"][0]["message"]["content"]

@app.post("/api/prescriptions")
async def upload(file: UploadFile = File(...), u: User = Depends(me), s: Session = Depends(db)):
    raw = await file.read()
    img = base64.standard_b64encode(raw).decode()
    mt = file.content_type if file.content_type in ("image/jpeg", "image/png", "image/webp") else "image/jpeg"
    try:
        txt = gem([{"image": (mt, img)},
                   {"text": PROMPT.replace("LANG", u.language)}], json_mode=True)
        txt = txt.strip().strip("`").removeprefix("json").strip()
        data = json.loads(txt)
    except Exception as e:
        raise HTTPException(502, f"AI could not read this image: {e}")
    p = Prescription(user_id=u.id, language=u.language, data=json.dumps(data, ensure_ascii=False))
    s.add(p)
    if data.get("readable", True):
        for m in data.get("medicines") or []:
            name = m.get("name") or "Medicine"
            for t in m.get("times") or []:
                parsed = parse_time(t)
                if parsed is None:
                    continue  # skip values like "any" or "as needed"
                s.add(Reminder(user_id=u.id, medicine=name, time=f"{parsed[0]:02d}:{parsed[1]:02d}"))
    s.commit()
    return {"id": p.id, **data}

@app.post("/api/ask")
def ask(q: Ask, u: User = Depends(me), s: Session = Depends(db)):
    ctx = ""
    p = s.get(Prescription, q.prescription_id) if q.prescription_id else \
        s.query(Prescription).filter_by(user_id=u.id).order_by(Prescription.id.desc()).first()
    if p: ctx = f"Patient's prescription data: {p.data}"
    sys = (f"You are VaidyaVani, a health guide for rural India. Answer in {u.language}, in at most 3 simple "
           "sentences. Use the prescription data if relevant. Never diagnose or change doses. For danger signs "
           "(chest pain, heavy bleeding, breathlessness, unconsciousness) tell them to call 108 now. "
           "Always end by telling them to confirm with their doctor.")
    answer = gem([{"text": f"{ctx}\n\nQuestion: {q.question}"}], system=sys)
    return {"answer": answer}

@app.get("/api/reminders")
def reminders(u: User = Depends(me), s: Session = Depends(db)):
    now = dt.datetime.now(); today = now.date().isoformat(); out = []
    for r in s.query(Reminder).filter_by(user_id=u.id).order_by(Reminder.time).all():
        parsed = parse_time(r.time)
        if parsed is None:
            continue  # old bad rows (for example time = "any") are ignored instead of crashing
        h, m = parsed
        late = (now - now.replace(hour=h, minute=m, second=0)).total_seconds() / 60
        status = "taken" if r.taken_on == today else "missed" if late > 30 else "due" if late >= 0 else "upcoming"
        if status == "missed" and r.alerted_on != today:  # caregiver alert (SMS hook goes here)
            r.alerted_on = today; s.commit()
            print(f"[ALERT] SMS to {u.caregiver}: {u.name} missed {r.medicine} at {r.time}")
        out.append({"id": r.id, "medicine": r.medicine, "time": r.time, "status": status})
    return out

@app.post("/api/reminders/{rid}/taken")
def taken(rid: int, u: User = Depends(me), s: Session = Depends(db)):
    r = s.get(Reminder, rid)
    if r and r.user_id == u.id:
        today = dt.date.today().isoformat()
        r.taken_on = today
        if not s.query(DoseLog).filter_by(reminder_id=r.id, day=today).first():
            s.add(DoseLog(user_id=u.id, reminder_id=r.id, day=today))
        s.commit()
    return {"ok": True}
@app.get("/api/alerts")
def alerts(u: User = Depends(me), s: Session = Depends(db)):
    today = dt.date.today().isoformat()
    return [f"{r.medicine} at {r.time}" for r in s.query(Reminder).filter_by(user_id=u.id, alerted_on=today)]

@app.get("/api/admin/stats")
def stats(u: User = Depends(me), s: Session = Depends(db)):
    if u.role not in ("admin", "worker", "doctor"): raise HTTPException(403, "Not allowed")
    by_lang = {}
    for p in s.query(Prescription).all(): by_lang[p.language] = by_lang.get(p.language, 0) + 1
    today = dt.date.today().isoformat(); rs = s.query(Reminder).all()
    adh = round(100 * sum(r.taken_on == today for r in rs) / len(rs)) if rs else 0
    return {"patients": s.query(User).filter_by(role="patient").count(),
            "prescriptions": sum(by_lang.values()), "by_language": by_lang, "adherence_today_pct": adh}

@app.get("/")
def index(): return FileResponse("static/index.html")
@app.get("/sw.js")
def sw(): return FileResponse("static/sw.js", media_type="application/javascript")
@app.get("/.well-known/assetlinks.json")
def assetlinks():
    return FileResponse("static/assetlinks.json", media_type="application/json")
app.mount("/static", StaticFiles(directory="static"), name="static")
from auth_extra import router
app.include_router(router)
from dashboard import router as dash_router
app.include_router(dash_router)