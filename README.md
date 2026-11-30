# Vaidya Vani 🩺

**AI-Driven Healthcare Assistance Platform for Rural Communities with Multilingual Medical Communication Support**

Infosys Virtual Internship project by **Karan Pandey**.

Vaidya Vani bridges the communication gap between healthcare providers and rural patients. A patient uploads a prescription or medical document, and the platform extracts the medical information, translates it into the patient's local language, simplifies the medical terms, and explains it through text and voice. It also schedules medication reminders and provides emergency guidance.

---

## Problem Statement

In rural and underserved communities, healthcare facilities may exist, but patients often cannot understand prescriptions, discharge summaries or medication schedules because of language barriers and low health literacy. This leads to medication errors, missed treatments and avoidable complications.

## Key Features

| Area | Features |
|------|----------|
| **User management** | Patient and healthcare-worker registration, login, Google sign-in, password reset, role management |
| **Prescription understanding** | Upload a prescription or medical document, extract medicines and instructions, explain them in simple language |
| **Multilingual support** | Translation into Indian languages (Hindi, English, Bengali, Tamil, Telugu, Marathi) |
| **Shyamlal chatbot** | Multilingual health assistant inside the Ask tab: chat interface, suggested questions, voice input, read-aloud replies, emergency (108) banner, mobile and desktop layouts |
| **Health Q&A** | Ask health questions and get simple, context-based answers |
| **Voice assistance** | Speech-to-text and text-to-speech for voice-based queries |
| **Medication management** | Medicine schedule, reminders, missed-dose alerts, caregiver alerts |
| **Emergency assistance** | Emergency detection, first-aid guidance, ambulance (108) information |
| **Dashboards** | Overview, patients, users, system status and admin statistics |
| **PWA** | Installable web app with a service worker (`sw.js`) |

## Architecture

```
Patient uploads prescription / document
        ↓
Medical information extraction (OCR + NLP)
        ↓
AI translation + medical terminology simplification
        ↓
Local language conversion
        ↓
Voice guidance generation
        ↓
Patient receives explanation
        ↓
Medication schedule  →  Reminder notifications
        ↓
Health monitoring  →  Analytics & reporting
```

Channel: Web/PWA app served by the FastAPI backend.

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn
- **Database:** SQLAlchemy ORM (PostgreSQL for deployment)
- **Frontend:** HTML/CSS/JavaScript served from `static/`, installable as a PWA
- **AI / NLP:** OpenAI API (`gpt-4o-mini` by default) for extraction, simplification and translation
- **Deployment:** Docker, Docker Compose

## Project Structure

```
VaidyaVani/
├── main.py              # FastAPI app: auth, prescriptions, Q&A, reminders, alerts, admin
├── auth_extra.py        # Extra authentication: sign-in, Google login, password reset
├── dashboard.py         # Dashboard APIs for admins and healthcare workers
├── static/              # Frontend (index.html), Shyamlal chatbot widget (shyamlal.js), service worker, PWA assets
├── data/                # Local data (not committed)
├── requirements.txt     # Python dependencies
├── Dockerfile
├── docker-compose.yml
├── .env.example         # Template for environment variables
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.11 or newer
- Git
- (Optional) Docker and Docker Compose

### 1. Clone the repository and switch to the project folder

```bash
git clone <repository-url>
cd <repository-folder>
```

### 2. Create a virtual environment and install dependencies

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# Linux / macOS
source venv/bin/activate

python -m pip install -r requirements.txt
```

### 3. Configure environment variables

Copy the template and fill in your own values. **Never commit the real `.env` file.**

```bash
# Windows
copy .env.example .env
# Linux / macOS
cp .env.example .env
```

### 4. Run the app

```bash
python -m uvicorn main:app --reload
```

- App: http://localhost:8000
- Interactive API docs: http://localhost:8000/docs

### Run with Docker

```bash
docker compose up --build
```

## Environment Variables

See `.env.example` for the full list. Main ones:

| Variable | Purpose |
|----------|---------|
| `OPENAI_API_KEY` | OpenAI API key used for extraction, simplification and translation |
| `OPENAI_MODEL` | OpenAI model name (default `gpt-4o-mini`) |
| `SECRET_KEY` | Secret used to sign login tokens |
| `DATABASE_URL` | Database connection string (default: local SQLite) |
| `GOOGLE_CLIENT_ID` | Google sign-in |
| `DEMO_MODE` | `1` shows the OTP on screen, `0` for real use |
| `SMS_API_KEY` | Optional SMS provider key |
| `ADMIN_PHONES` | Optional comma-separated admin phone numbers |

## API Overview

Full interactive documentation is available at `/docs` when the app is running.

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/register` | Register a user |
| POST | `/api/login` | Log in |
| POST | `/api/signin` | Sign in (extended flow) |
| POST | `/api/google` | Google sign-in |
| POST | `/api/forgot`, `/api/reset` | Password reset |
| POST | `/api/prescriptions` | Upload a prescription or medical document |
| POST | `/api/ask` | Ask a health question |
| GET | `/api/reminders` | List medication reminders |
| POST | `/api/reminders/{rid}/taken` | Mark a dose as taken |
| GET | `/api/alerts` | Get alerts |
| GET | `/api/admin/stats` | Admin statistics |
| GET | `/api/dash/overview`, `/patients`, `/users`, `/system` | Dashboard data |

## Safety Note

Vaidya Vani provides general health information and explanations of existing prescriptions. It is **not** a substitute for professional medical advice, diagnosis or treatment. Users should always consult a doctor or a healthcare worker.

## Module Progress (Infosys Internship)

| Weeks | Module | Status |
|-------|--------|--------|
| 1–2 | Patient and healthcare information management | ✅ Done |
| 3–4 | AI medical translation and simplification | ✅ Done |
| 5–6 | Voice guidance and medication management | ✅ Done |
| 7–8 | Mobile app, testing and deployment | ✅ Done |

## Future Scope

- WhatsApp bot for prescription explanation and reminders
- Drug interaction and allergy checker
- Pictorial medication schedule for low-literacy users
- Healthcare-worker verification of AI translations
- Vaccination and maternal-care tracker
- Village-level health analytics heatmap

## Author

**Karan Pandey** – Infosys Virtual Internship