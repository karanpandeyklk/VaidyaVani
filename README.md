# VaidyaVani 🩺

**AI-Powered Healthcare Communication Assistant for Rural Communities**

VaidyaVani is an AI-driven healthcare assistance platform developed as part of the **Infosys Springboard Virtual Internship**. It helps patients understand medical prescriptions and healthcare information through simple, multilingual explanations.

The platform combines AI-powered prescription reading, Retrieval-Augmented Generation (RAG), medical document search, voice assistance, medication reminders, secure authentication, and role-based healthcare dashboards to make healthcare information easier to understand and access.

---

## Problem Statement

Patients in rural and underserved communities often face difficulties understanding medical prescriptions, healthcare documents, and medication schedules because of language barriers and limited health literacy.

VaidyaVani aims to reduce this communication gap by converting complex medical information into simple, accessible explanations.

## Key Features

| Feature                    | Description                                                                        |
| -------------------------- | ---------------------------------------------------------------------------------- |
| User Authentication        | Secure registration, login, and JWT-based authentication                           |
| Email OTP Verification     | Verify email addresses using six-digit OTP codes before account creation           |
| Forgot Password            | Reset forgotten passwords through email OTP verification                           |
| Mobile Number Validation   | Validate Indian mobile numbers using a 10-digit format starting with 6–9           |
| Google Sign-In             | Authentication through Google                                                      |
| Role-Based Access          | Separate access for Patients, Healthworkers, Doctors, and Admins                   |
| Prescription Understanding | Upload prescription images and extract medicine information using AI               |
| Multilingual Support       | Simple explanations in supported Indian languages                                  |
| AI Healthcare Assistant    | Ask healthcare-related questions using a conversational interface                  |
| RAG-Based Medical Search   | Retrieve relevant information from medical PDF documents                           |
| Source References          | Display supporting document names, page numbers, and similarity scores             |
| Medication Reminders       | Create and view medicine reminders                                                 |
| Dose Tracking              | Mark medication doses as taken                                                     |
| Alerts                     | Retrieve medication-related alerts                                                 |
| Voice Assistance           | Speech input and text-to-speech support                                            |
| Patient Assignment         | Admins can assign patients to healthworkers and doctors                            |
| Healthworker Dashboard     | View assigned patients and their available history                                 |
| Doctor Dashboard           | View assigned patients and their details                                           |
| Admin Dashboard            | Manage users, roles, patient assignments, and system information                   |
| System Monitoring          | Check database, AI, email, demo mode, secret key, and Google sign-in configuration |
| Progressive Web App        | Installable web application with service-worker support                            |

## Role-Based Access Management

VaidyaVani supports four user roles:

| Role         | Permissions                                                                       |
| ------------ | --------------------------------------------------------------------------------- |
| Patient      | Access personal healthcare features, prescriptions, and reminders                 |
| Healthworker | View patients assigned by the administrator and access their available history    |
| Doctor       | View patients assigned by the administrator and access their details              |
| Admin        | Manage users, update roles, assign patients, and access administrative statistics |

### Admin Capabilities

- View registered users.
- Change user roles.
- Assign patients to healthworkers.
- Assign patients to doctors.
- View administrative statistics.
- Monitor system configuration and service readiness.
- View registered users in an organized card-based layout.
- Update user roles and activate or deactivate accounts.
- Review password-reset requests through the admin dashboard.
- Approve or reject password-reset requests.
- Generate secure password-reset links for approved requests.

### Access Control

- Administrative endpoints are restricted to Admin users.
- Healthworkers can access only their assigned patients.
- Doctors can access only their assigned patients.
- Patient visibility is controlled by backend role-based authorization.
- The system prevents an administrator from removing their own admin role and protects the last remaining admin account.

## Authentication and Email OTP Verification

VaidyaVani implements email-based OTP verification to improve account security.

### Registration Process

1. The user enters their name, mobile number, email address, password, and other required details.
2. The backend validates the registration information.
3. Indian mobile numbers are validated using a 10-digit format starting with 6, 7, 8, or 9.
4. A six-digit OTP is generated and sent to the registered email address using Brevo SMTP.
5. The user enters the received OTP.
6. After successful OTP verification, the account is created.

### Forgot Password Process

1. The user enters their registered email address.
2. The application requests a password-reset OTP.
3. The OTP is sent to the registered email address.
4. The user verifies the OTP.
5. The user creates a new password.
6. The password is securely updated.

### Admin-Approved Password Reset

VaidyaVani also supports an admin-reviewed password-reset workflow for users who request assistance.

1. A user submits a password-reset request.
2. The request is recorded and made available for admin review.
3. The administrator reviews the request and approves or rejects it.
4. When approved, the user receives a secure, time-limited password-reset link through the registered email address.
5. The user opens the link and enters a new password.
6. The backend validates the reset token and securely updates the user's password.
7. The user can then sign in using the new password.

This workflow provides an additional administrative approval step for password recovery.

Administrators can view individual reset requests, review user details,
and use dedicated Approve and Reject actions from the dashboard.

### Email Service Configuration

VaidyaVani uses **Brevo SMTP** for sending verification and password-reset emails.

- SMTP server: `smtp-relay.brevo.com`
- SMTP port: `587`
- Email verification: Six-digit OTP
- OTP expiration: 10 minutes
- Password security: Secure password hashing
- Email credentials: Stored in environment variables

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

| Setting              | Value                    |
| -------------------- | ------------------------ |
| Embedding Model      | `text-embedding-3-small` |
| Vector Dimensions    | 1536                     |
| Chunk Size           | 1000 characters          |
| Chunk Overlap        | 200 characters           |
| Retrieval Limit      | Top 3 results            |
| Similarity Threshold | 0.50                     |
| Vector Storage       | JSON-based               |

The similarity threshold is an experimental retrieval setting and requires further evaluation before production medical use.

## Technology Stack

| Category          | Technologies                              |
| ----------------- | ----------------------------------------- |
| Backend           | Python, FastAPI                           |
| Frontend          | HTML, CSS, JavaScript                     |
| Database          | SQLAlchemy, SQLite / PostgreSQL           |
| AI Integration    | OpenAI API                                |
| Embeddings        | OpenAI `text-embedding-3-small`           |
| RAG               | PyPDF, custom chunking, cosine similarity |
| Authentication    | JWT                                       |
| Password Security | bcrypt                                    |
| Email Service     | Brevo SMTP                                |
| OTP Verification  | Python smtplib, Email OTP                 |
| HTTP Client       | HTTPX                                     |
| PWA               | Service Workers, Web App Manifest         |
| Deployment        | Render                                    |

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
- Brevo SMTP account and verified sender email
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

### Email OTP Configuration (Brevo SMTP)

Add the following variables to your `.env` file:

```env
BREVO_SMTP_HOST=smtp-relay.brevo.com
BREVO_SMTP_PORT=587
BREVO_SMTP_LOGIN=your_brevo_smtp_login
BREVO_SMTP_KEY=your_brevo_smtp_key
BREVO_SENDER_EMAIL=your_verified_sender_email
BREVO_SENDER_NAME=VaidyaVani
```

### Optional Configuration

```env
GOOGLE_CLIENT_ID=your_google_client_id
DEMO_MODE=0
```

For local development, configure all required authentication and email credentials before testing real OTP delivery.

**Important:**

- Never commit your actual `.env` file.
- Never expose SMTP credentials or API keys.
- Use placeholder values in `.env.example`.
- Keep production secrets in your hosting provider's environment settings.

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

### Authentication

| Method | Endpoint                   | Description                                       |
| ------ | -------------------------- | ------------------------------------------------- |
| GET    | `/api/config`              | Retrieve application authentication configuration |
| POST   | `/api/register/send-otp`   | Send email verification OTP during registration   |
| POST   | `/api/register/verify-otp` | Verify OTP and create a new account               |
| POST   | `/api/signin`              | Authenticate an existing user                     |
| POST   | `/api/forgot`              | Request password-reset OTP                        |
| POST   | `/api/reset`               | Reset password after OTP verification             |
| POST   | `/api/set-password`        | Set account password                              |
| POST   | `/api/google`              | Google authentication                             |

**Note:** The legacy `/api/register` endpoint is disabled. New registrations must use email OTP verification.

### Healthcare

| Method | Endpoint                     | Description                       |
| ------ | ---------------------------- | --------------------------------- |
| POST   | `/api/prescriptions`         | Upload and analyze a prescription |
| POST   | `/api/ask`                   | Ask a healthcare question         |
| GET    | `/api/reminders`             | Retrieve medication reminders     |
| POST   | `/api/reminders`             | Create a medication reminder      |
| POST   | `/api/reminders/{rid}/taken` | Mark a dose as taken              |
| GET    | `/api/alerts`                | Retrieve medication alerts        |

### Dashboard and Administration

| Method | Endpoint                       | Description                                             |
| ------ | ------------------------------ | ------------------------------------------------------- |
| GET    | `/api/dash/users`              | Retrieve registered users (Admin only)                  |
| POST   | `/api/dash/users/{uid}/role`   | Update a user's role (Admin only)                       |
| GET    | `/api/dash/system`             | Retrieve system status (Admin only)                     |
| GET    | `/api/dash/doctors`            | Retrieve doctors for assignment                         |
| POST   | `/api/dash/assign-doctor`      | Assign a patient to a doctor                            |
| GET    | `/api/dash/doctor-assignments` | Retrieve doctor assignments                             |
| GET    | `/api/dash/workers`            | Retrieve healthworkers                                  |
| POST   | `/api/dash/assign`             | Assign a patient to a healthworker                      |
| GET    | `/api/dash/assignments`        | Retrieve healthworker assignments                       |
| GET    | `/api/dash/patients`           | Retrieve patients visible to the logged-in staff member |
| GET    | `/api/dash/patients/{pid}`     | Retrieve an authorized patient's details                |

Additional authentication and dashboard endpoints are available through the application routers.

Complete API schemas and interactive testing are available at `/docs`.

## Deployment

VaidyaVani is deployed using **Render**.

The deployment uses environment variables for configuration, including database connection details and API credentials.

For production deployment:

- Configure the production `DATABASE_URL` with PostgreSQL.
- Set a strong custom `SECRET_KEY`.
- Configure the required AI and authentication credentials.
- Configure Brevo SMTP credentials and a verified sender email for real OTP delivery.
- Set `DEMO_MODE=0` after real OTP delivery has been configured and tested.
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
- Registration requires email OTP verification.
- Password recovery uses email OTP verification.
- Indian mobile numbers are validated on the backend.
- SMTP credentials and API keys are stored in environment variables.
- Passwords are stored using secure password hashing.
- Patient information and local databases should not be committed to GitHub.
- AI-generated prescription extraction must be checked against the original prescription.
- Similarity scores do not guarantee medical accuracy.

**VaidyaVani is an informational healthcare assistance platform. It does not replace professional medical advice, diagnosis, or treatment. Patients should consult qualified healthcare professionals before making medical decisions. In an emergency in India, call 108 where available.**

## Infosys Springboard Virtual Internship

**Project:** VaidyaVani – AI-Driven Healthcare Communication Assistant

**Internship:** Infosys Springboard Virtual Internship

**Progress:** Milestone 3 completed

The project brings together AI-based prescription understanding, multilingual communication, RAG-powered medical information retrieval, medication reminders, role-based healthcare dashboards, secure email OTP authentication, and Progressive Web App functionality.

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
