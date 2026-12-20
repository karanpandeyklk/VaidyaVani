"""Dashboard API for VaidyaVani: overview, patients, users, system.
Enable by adding these two lines at the very END of main.py (after the auth_extra lines):
    from dashboard import router as dash_router
    app.include_router(dash_router)
Needs the DoseLog model and the updated taken() in main.py (see the notes in chat).
"""

import hashlib
import os, json, datetime as dt
from collections import Counter, defaultdict
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session
from main import (
    User,
    Prescription,
    Reminder,
    SupportRequest,
    DoseLog,
    ApprovedPasswordReset,
    PatientAssignment,
    is_account_active,
    DoctorAssignment,
    AccountStatus,
    PasswordResetRequest,
    db,
    hp,
    me,
    SessionLocal,
    OPENAI_KEY,
)

from auth_extra import (
    create_otp,
    send_email_otp,
    OTP_RECORDS,
    normalize_email,
    valid_email,
    approved_reset_token,
    create_approved_reset_record,
    too_many_requests,
)

router = APIRouter(prefix="/api/dash")


class AdminCreateUser(BaseModel):
    name: str
    email: str
    phone: str
    password: str
    role: str


class AccountStatusUpdate(BaseModel):
    is_active: bool


class PasswordResetReview(BaseModel):
    action: str


STAFF = ("admin", "worker")
ROLES = ("patient", "worker", "doctor", "admin")


# ---------- access control ----------
def staff(u: User = Depends(me)):
    if not u or u.role not in STAFF:
        raise HTTPException(403, "Not allowed")
    return u


def patient_staff(u: User = Depends(me)):
    if not u or u.role not in ("admin", "worker", "doctor"):
        raise HTTPException(403, "Not allowed")
    return u


def admin(u: User = Depends(me)):
    if not u or u.role != "admin":
        raise HTTPException(403, "Admins only")
    return u


def visible_patient_ids(u: User, s: Session):
    # Admins can access every patient.
    if u.role == "admin":
        return None

    # Doctors can access only their assigned patients.
    if u.role == "doctor":
        assignments = s.query(DoctorAssignment).filter_by(doctor_id=u.id).all()
        return {a.patient_id for a in assignments}

    # Healthworkers can access only their assigned patients.
    assignments = s.query(PatientAssignment).filter_by(worker_id=u.id).all()

    return {a.patient_id for a in assignments}


def bootstrap_admins():
    """Set ADMIN_PHONES=9876543210,google:you@gmail.com, register that account once, restart the server."""
    phones = [p.strip() for p in os.getenv("ADMIN_PHONES", "").split(",") if p.strip()]
    if not phones:
        return
    s = SessionLocal()
    try:
        for u in s.query(User).filter(User.phone.in_(phones)):
            u.role = "admin"
        s.commit()
    finally:
        s.close()


bootstrap_admins()


# ---------- helpers ----------
def dose_state(r, now, td):
    if r.taken_on == td:
        return "taken"
    try:
        h, m = map(int, r.time.split(":"))
    except Exception:
        return "upcoming"
    late = (
        now - now.replace(hour=h, minute=m, second=0, microsecond=0)
    ).total_seconds() / 60
    return "missed" if late > 30 else "due" if late >= 0 else "upcoming"


def mask(p: str) -> str:
    if p.startswith("google:"):
        return "Google account"
    return "•••••" + p[-4:] if len(p) > 4 else p


def px_data(p):
    try:
        return json.loads(p.data)
    except Exception:
        return {}


# ---------- overview ----------


# ---------- overview ----------
@router.get("/overview")
def overview(u: User = Depends(staff), s: Session = Depends(db)):
    now = dt.datetime.now()
    today = now.date()
    td = today.isoformat()

    patients = s.query(User).filter_by(role="patient").all()
    patient_ids = {p.id for p in patients}

    # Account counts
    doctors = s.query(User).filter_by(role="doctor").count()
    workers = s.query(User).filter_by(role="worker").count()
    admins = s.query(User).filter_by(role="admin").count()

    # Today's reminder adherence
    reminders = [r for r in s.query(Reminder).all() if r.user_id in patient_ids]

    total_today = len(reminders)
    taken_today = sum(1 for r in reminders if r.taken_on == td)
    missed_today = sum(1 for r in reminders if dose_state(r, now, td) == "missed")

    adherence_today = round(100 * taken_today / total_today) if total_today else 0

    # Seven-day historical dose logs
    days = [today - dt.timedelta(days=i) for i in range(6, -1, -1)]
    day_keys = [d.isoformat() for d in days]

    dose_logs = s.query(DoseLog).filter(DoseLog.day.in_(day_keys)).all()

    daily_taken = Counter(log.day for log in dose_logs if log.user_id in patient_ids)

    # Daily denominator: reminders belonging to patients.
    # Historical logs provide taken counts; reminder count is
    # used as a consistent daily scheduled-dose estimate.
    daily_adherence = []
    for day in days:
        taken = daily_taken.get(day.isoformat(), 0)
        denominator = total_today

        daily_adherence.append(
            {
                "label": day.strftime("%a"),
                "date": day.isoformat(),
                "taken": taken,
                "pct": min(100, round(100 * taken / denominator)) if denominator else 0,
            }
        )

    # Prescription analytics
    prescriptions = s.query(Prescription).all()
    prescription_days = Counter(p.created[:10] for p in prescriptions if p.created)

    medicine_counts = Counter()
    confidence_counts = Counter()

    for prescription in prescriptions:
        data = px_data(prescription)
        confidence_counts[data.get("confidence", "unknown")] += 1

        for medicine in data.get("medicines") or []:
            if medicine.get("name"):
                medicine_counts[str(medicine["name"]).strip().title()] += 1

    # Assignment overview
    assigned_patient_ids = {a.patient_id for a in s.query(PatientAssignment).all()}

    assigned_doctor_ids = {a.patient_id for a in s.query(DoctorAssignment).all()}

    assigned_ids = assigned_patient_ids | assigned_doctor_ids
    unassigned_patients = sum(1 for p in patients if p.id not in assigned_ids)

    return {
        "patients": len(patients),
        "doctors": doctors,
        "staff": workers,
        "healthworkers": workers,
        "admins": admins,
        "prescriptions": len(prescriptions),
        "doses_today": total_today,
        "taken_today": taken_today,
        "missed_today": missed_today,
        "adherence_today_pct": adherence_today,
        "attention": missed_today,
        "unassigned_patients": unassigned_patients,
        "adherence_7d": daily_adherence,
        "prescriptions_7d": [
            {
                "label": day.strftime("%a"),
                "n": prescription_days.get(day.isoformat(), 0),
            }
            for day in days
        ],
        "by_language": dict(Counter(p.language for p in patients)),
        "top_medicines": medicine_counts.most_common(6),
        "confidence": dict(confidence_counts),
    }


# ---------- patients ----------
@router.get("/patients")
def patients(u: User = Depends(patient_staff), s: Session = Depends(db)):
    allowed_ids = visible_patient_ids(u, s)
    now = dt.datetime.now()
    td = now.date().isoformat()
    rems = defaultdict(list)
    for r in s.query(Reminder).all():
        rems[r.user_id].append(r)
    last = {}
    for p in s.query(Prescription).order_by(Prescription.id.desc()):
        last.setdefault(p.user_id, (p.created or "")[:10])
    out = []
    query = s.query(User).filter_by(role="patient")

    if allowed_ids is not None:
        query = query.filter(User.id.in_(allowed_ids))

    for p in query.all():
        st = [dose_state(r, now, td) for r in rems[p.id]]
        miss = st.count("missed")
        out.append(
            {
                "id": p.id,
                "name": p.name,
                "phone": p.phone if u.role == "admin" else mask(p.phone),
                "language": p.language,
                "doses": len(st),
                "taken": st.count("taken"),
                "missed": miss,
                "last_prescription": last.get(p.id, ""),
                "has_caregiver": bool(p.caregiver),
                "attention": miss > 0,
            }
        )
    out.sort(key=lambda x: (-x["missed"], x["name"].lower()))
    return out


@router.get("/patients/{pid}")
def patient(pid: int, u: User = Depends(patient_staff), s: Session = Depends(db)):

    allowed_ids = visible_patient_ids(u, s)

    if allowed_ids is not None and pid not in allowed_ids:
        raise HTTPException(403, "You are not assigned to this patient")
    p = s.get(User, pid)
    if not p or p.role != "patient":
        raise HTTPException(404, "Patient not found")
    now = dt.datetime.now()
    td = now.date().isoformat()
    doses = [
        {"medicine": r.medicine, "time": r.time, "status": dose_state(r, now, td)}
        for r in s.query(Reminder).filter_by(user_id=pid).order_by(Reminder.time)
    ]
    pxs = []
    for x in (
        s.query(Prescription)
        .filter_by(user_id=pid)
        .order_by(Prescription.id.desc())
        .limit(5)
    ):
        d = px_data(x)
        pxs.append(
            {
                "date": (x.created or "")[:10],
                "diagnosis": d.get("diagnosis", ""),
                "confidence": d.get("confidence", ""),
                "medicines": [
                    {
                        "name": m.get("name", ""),
                        "dose": m.get("dose", ""),
                        "days": m.get("days", ""),
                    }
                    for m in d.get("medicines") or []
                ],
            }
        )
    print(
        f"[AUDIT] {u.role} {u.id} viewed patient {pid}"
    )  # replace with a real audit table later
    return {
        "id": p.id,
        "name": p.name,
        "phone": p.phone,
        "language": p.language,
        "caregiver": p.caregiver,
        "doses": doses,
        "prescriptions": pxs,
    }


# ---------- user management (admin) ----------
class RoleIn(BaseModel):
    role: str


class AssignmentIn(BaseModel):
    patient_id: int
    worker_id: int


@router.get("/workers")
def get_workers(u: User = Depends(admin), s: Session = Depends(db)):
    workers = s.query(User).filter_by(role="worker").all()

    return [{"id": w.id, "name": w.name, "phone": mask(w.phone)} for w in workers]


@router.get("/doctors")
def get_doctors(u: User = Depends(admin), s: Session = Depends(db)):
    doctors = s.query(User).filter_by(role="doctor").all()

    return [{"id": d.id, "name": d.name, "phone": mask(d.phone)} for d in doctors]


@router.post("/assign-doctor")
def assign_patient_to_doctor(
    data: AssignmentIn, u: User = Depends(admin), s: Session = Depends(db)
):
    patient = s.get(User, data.patient_id)
    doctor = s.get(User, data.worker_id)

    if not patient or patient.role != "patient":
        raise HTTPException(404, "Patient not found")

    if not doctor or doctor.role != "doctor":
        raise HTTPException(404, "Doctor not found")

    assignment = s.query(DoctorAssignment).filter_by(patient_id=data.patient_id).first()

    if assignment:
        assignment.doctor_id = data.worker_id
        assignment.assigned_by = u.id
        assignment.assigned_at = dt.datetime.now().isoformat()
    else:
        assignment = DoctorAssignment(
            patient_id=data.patient_id, doctor_id=data.worker_id, assigned_by=u.id
        )
        s.add(assignment)

    s.commit()

    return {
        "ok": True,
        "message": "Patient assigned to doctor successfully",
        "patient_id": data.patient_id,
        "doctor_id": data.worker_id,
    }


@router.get("/doctor-assignments")
def get_doctor_assignments(u: User = Depends(admin), s: Session = Depends(db)):
    assignments = s.query(DoctorAssignment).all()
    result = []

    for a in assignments:
        patient = s.get(User, a.patient_id)
        doctor = s.get(User, a.doctor_id)

        if not patient or not doctor:
            continue

        result.append(
            {
                "patient_id": patient.id,
                "patient_name": patient.name,
                "doctor_id": doctor.id,
                "doctor_name": doctor.name,
                "assigned_at": a.assigned_at,
            }
        )

    return result


@router.post("/assign")
def assign_patient(
    data: AssignmentIn, u: User = Depends(admin), s: Session = Depends(db)
):
    patient = s.get(User, data.patient_id)
    worker = s.get(User, data.worker_id)

    if not patient or patient.role != "patient":
        raise HTTPException(404, "Patient not found")

    if not worker or worker.role != "worker":
        raise HTTPException(404, "Healthworker not found")

    assignment = (
        s.query(PatientAssignment).filter_by(patient_id=data.patient_id).first()
    )

    if assignment:
        assignment.worker_id = data.worker_id
        assignment.assigned_by = u.id
        assignment.assigned_at = dt.datetime.now().isoformat()
    else:
        assignment = PatientAssignment(
            patient_id=data.patient_id, worker_id=data.worker_id, assigned_by=u.id
        )
        s.add(assignment)

    s.commit()

    return {
        "ok": True,
        "message": "Patient assigned successfully",
        "patient_id": data.patient_id,
        "worker_id": data.worker_id,
    }


@router.get("/assignments")
def get_assignments(u: User = Depends(admin), s: Session = Depends(db)):
    assignments = s.query(PatientAssignment).all()

    result = []

    for a in assignments:
        patient = s.get(User, a.patient_id)
        worker = s.get(User, a.worker_id)

        if not patient or not worker:
            continue

        result.append(
            {
                "patient_id": patient.id,
                "patient_name": patient.name,
                "worker_id": worker.id,
                "worker_name": worker.name,
                "assigned_at": a.assigned_at,
            }
        )

    return result


@router.post("/users")
def admin_create_user(
    r: AdminCreateUser,
    s: Session = Depends(db),
    u: User = Depends(admin),
):
    name = r.name.strip()
    email = normalize_email(r.email)
    phone = r.phone.strip()
    role = r.role.strip().lower()

    if not name:
        raise HTTPException(status_code=400, detail="Name is required.")

    if not valid_email(email):
        raise HTTPException(status_code=400, detail="Enter a valid email address.")

    if not phone.isdigit() or len(phone) != 10:
        raise HTTPException(
            status_code=400, detail="Enter a valid 10-digit phone number."
        )

    if len(r.password) < 6:
        raise HTTPException(
            status_code=400, detail="Password must be at least 6 characters."
        )

    if role not in ("patient", "doctor", "worker"):
        raise HTTPException(status_code=400, detail="Invalid account role.")

    existing = (
        s.query(User).filter((User.email == email) | (User.phone == phone)).first()
    )

    if existing:
        raise HTTPException(
            status_code=409,
            detail="This email or phone number is already registered.",
        )

    new_user = User(
        name=name,
        email=email,
        phone=phone,
        password=hp(r.password),
        role=role,
        language="Hindi",
        lang_code="hi-IN",
        caregiver="",
    )

    s.add(new_user)
    s.commit()
    s.refresh(new_user)

    return {
        "message": "User account created successfully.",
        "user": {
            "id": new_user.id,
            "name": new_user.name,
            "email": new_user.email,
            "phone": new_user.phone,
            "role": new_user.role,
            "is_active": True,
        },
    }


@router.get("/users")
def users(
    s: Session = Depends(db),
    u: User = Depends(admin),
):
    rows = s.query(User).order_by(User.id.desc()).all()

    return [
        {
            "id": x.id,
            "name": x.name,
            "email": x.email,
            "phone": x.phone,
            "role": x.role,
            "language": x.language,
            "is_active": (
                s.get(AccountStatus, x.id).is_active
                if s.get(AccountStatus, x.id)
                else True
            ),
        }
        for x in rows
    ]


@router.post("/users/{uid}/status")
def update_user_status(
    uid: int,
    r: AccountStatusUpdate,
    s: Session = Depends(db),
    u: User = Depends(admin),
):
    target = s.get(User, uid)

    if not target:
        raise HTTPException(status_code=404, detail="User not found.")

    if not r.is_active:
        if target.id == u.id:
            raise HTTPException(
                status_code=400,
                detail="You cannot deactivate your own admin account.",
            )

        if target.role == "admin":
            active_admins = [
                admin_user
                for admin_user in s.query(User).filter_by(role="admin").all()
                if (
                    (status := s.get(AccountStatus, admin_user.id)) is None
                    or status.is_active
                )
            ]

            if len(active_admins) <= 1:
                raise HTTPException(
                    status_code=400,
                    detail="You cannot deactivate the last active admin.",
                )

    status = s.get(AccountStatus, uid)

    if status is None:
        status = AccountStatus(
            user_id=uid,
            is_active=r.is_active,
            updated_by=u.id,
        )
        s.add(status)
    else:
        status.is_active = r.is_active
        status.updated_by = u.id

    s.commit()

    return {
        "message": (
            "Account activated successfully."
            if r.is_active
            else "Account deactivated successfully."
        ),
        "user_id": uid,
        "is_active": r.is_active,
    }


@router.get("/password-reset-requests")
def get_password_reset_requests(
    s: Session = Depends(db),
    u: User = Depends(admin),
):
    requests = (
        s.query(PasswordResetRequest)
        .order_by(PasswordResetRequest.created_at.desc())
        .all()
    )

    result = []

    for request in requests:
        user = s.get(User, request.user_id)

        if not user:
            continue

        result.append(
            {
                "id": request.id,
                "user_id": user.id,
                "name": user.name,
                "email": user.email,
                "phone": user.phone,
                "message": request.message,
                "status": request.status,
                "created_at": (
                    request.created_at.isoformat() if request.created_at else None
                ),
            }
        )

    return result


@router.post("/password-reset-requests/{request_id}/review")
def review_password_reset(
    request_id: int,
    r: PasswordResetReview,
    s: Session = Depends(db),
    u: User = Depends(admin),
):
    action = r.action.strip().lower()

    if action not in ("approve", "reject"):
        raise HTTPException(400, "Action must be approve or reject.")

    reset_request = s.get(PasswordResetRequest, request_id)

    if not reset_request:
        raise HTTPException(404, "Password reset request not found.")

    if reset_request.status != "pending":
        raise HTTPException(400, "This request has already been reviewed.")

    target = s.get(User, reset_request.user_id)

    if not target:
        raise HTTPException(404, "User account not found.")

    if action == "approve":
        if not is_account_active(s, target.id):
            raise HTTPException(
                400,
                "This account is deactivated. Reactivate it first.",
            )

        create_approved_reset_record(s, reset_request)
        reset_request.status = "approved"
        message = "Request approved. A secure password reset link is now available in the user's dashboard."

    else:
        reset_request.status = "rejected"
        message = "Password reset request rejected."

    reset_request.reviewed_at = dt.datetime.utcnow()
    reset_request.reviewed_by = u.id

    s.commit()

    return {
        "message": message,
        "request_id": request_id,
        "status": reset_request.status,
    }


@router.post("/users/{uid}/role")
def set_role(uid: int, r: RoleIn, u: User = Depends(admin), s: Session = Depends(db)):
    if r.role not in ROLES:
        raise HTTPException(400, "Unknown role")

    if uid == u.id:
        raise HTTPException(400, "You cannot change your own role")

    x = s.get(User, uid)

    if not x:
        raise HTTPException(404, "User not found")

    if x.role == "admin" and r.role != "admin":
        admin_count = s.query(User).filter_by(role="admin").count()

        if admin_count <= 1:
            raise HTTPException(400, "Cannot remove the last admin")

    x.role = r.role
    s.commit()

    return {"ok": True, "message": "User role updated successfully"}


# ---------- system status (admin) ----------
@router.get("/system")
def system(u: User = Depends(admin), s: Session = Depends(db)):
    try:
        s.execute(text("select 1"))
        db_ok = True
    except Exception:
        db_ok = False
    sms = bool(os.getenv("SMS_API_KEY"))
    demo = os.getenv("DEMO_MODE", "1") == "1"
    checks = [
        {
            "name": "Database",
            "ok": db_ok,
            "note": "SQLite file. Move to PostgreSQL before real use.",
        },
        {
            "name": "AI prescription reader",
            "ok": bool(OPENAI_KEY),
            "note": (
                "OPENAI_API_KEY is set" if OPENAI_KEY else "OPENAI_API_KEY is missing"
            ),
        },
        {
            "name": "SMS sending",
            "ok": sms,
            "note": (
                "OTP and caregiver alerts will be sent"
                if sms
                else "Not set: OTP and caregiver alerts only print to the console"
            ),
        },
        {
            "name": "Demo mode off",
            "ok": not demo,
            "note": (
                "OTP is hidden"
                if not demo
                else "OTP is shown on screen. Set DEMO_MODE=0 for real users"
            ),
        },
        {
            "name": "Secret key",
            "ok": os.getenv("SECRET_KEY", "dev-secret") != "dev-secret",
            "note": (
                "Custom SECRET_KEY"
                if os.getenv("SECRET_KEY")
                else "Using the default key. Anyone can forge logins"
            ),
        },
        {
            "name": "Google sign-in",
            "ok": bool(os.getenv("GOOGLE_CLIENT_ID")),
            "note": (
                "Client ID from environment"
                if os.getenv("GOOGLE_CLIENT_ID")
                else "Using the ID hard-coded in auth_extra.py"
            ),
        },
    ]
    return {
        "checks": checks,
        "users": s.query(User).count(),
        "prescriptions": s.query(Prescription).count(),
        "reminders": s.query(Reminder).count(),
        "server_time": dt.datetime.now().strftime("%d %b %Y %H:%M"),
    }


@router.get("/support-requests")
def support_requests(
    u: User = Depends(admin),
    s: Session = Depends(db),
):
    requests = s.query(SupportRequest).order_by(SupportRequest.id.desc()).all()

    return [
        {
            "id": r.id,
            "name": r.name,
            "phone": r.phone,
            "gender": r.gender,
            "category": r.category,
            "description": r.description,
            "status": r.status,
            "created_at": r.created_at,
        }
        for r in requests
    ]


@router.patch("/support-requests/{request_id}")
def update_support_request(
    request_id: int,
    data: dict,
    u: User = Depends(admin),
    s: Session = Depends(db),
):
    request = s.get(SupportRequest, request_id)

    if not request:
        raise HTTPException(404, "Support request not found")

    status = data.get("status")

    if status not in ("Pending", "In Progress", "Resolved"):
        raise HTTPException(400, "Invalid status")

    request.status = status
    s.commit()

    return {"ok": True, "status": status}
