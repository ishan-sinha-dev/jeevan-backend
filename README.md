# Jeevan — Backend

Intelligent medical document manager backend built with FastAPI.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Framework | FastAPI + Uvicorn |
| Database | PostgreSQL + SQLAlchemy |
| Authentication | Firebase Auth |
| File Storage | Firebase Storage |
| OCR | Google Vision API |
| NLP | spaCy |
| AI Description | Google Gemini API |
| Config | python-dotenv + pydantic-settings |

---

## Project Structure
```
jeevan-backend/
├── app/
│   ├── api/
│   │   ├── auth.py              — user registration & auth endpoints
│   │   ├── upload.py            — prescription upload & processing
│   │   ├── prescriptions.py     — prescription history endpoints
│   │   └── reminders.py         — medicine & appointment reminders
│   ├── core/
│   │   ├── config.py            — app settings & env variables
│   │   ├── database.py          — PostgreSQL connection
│   │   └── firebase.py          — Firebase Auth & Storage init
│   ├── models/
│   │   └── models.py            — database table definitions
│   ├── services/
│   │   ├── ocr_service.py       — Google Vision OCR
│   │   ├── nlp_service.py       — medicine extraction
│   │   ├── summary_service.py   — prescription summary
│   │   ├── ai_service.py        — Gemini AI description
│   │   ├── reminder_service.py  — reminder schedule generator
│   │   └── storage_service.py   — Firebase Storage upload
│   └── main.py                  — app entry point
├── .env                         — secret keys (never commit)
├── requirements.txt             — Python dependencies
└── README.md                    — this file
```

---

## API Endpoints

### Auth
| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Register new user |
| POST | `/auth/verify` | Verify Firebase token |
| GET | `/auth/me` | Get user profile |

### Upload
| Method | Endpoint | Description |
|---|---|---|
| POST | `/upload/prescription` | Upload & process prescription |
| POST | `/upload/test-ocr` | Test OCR only |
| POST | `/upload/test-nlp` | Test full pipeline |
| POST | `/upload/test-storage` | Test Firebase Storage |

### Prescriptions
| Method | Endpoint | Description |
|---|---|---|
| GET | `/prescriptions/` | Get all prescriptions |
| GET | `/prescriptions/{id}` | Get single prescription |
| DELETE | `/prescriptions/{id}` | Delete prescription |

### Reminders
| Method | Endpoint | Description |
|---|---|---|
| POST | `/reminders/medicine` | Create medicine reminder |
| POST | `/reminders/medicine/bulk` | Create multiple medicine reminders |
| POST | `/reminders/appointment` | Create appointment reminder |
| GET | `/reminders/` | Get all reminders |
| GET | `/reminders/pending-appointments` | Get past unattended appointments |
| PUT | `/reminders/{id}` | Update reminder |
| PATCH | `/reminders/{id}/taken` | Mark medicine as taken |
| PATCH | `/reminders/{id}/attendance` | Mark appointment as attended or missed |
| DELETE | `/reminders/{id}` | Delete reminder |

---

## Setup Instructions

### 1. Clone the repository
```bash
git clone https://github.com/ishan-sinha-dev/jeevan-backend.git
cd jeevan-backend
```

### 2. Create virtual environment
```bash
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Mac/Linux
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Download spaCy model
```bash
python -m spacy download en_core_web_sm
```

### 5. Set up environment variables
Create a `.env` file in the root:
```
APP_NAME=Jeevan
DEBUG=True
VERSION=1.0.0
FIREBASE_CREDENTIALS_PATH=your-firebase-credentials.json
FIREBASE_STORAGE_BUCKET=your-project.appspot.com
GOOGLE_CLOUD_CREDENTIALS_PATH=your-vision-credentials.json
GEMINI_API_KEY=your-gemini-api-key
DATABASE_URL=postgresql://postgres:password@localhost:5432/jeevan
```

### 6. Set up PostgreSQL
- Install PostgreSQL
- Create database named `jeevan`
- Update `DATABASE_URL` in `.env`

### 7. Run the server
```bash
python -m uvicorn app.main:app --reload
```

### 8. View API docs
Open `http://127.0.0.1:8000/docs`

---

## Environment Variables

| Variable | Description |
|---|---|
| `APP_NAME` | Application name |
| `DEBUG` | Debug mode on/off |
| `VERSION` | App version |
| `FIREBASE_CREDENTIALS_PATH` | Path to Firebase service account JSON |
| `FIREBASE_STORAGE_BUCKET` | Firebase Storage bucket name |
| `GOOGLE_CLOUD_CREDENTIALS_PATH` | Path to Google Vision service account JSON |
| `GEMINI_API_KEY` | Google Gemini API key |
| `DATABASE_URL` | PostgreSQL connection string |

---

## Pipeline Flow
```
Prescription image
        ↓
Google Vision OCR — reads handwritten text
        ↓
spaCy NLP — extracts medicines, dosage, frequency
        ↓
Summary service — structured bullet summary
        ↓
Gemini AI — friendly plain language description
        ↓
Reminder service — generates alarm schedule
        ↓
Firebase Storage — saves image permanently
        ↓
PostgreSQL — saves all structured data
```

---

## Notes

- Never commit `.env` or credential JSON files
- Test endpoints available at `/upload/test-ocr`, `/upload/test-nlp`, `/upload/test-storage`
- All production endpoints require Firebase Auth token in Authorization header
- Signed URLs for images expire after 60 minutes — generated fresh on each request