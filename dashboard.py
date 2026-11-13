"""Dashboard API for VaidyaVani: overview, patients, users, system.
Enable by adding these two lines at the very END of main.py (after the auth_extra lines):
    from dashboard import router as dash_router
    app.include_router(dash_router)
Needs the DoseLog model and the updated taken() in main.py (see the notes in chat).
"""
import os, json, datetime as dt
from collections import Counter, defaultdict
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session
from main import User, Prescription, Reminder, DoseLog, db, me, SessionLocal, OPENAI_KEY

router = APIRouter(prefix="/api/dash")
STAFF = ("admin", "worker", "doctor")
ROLES = ("patient", "worker", "doctor", "admin")


# ---------- access control ----------
def staff(u: User = Depends(me)):
    if not u or u.role not in STAFF: raise HTTPException(403, "Not allowed")
    return u

def admin(u: User = Depends(me)):
    if not u or u.role != "admin": raise HTTPException(403, "Admins only")
    return u


def bootstrap_admins():
    """Set ADMIN_PHONES=9876543210,google:you@gmail.com, register that account once, restart the server."""
    phones = [p.strip() for p in os.getenv("ADMIN_PHONES", "").split(",") if p.strip()]
    if not phones: return
    s = SessionLocal()
    try:
        for u in s.query(User).filter(User.phone.in_(phones)): u.role = "admin"
        s.commit()
    finally:
        s.close()
bootstrap_admins()


# ---------- helpers ----------
def dose_state(r, now, td):
    if r.taken_on == td: return "taken"
    try: h, m = map(int, r.time.split(":"))
    except Exception: return "upcoming"
    late = (now - now.replace(hour=h, minute=m, second=0, microsecond=0)).total_seconds() / 60
    return "missed" if late > 30 else "due" if late >= 0 else "upcoming"

def mask(p: str) -> str:
    if p.startswith("google:"): return "Google account"
    return "•••••" + p[-4:] if len(p) > 4 else p

def px_data(p):
    try: return json.loads(p.data)
    except Exception: return {}


# ---------- overview ----------
@router.get("/overview")
def overview(u: User = Depends(staff), s: Session = Depends(db)):
    now = dt.datetime.now(); td = now.date().isoformat()
    pts = s.query(User).filter_by(role="patient").all(); ids = {p.id for p in pts}
    rems = [r for r in s.query(Reminder).all() if r.user_id in ids]
    states = [(r.user_id, dose_state(r, now, td)) for r in rems]
    total = len(rems)
    taken = sum(1 for _, st in states if st == "taken")
    attention = len({uid for uid, st in states if st == "missed"})

    days = [now.date() - dt.timedelta(days=i) for i in range(6, -1, -1)]
    keys = [d.isoformat() for d in days]
    logs = Counter(l.day for l in s.query(DoseLog).filter(DoseLog.day.in_(keys)) if l.user_id in ids)
    pxs = s.query(Prescription).all()
    pc = Counter(p.created[:10] for p in pxs if p.created)

    conf, meds = Counter(), Counter()
    for p in pxs:
        d = px_data(p); conf[d.get("confidence", "unknown")] += 1
        for m in d.get("medicines") or []:
            if m.get("name"): meds[str(m["name"]).strip().title()] += 1

    return {
        "patients": len(pts),
        "staff": s.query(User).filter(User.role.in_(("worker", "doctor"))).count(),
        "prescriptions": len(pxs),
        "doses_today": total, "taken_today": taken,
        "adherence_today_pct": round(100 * taken / total) if total else 0,
        "attention": attention,
        "adherence_7d": [{"label": d.strftime("%a"), "pct": round(100 * logs.get(d.isoformat(), 0) / total) if total else 0}
                         for d in days],
        "prescriptions_7d": [{"label": d.strftime("%a"), "n": pc.get(d.isoformat(), 0)} for d in days],
        "by_language": dict(Counter(p.language for p in pts)),
        "top_medicines": meds.most_common(6),
        "confidence": dict(conf),
    }


# ---------- patients ----------
@router.get("/patients")
def patients(u: User = Depends(staff), s: Session = Depends(db)):
    now = dt.datetime.now(); td = now.date().isoformat()
    rems = defaultdict(list)
    for r in s.query(Reminder).all(): rems[r.user_id].append(r)
    last = {}
    for p in s.query(Prescription).order_by(Prescription.id.desc()):
        last.setdefault(p.user_id, (p.created or "")[:10])
    out = []
    for p in s.query(User).filter_by(role="patient").all():
        st = [dose_state(r, now, td) for r in rems[p.id]]
        miss = st.count("missed")
        out.append({"id": p.id, "name": p.name, "phone": p.phone if u.role == "admin" else mask(p.phone),
                    "language": p.language, "doses": len(st), "taken": st.count("taken"), "missed": miss,
                    "last_prescription": last.get(p.id, ""), "has_caregiver": bool(p.caregiver),
                    "attention": miss > 0})
    out.sort(key=lambda x: (-x["missed"], x["name"].lower()))
    return out


@router.get("/patients/{pid}")
def patient(pid: int, u: User = Depends(staff), s: Session = Depends(db)):
    p = s.get(User, pid)
    if not p or p.role != "patient": raise HTTPException(404, "Patient not found")
    now = dt.datetime.now(); td = now.date().isoformat()
    doses = [{"medicine": r.medicine, "time": r.time, "status": dose_state(r, now, td)}
             for r in s.query(Reminder).filter_by(user_id=pid).order_by(Reminder.time)]
    pxs = []
    for x in s.query(Prescription).filter_by(user_id=pid).order_by(Prescription.id.desc()).limit(5):
        d = px_data(x)
        pxs.append({"date": (x.created or "")[:10], "diagnosis": d.get("diagnosis", ""),
                    "confidence": d.get("confidence", ""),
                    "medicines": [{"name": m.get("name", ""), "dose": m.get("dose", ""), "days": m.get("days", "")}
                                  for m in d.get("medicines") or []]})
    print(f"[AUDIT] {u.role} {u.id} viewed patient {pid}")   # replace with a real audit table later
    return {"id": p.id, "name": p.name, "phone": p.phone, "language": p.language,
            "caregiver": p.caregiver, "doses": doses, "prescriptions": pxs}


# ---------- user management (admin) ----------
class RoleIn(BaseModel): role: str

@router.get("/users")
def users(u: User = Depends(admin), s: Session = Depends(db)):
    return [{"id": x.id, "name": x.name, "phone": x.phone, "role": x.role, "language": x.language}
            for x in s.query(User).order_by(User.id.desc())]

@router.post("/users/{uid}/role")
def set_role(uid: int, r: RoleIn, u: User = Depends(admin), s: Session = Depends(db)):
    if r.role not in ROLES: raise HTTPException(400, "Unknown role")
    if uid == u.id: raise HTTPException(400, "You cannot change your own role")
    x = s.get(User, uid)
    if not x: raise HTTPException(404, "User not found")
    x.role = r.role; s.commit()
    return {"ok": True}


# ---------- system status (admin) ----------
@router.get("/system")
def system(u: User = Depends(admin), s: Session = Depends(db)):
    try: s.execute(text("select 1")); db_ok = True
    except Exception: db_ok = False
    sms = bool(os.getenv("SMS_API_KEY")); demo = os.getenv("DEMO_MODE", "1") == "1"
    checks = [
        {"name": "Database", "ok": db_ok, "note": "SQLite file. Move to PostgreSQL before real use."},
        {"name": "AI prescription reader", "ok": bool(OPENAI_KEY), "note": "OPENAI_API_KEY is set" if OPENAI_KEY else "OPENAI_API_KEY is missing"},
        {"name": "SMS sending", "ok": sms, "note": "OTP and caregiver alerts will be sent" if sms else "Not set: OTP and caregiver alerts only print to the console"},
        {"name": "Demo mode off", "ok": not demo, "note": "OTP is hidden" if not demo else "OTP is shown on screen. Set DEMO_MODE=0 for real users"},
        {"name": "Secret key", "ok": os.getenv("SECRET_KEY", "dev-secret") != "dev-secret", "note": "Custom SECRET_KEY" if os.getenv("SECRET_KEY") else "Using the default key. Anyone can forge logins"},
        {"name": "Google sign-in", "ok": bool(os.getenv("GOOGLE_CLIENT_ID")), "note": "Client ID from environment" if os.getenv("GOOGLE_CLIENT_ID") else "Using the ID hard-coded in auth_extra.py"},
    ]
    return {"checks": checks, "users": s.query(User).count(), "prescriptions": s.query(Prescription).count(),
            "reminders": s.query(Reminder).count(), "server_time": dt.datetime.now().strftime("%d %b %Y %H:%M")}