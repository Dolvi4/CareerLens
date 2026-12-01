# CareerLens – AI Resume & Job Matching Assistant

CareerLens is a modular, AI-powered career assistance web application built with **Python** and **Streamlit**. Designed as a practical Data Science and Generative AI project, it helps students and job seekers measure how well their resume aligns with a target job description, identify missing skills, get AI-based resume and career recommendations, follow a personalized 4-week learning roadmap, and prepare for interviews.

> **Disclaimer:** CareerLens calculates an **estimated compatibility score** using transparent NLP and Machine Learning heuristics. It is **not** an official Applicant Tracking System (ATS) score and does not predict or guarantee job selection.

---

## Key Features

1. **Dashboard:** Displays live workspace metrics from the active session and SQLite history, an end-to-end workflow overview, recent saved activity, and actionable career tips.
2. **Resume Analyzer:** In-memory PDF text extraction using **PyMuPDF**, non-destructive text cleaning, contact/link detection (`Name`, `Email`, `Phone`, `LinkedIn`, `GitHub`, `Portfolio`), categorized skill extraction across 9 domains with alias support (`sklearn` → `Scikit-learn`), flexible section detection, completeness checks, and graceful handling of empty, corrupted, or scanned PDFs.
3. **Job Description Analyzer:** Extracts job title, required vs. preferred skills (with honest unspecified labeling when not separated), soft skills, responsibilities, educational qualifications, experience requirements, and important keywords.
4. **Hybrid Matching Engine:** Uses **Scikit-learn TF-IDF Vectorization + Cosine Similarity** combined with **Required Skill Overlap**:
   $$\text{Overall Match Score} = (0.70 \times \text{Required Skill Match \%}) + (0.30 \times \text{TF-IDF Text Similarity \%})$$
   Includes interactive **Plotly** charts, a live step-by-step score breakdown, and stale-state protection.
5. **Skill Gap Analysis:** Categorizes skills into Strong Match, Missing Required, Missing Preferred, and Additional Resume Skills, with Gemini-powered learning priority plans.
6. **AI Career Recommendations & Bullet Improver:** Integrates the **Google Gemini API** (`google-genai`) with PII redaction and strict anti-fabrication rules for resume feedback, bullet polishing, career advice, and a **4-Week Learning Roadmap**.
7. **Interview Preparation:** Generates personalized Technical, Project-Based, HR, and Skill Gap questions with difficulty levels, interviewer expectations, suggested answer structures, and regeneration support.
8. **Privacy-Preserving Analysis History (SQLite):** Persists analysis summaries (`analysis_id`, job title, timestamp, scores, skill comparisons, and optional AI outputs) in local SQLite without storing raw resume files, email addresses, or phone numbers.

---

## Technology Stack

| Layer | Technology |
| :--- | :--- |
| **UI & Charts** | Streamlit, Plotly, Custom CSS |
| **PDF Processing** | PyMuPDF (`pymupdf`) |
| **NLP & Machine Learning** | Dictionary/Regex NLP, Scikit-learn (`TfidfVectorizer`, `cosine_similarity`) |
| **Generative AI** | Google Gemini API (`google-genai`) |
| **Database & Config** | SQLite (`sqlite3`), `python-dotenv` |
| **Testing** | `pytest`, Streamlit `AppTest` |

---

## Project Structure

```text
CareerLens/
├── app.py                      # Main Streamlit entry point & sidebar router
├── requirements.txt            # Production & test dependencies
├── .env.example                # Environment variable template (GEMINI_API_KEY)
├── .gitignore                  # Excludes .env, __pycache__, and *.db files
├── .streamlit/
│   └── config.toml             # Light theme & sidebar navigation config
├── assets/
│   └── styles.css              # Custom SaaS styling
├── data/
│   └── skills_dictionary.json  # Categorized skills & aliases (9 categories)
├── modules/
│   ├── pdf_parser.py           # In-memory PyMuPDF extraction & validation
│   ├── skill_extractor.py      # Boundary-aware, alias-resolving skill matcher
│   ├── resume_parser.py        # Personal info, sections, education & summary
│   ├── job_parser.py           # JD sections, required vs. preferred skills
│   ├── matching_engine.py      # 70/30 skill overlap + TF-IDF cosine similarity
│   ├── ai_service.py           # Google Gemini client, prompts & PII redaction
│   └── database.py             # Privacy-preserving SQLite CRUD
├── pages/
│   ├── dashboard.py
│   ├── resume_analyzer.py
│   ├── job_matcher.py
│   ├── skill_gap.py
│   ├── recommendations.py
│   ├── interview_prep.py
│   ├── history.py
│   └── about.py
├── utils/
│   ├── constants.py
│   ├── helpers.py
│   └── text_processing.py
└── tests/
    └── test_careerlens.py      # Automated pytest suite across all modules
```

---

## Local Setup & Running

### 1. Prerequisites
- **Python 3.10+**
- A free Google Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey) (optional for Phases 2–4; required for Phase 5 AI features).

### 2. Create a Virtual Environment & Install Dependencies
On Windows (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

On macOS / Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure `.env`
Copy `.env.example` to `.env` in the project root and add your key:
```env
GEMINI_API_KEY=your_actual_google_gemini_api_key
```

### 4. Run the Application
```bash
streamlit run app.py
```
Open **http://localhost:8501** in your browser.

### 5. Run Automated Tests
```bash
pytest -v
```

---

## Deploying to Streamlit Community Cloud

1. Push this repository to **GitHub** (ensure `.env` and `data/*.db` are **not** committed — `.gitignore` excludes them automatically).
2. Go to [share.streamlit.io](https://share.streamlit.io) and click **New app**.
3. Select your repository, branch, and set **Main file path** to `app.py`.
4. Click **Advanced settings → Secrets** and add:
   ```toml
   GEMINI_API_KEY = "your_actual_google_gemini_api_key"
   ```
5. Click **Deploy**. Streamlit Community Cloud will install packages from `requirements.txt` and launch CareerLens.

> **Cloud Note:** Streamlit Community Cloud uses an ephemeral filesystem, so SQLite history persists during active container uptime and resets when the cloud container restarts or redeploys.

---

## Known Limitations
- **Scanned / Image-Only PDFs:** OCR (such as Tesseract) is intentionally omitted to keep deployment lightweight; scanned PDFs are detected and flagged cleanly.
- **Lexical Matching:** TF-IDF compares exact word/bigram overlap rather than deep semantic synonyms outside the skill dictionary.
- **Skill Dictionary Coverage:** Only skills and aliases listed in `data/skills_dictionary.json` are categorized as formal skill matches.
