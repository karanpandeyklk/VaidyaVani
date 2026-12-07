# VaidyaVani 🩺

**AI-Powered Healthcare Communication Assistant for Rural Communities**

VaidyaVani is an AI-driven healthcare assistance platform developed as part of the **Infosys Springboard Virtual Internship**. It helps patients understand medical prescriptions and healthcare information through simple, multilingual explanations.

The platform combines AI-powered prescription reading, Retrieval-Augmented Generation (RAG), medical document search, voice assistance, medication reminders, and role-based healthcare dashboards to make healthcare information easier to understand and access.

---

## Problem Statement

Patients in rural and underserved communities often face difficulties understanding medical prescriptions, healthcare documents, and medication schedules because of language barriers and limited health literacy.

VaidyaVani aims to reduce this communication gap by converting complex medical information into simple, accessible explanations.

## Key Features

| Feature | Description |
|---|---|
| User Authentication | Registration, login, and JWT-based authentication |
| Role-Based Access | Separate access for Patients, Healthworkers, Doctors, and Admins |
| Prescription Understanding | Upload prescription images and extract medicine information using AI |
| Multilingual Support | Simple explanations in supported Indian languages |
| AI Healthcare Assistant | Ask healthcare-related questions using a conversational interface |
| RAG-Based Medical Search | Retrieve relevant information from medical PDF documents |
| Source References | Display supporting document names, page numbers, and similarity scores |
| Medication Reminders | Create and view medicine reminders |
| Dose Tracking | Mark medication doses as taken |
| Alerts | Retrieve medication-related alerts |
| Voice Assistance | Speech input and text-to-speech support |
| Patient Assignment | Admins can assign patients to healthworkers and doctors |
| Healthworker Dashboard | View assigned patients and their available history |
| Doctor Dashboard | View assigned patients and their details |
| Admin Dashboard | Manage users, roles, patient assignments, and system information |
| System Monitoring | Check database, AI, SMS, demo mode, secret key, and Google sign-in configuration |
| Progressive Web App | Installable web application with service-worker support |

## Role-Based Access Management

VaidyaVani supports four user roles:

| Role | Permissions |
|---|---|
| Patient | Access personal healthcare features, prescriptions, and reminders |
| Healthworker | View patients assigned by the administrator and access their available history |
| Doctor | View patients assigned by the administrator and access their details |
| Admin | Manage users, update roles, assign patients, and access administrative statistics |

### Admin Capabilities

- View registered users.
- Change user roles.
- Assign patients to healthworkers.
- Assign patients to doctors.
- View administrative statistics.
- Monitor system configuration and service readiness.

### Access Control

- Administrative endpoints are restricted to Admin users.
- Healthworkers can access only their assigned patients.
- Doctors can access only their assigned patients.
- Patient visibility is controlled by backend role-based authorization.
- The system prevents an administrator from removing their own admin role and protects the last remaining admin account.

## RAG Implementation

VaidyaVani uses **Retrieval-Augmented Generation (RAG)** to provide answers grounded in the available medical reference documents.

Instead of relying only on the language model's internal knowledge, the system searches relevant medical documents and supplies matching information as context.

### RAG Pipeline

```text
Medical PDF Documents
        |
        v
PDF Text Extraction
        |
        v
Text Chunking
        |
        v
Embedding Generation
        |
        v
Vector Storage (JSON)
        |
        v
Patient's Question
        |
        v
Question Embedding
        |
        v
Cosine Similarity Search
        |
        v
Relevant Medical Context
        |
        v
OpenAI Chat Completion
        |
        v
Answer with Source References
```

### RAG Components

- **Document Loading:** Extracts text and page information from medical PDF files using PyPDF.
- **Text Chunking:** Divides extracted content into smaller overlapping chunks to improve retrieval.
- **Embeddings:** Generates vector representations using OpenAI's `text-embedding-3-small` model.
- **Vector Storage:** Stores document chunks, embeddings, source names, and page numbers in JSON format.
- **Similarity Search:** Uses cosine similarity to retrieve relevant medical information.
- **Answer Generation:** Supplies retrieved context to the AI model to generate a simple response.
- **Source Tracking:** Returns document names, page numbers, and similarity scores with the answer.

### Current RAG Configuration

| Setting | Value |
|---|---|
| Embedding Model | `text-embedding-3-small` |
| Vector Dimensions | 1536 |
| Chunk Size | 1000 characters |
| Chunk Overlap | 200 characters |
| Retrieval Limit | Top 3 results |
| Similarity Threshold | 0.50 |
| Vector Storage | JSON-based |

The similarity threshold is an experimental retrieval setting and requires further evaluation before production medical use.

## Technology Stack

| Category | Technologies |
|---|---|
| Backend | Python, FastAPI |
| Frontend | HTML, CSS, JavaScript |
| Database | SQLAlchemy, SQLite / PostgreSQL |
| AI Integration | OpenAI API |
| Embeddings | OpenAI `text-embedding-3-small` |
| RAG | PyPDF, custom chunking, cosine similarity |
| Authentication | JWT |
| Password Security | bcrypt |
| HTTP Client | HTTPX |
| PWA | Service Workers, Web App Manifest |
| Deployment | Render |

## Project Structure

```text
VaidyaVani/
│
├── main.py
├── auth_extra.py
├── dashboard.py
├── build_index.py
├── requirements.txt
│
├── rag/
│   ├── document_loader.py
│   ├── chunker.py
│   ├── embeddings.py
│   ├── vector_store.py
│   └── rag_service.py
│
├── routes/
│   └── rag_routes.py
│
├── medical_documents/
│   └── Medical reference PDF files
│
├── static/
│   ├── index.html
│   ├── sw.js
│   └── PWA assets
│
├── data/
│   └── Generated vector index and local data
│
├── test_chunker.py
├── test_embeddings.py
├── test_loader.py
├── test_rag_service.py
├── test_search.py
│
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.11 or newer
- Git
- OpenAI API key
- Internet connection for API requests
- Optional: Docker and Docker Compose

### 1. Clone the Repository

```bash
git clone https://github.com/karanpandeyklk/VaidyaVani.git
cd VaidyaVani
```

### 2. Create a Virtual Environment

**Windows PowerShell:**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
python -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create your `.env` file using the example template:

```powershell
Copy-Item .env.example .env
```

Configure the required values:

```env
OPENAI_API_KEY=your_openai_api_key
OPENAI_MODEL=gpt-4o-mini
SECRET_KEY=your_secure_secret_key
DATABASE_URL=sqlite:///data/vaidyavani.db
```

Optional configuration:

```env
GOOGLE_CLIENT_ID=your_google_client_id
DEMO_MODE=1
SMS_API_KEY=your_sms_provider_api_key
```

For local development, `DEMO_MODE=1` enables the demo OTP behavior. Real SMS delivery requires a configured SMS provider and API key.

Never commit your real `.env` file or expose API keys.

### 5. Build the Medical Knowledge Index

After placing your permitted medical reference PDFs inside `medical_documents/`, run:

```bash
python build_index.py
```

This process:

1. Loads medical PDF documents.
2. Extracts text and page information.
3. Splits text into overlapping chunks.
4. Generates embeddings.
5. Saves the vector index in the `data/` directory.

The vector index is generated locally and is not committed to the repository.

### 6. Run the Application

```bash
python -m uvicorn main:app --reload
```

Open the application:

- **Web App:** http://127.0.0.1:8000
- **API Documentation:** http://127.0.0.1:8000/docs

## API Endpoints

### Authentication and Healthcare

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/register` | Register a user |
| POST | `/api/login` | Authenticate a user |
| POST | `/api/prescriptions` | Upload and analyze a prescription |
| POST | `/api/ask` | Ask a healthcare question |
| GET | `/api/reminders` | Retrieve medication reminders |
| POST | `/api/reminders` | Create a medication reminder |
| POST | `/api/reminders/{rid}/taken` | Mark a dose as taken |
| GET | `/api/alerts` | Retrieve medication alerts |

### Dashboard and Administration

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/dash/users` | Retrieve registered users (Admin only) |
| POST | `/api/dash/users/{uid}/role` | Update a user's role (Admin only) |
| GET | `/api/dash/system` | Retrieve system status (Admin only) |
| GET | `/api/dash/doctors` | Retrieve doctors for assignment |
| POST | `/api/dash/assign-doctor` | Assign a patient to a doctor |
| GET | `/api/dash/doctor-assignments` | Retrieve doctor assignments |
| GET | `/api/dash/workers` | Retrieve healthworkers |
| POST | `/api/dash/assign` | Assign a patient to a healthworker |
| GET | `/api/dash/assignments` | Retrieve healthworker assignments |
| GET | `/api/dash/patients` | Retrieve patients visible to the logged-in staff member |
| GET | `/api/dash/patients/{pid}` | Retrieve an authorized patient's details |

Additional authentication and dashboard endpoints are available through the application routers.

Complete API schemas and interactive testing are available at `/docs`.

## Deployment

VaidyaVani is deployed using **Render**.

The deployment uses environment variables for configuration, including database connection details and API credentials.

For production deployment:

- Configure the production `DATABASE_URL` with PostgreSQL.
- Set a strong custom `SECRET_KEY`.
- Configure the required AI and authentication credentials.
- Configure an SMS provider before enabling real OTP delivery.
- Set `DEMO_MODE=0` only after real OTP delivery has been configured and tested.
- Keep all secrets in the hosting provider's environment settings.
- Never commit production credentials or patient information.

## Testing

Run the RAG component tests individually:

```bash
python test_loader.py
python test_chunker.py
python test_embeddings.py
python test_search.py
python test_rag_service.py
```

The embedding tests require a valid OpenAI API key.

## Security and Medical Disclaimer

- Authentication-protected endpoints require a valid JWT.
- Administrative APIs enforce role-based authorization.
- Patient information is restricted according to staff assignments.
- API keys and secrets must be stored in environment variables.
- Patient information and local databases should not be committed to GitHub.
- AI-generated prescription extraction must be checked against the original prescription.
- Similarity scores do not guarantee medical accuracy.

**VaidyaVani is an informational healthcare assistance platform. It does not replace professional medical advice, diagnosis, or treatment. Patients should consult qualified healthcare professionals before making medical decisions. In an emergency in India, call 108 where available.**

## Infosys Springboard Virtual Internship

**Project:** VaidyaVani – AI-Driven Healthcare Communication Assistant

**Internship:** Infosys Springboard Virtual Internship

**Progress:** Milestone 3 completed

The project brings together AI-based prescription understanding, multilingual communication, RAG-powered medical information retrieval, medication reminders, role-based healthcare dashboards, and Progressive Web App functionality.

## Future Enhancements

- WhatsApp-based healthcare assistance.
- Improved medical document retrieval and evaluation.
- Drug interaction and allergy checking with verified medical sources.
- Healthcare-worker review of AI-generated explanations.
- Pictorial medication schedules.
- Improved caregiver notifications.
- Expanded medical reference coverage.

## Author

**Karan Pandey**

B.Tech Computer Science and Engineering

Infosys Springboard Virtual Internship

GitHub: [karanpandeyklk](https://github.com/karanpandeyklk)

Project Repository: [VaidyaVani](https://github.com/karanpandeyklk/VaidyaVani)
