# ClaimWise AI

### AI-Based Medical Insurance Claim Analysis System

ClaimWise AI is a web-based medical insurance claim management application designed to help users submit insurance claims and help administrators review and manage them through a centralized dashboard.

The application includes preliminary AI-assisted claim analysis, document management, user authentication, administrative controls, and analytics.

**Live Website:** https://claimwise-ai-zjgl.onrender.com

---

## Features

### User Module
- User registration and secure login.
- Personalized user dashboard.
- Submit medical insurance claims.
- Upload supporting documents.
- View submitted claims and their administrative status.
- Access claim information through a centralized interface.

### Admin Module
- Secure administrator login.
- Admin dashboard and analytics.
- Manage registered users.
- Review submitted insurance claims.
- Update administrative claim statuses.
- View visitor information and activity.
- Generate reports.
- Monitor system health.
- Manage application settings.

### AI-Assisted Analysis
- Preliminary claim completeness analysis.
- Review available claim information and supporting documents.
- Identify potentially missing information.
- Provide explainable preliminary analysis.

**Important:** AI analysis is informational and preliminary. It does not establish medical necessity, detect fraud conclusively, determine policy eligibility, or guarantee insurance approval.

---

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python |
| Framework | Flask |
| Database | PostgreSQL / SQLite |
| ORM | Flask-SQLAlchemy |
| Frontend | HTML, CSS, JavaScript |
| AI Analysis | Python-based analysis module |
| Authentication | Flask authentication |
| Production Server | Gunicorn |
| Deployment | Render |
| Version Control | Git and GitHub |

---

## Project Structure

```text
AI_Medical_Insurance_Claim_Analysis/
│
├── app/
│   ├── admin/
│   ├── auth/
│   ├── ai/
│   ├── templates/
│   ├── static/
│   ├── models/
│   └── ...
│
├── instance/
├── scripts/
├── tests/
├── config.py
├── run.py
├── requirements.txt
├── render.yaml
├── .env.example
├── .gitignore
└── README.md
```

---

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/nikhilesh580/ClaimWise-AI.git
cd ClaimWise-AI
```

### 2. Create a virtual environment

Windows:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a local `.env` file using the example configuration:

```powershell
Copy-Item .env.example .env
```

Configure the required environment variables privately.

Never commit `.env`, database credentials, passwords, or secret keys to GitHub.

### 5. Run the application

```bash
python run.py
```

Open:

http://127.0.0.1:5000

---

## Testing

Run the automated test suite:

```bash
pytest -q
```

Compile-check the Python application:

```bash
python -m compileall -q app tests
```

---

## Deployment

ClaimWise AI is deployed using Render.

**Production URL:** https://claimwise-ai-zjgl.onrender.com

The repository includes `render.yaml` for deployment configuration.

Production deployment uses:

- Python runtime
- Gunicorn application server
- PostgreSQL database
- Environment-based configuration
- `/health` health-check endpoint

---

## Security and Data Limitations

- Keep all production credentials private.
- Use secure environment variables for secrets.
- Do not commit private databases or uploaded documents.
- Use synthetic demonstration information while testing.
- Render Free services may sleep during inactivity.
- Free database availability and retention are subject to Render's current limits.
- Local files on an ephemeral hosting filesystem are not guaranteed to persist.

Do not use this demonstration deployment to store real medical records until durable, access-controlled document storage and appropriate security protections are configured.

---

## Future Improvements

- Persistent and secure document storage.
- Enhanced AI-assisted claim analysis.
- More detailed claim analytics.
- Improved reporting and monitoring.
- Additional automated testing.
- Expanded administrative workflows.

---

## Author

**Nikhilesh Tripathi**

GitHub: https://github.com/nikhilesh580

---

## Disclaimer

ClaimWise AI is an educational and demonstration project. Its preliminary analysis is not a substitute for professional medical, legal, or insurance advice. Final claim decisions remain with the relevant insurance provider.
