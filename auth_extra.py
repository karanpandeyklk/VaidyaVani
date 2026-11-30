"""Forgot-password (OTP) and Google sign-in for VaidyaVani.
Enable by adding these two lines at the very END of main.py:
    from auth_extra import router
    app.include_router(router)
"""
import os, time, secrets, jwt, httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from main import User, db, hp, SECRET, me

router = APIRouter()
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "202778718195-tlllnd0bmb6ruf4jcktvq2sple5ae31g.apps.googleusercontent.com")
DEMO_MODE = os.getenv("DEMO_MODE", "1") == "1"   # demo: show the OTP on screen. Set DEMO_MODE=0 in real use.
SMS_KEY = os.getenv("SMS_API_KEY", "")
OTPS = {}            # key -> {otp, exp, tries}  (in memory)
OTP_REQUESTS = {}    # key -> list of request timestamps (in memory)
google_ready = lambda: not GOOGLE_CLIENT_ID.startswith("PASTE")

def too_many_requests(key: str, limit: int = 3, window: int = 3600) -> bool:
    now = time.time()
    recent = [t for t in OTP_REQUESTS.get(key, []) if now - t < window]
    if len(recent) >= limit:
        OTP_REQUESTS[key] = recent
        return True
    recent.append(now)
    OTP_REQUESTS[key] = recent
    return False

def send_sms(phone: str, text: str):
    if not SMS_KEY or not phone.isdigit():
        print(f"[SMS not sent] to {phone}: {text}")   # fallback for local testing
        return
    # Example for Fast2SMS; check your provider's docs, as MSG91 and Twilio differ
    try:
        httpx.post("https://www.fast2sms.com/dev/bulkV2",
                   headers={"authorization": SMS_KEY},
                   json={"route": "q", "message": text, "numbers": phone}, timeout=15)
    except Exception as e:
        print(f"[SMS error] {e}")

class SignIn(BaseModel): identifier: str; password: str          # email or phone
class Forgot(BaseModel): identifier: str
class Reset(BaseModel): identifier: str; otp: str; new_password: str
class NewPw(BaseModel): new_password: str
class GoogleIn(BaseModel):
    credential: str; role: str = "patient"; language: str = "Hindi"; lang_code: str = "hi-IN"

def key_for(ident: str) -> str:
    ident = ident.strip()
    return "google:" + ident.lower() if "@" in ident else ident     # Google accounts are stored as google:<email>

def login_payload(u: User):
    tok = jwt.encode({"uid": u.id}, SECRET, algorithm="HS256")
    return {"token": tok, "name": u.name, "role": u.role, "language": u.language, "lang_code": u.lang_code}

@router.get("/api/config")
def config():
    return {"google_client_id": GOOGLE_CLIENT_ID if google_ready() else "", "demo": DEMO_MODE}

@router.post("/api/signin")
def signin(r: SignIn, s: Session = Depends(db)):
    key = key_for(r.identifier)
    u = s.query(User).filter_by(phone=key, password=hp(r.password)).first()
    if not u:
        hint = " If you signed up with Google and have not set a password yet, use Forgot password to create one." if "@" in r.identifier else ""
        raise HTTPException(401, "Wrong email/phone or password." + hint)
    return login_payload(u)

@router.post("/api/set-password")
def set_password(r: NewPw, u: User = Depends(me), s: Session = Depends(db)):
    if len(r.new_password) < 6: raise HTTPException(400, "Password must be at least 6 characters.")
    u = s.get(User, u.id); u.password = hp(r.new_password); s.commit()
    return {"ok": True}

@router.post("/api/forgot")
def forgot(r: Forgot, s: Session = Depends(db)):
    key = key_for(r.identifier)
    if too_many_requests(key):
        raise HTTPException(429, "Too many requests. Please try again in an hour.")
    u = s.query(User).filter_by(phone=key).first()
    if not u:
        if DEMO_MODE: raise HTTPException(404, "No account found with this email or phone number")
        return {"ok": True}                       # do not reveal whether the account exists
    otp = f"{secrets.randbelow(10**6):06d}"
    OTPS[key] = {"otp": otp, "exp": time.time() + 600, "tries": 0}
    send_sms(key, f"Your VaidyaVani code is {otp}. It is valid for 10 minutes.")
    return {"ok": True, "demo_otp": otp if DEMO_MODE else None}

@router.post("/api/reset")
def reset(r: Reset, s: Session = Depends(db)):
    key = key_for(r.identifier); e = OTPS.get(key)
    if not e or time.time() > e["exp"]:
        raise HTTPException(400, "This code has expired. Please request a new one.")
    e["tries"] += 1
    if e["tries"] > 5:
        OTPS.pop(key, None); raise HTTPException(429, "Too many wrong tries. Please request a new code.")
    if not secrets.compare_digest(e["otp"], r.otp.strip()):
        raise HTTPException(400, "That code is not correct.")
    if len(r.new_password) < 6:
        raise HTTPException(400, "Password must be at least 6 characters.")
    u = s.query(User).filter_by(phone=key).first()
    u.password = hp(r.new_password); s.commit(); OTPS.pop(key, None)
    return {"ok": True}

@router.post("/api/google")
def google(g: GoogleIn, s: Session = Depends(db)):
    if not google_ready(): raise HTTPException(503, "Google sign-in is not set up yet.")
    r = httpx.get("https://oauth2.googleapis.com/tokeninfo", params={"id_token": g.credential}, timeout=15)
    if r.status_code != 200: raise HTTPException(401, "Google sign-in failed. Please try again.")
    d = r.json()
    if d.get("aud") != GOOGLE_CLIENT_ID or str(d.get("email_verified")).lower() != "true":
        raise HTTPException(401, "Google sign-in could not be verified.")
    key = "google:" + d["email"].lower()          # stored in the phone column, so no database change is needed
    u = s.query(User).filter_by(phone=key).first()
    if not u:
        role = g.role if g.role in ("patient", "doctor", "worker") else "patient"
        u = User(name=d.get("name") or d["email"].split("@")[0], phone=key, password=hp(secrets.token_hex(16)),
                 role=role, language=g.language, lang_code=g.lang_code)
        s.add(u); s.commit()
    return login_payload(u)