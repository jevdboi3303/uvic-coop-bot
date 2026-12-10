# UVic Co-op Bot

A local Mac app that automates the grunt work of UVic co-op applications. It scrapes job postings from the LearningInMotion portal, lets you review and approve them in a dashboard, then generates a tailored cover letter and resume PDF for each approved job — ready for you to apply manually.

---

## How it works

1. **Scrape** — Opens your browser and scrapes all current job postings after you sign in (UVic SSO + Duo MFA)
2. **Review** — Browse jobs in a React dashboard, approve or reject each one
3. **Generate** — Runs each approved job through a local LLM (Ollama) to write a tailored cover letter and resume PDF
4. **Apply** — Open the generated folder for each job and apply manually using the ready-to-go documents

No credentials are stored. No automated form submission. You stay in control of every application.

---

## Stack

| Layer | Tech |
|---|---|
| Backend | FastAPI + SQLite (SQLAlchemy) |
| Frontend | React + Vite + TypeScript + Tailwind CSS |
| Browser automation | Playwright (connects to your real browser via CDP) |
| LLM | Ollama — `llama3.2:3b` running locally |
| PDF generation | reportlab |

---

## Prerequisites

- **macOS** (tested on Apple Silicon)
- **Python 3.11** — `brew install python@3.11`
- **Node.js 18+** — `brew install node`
- **Ollama** — download from [ollama.ai](https://ollama.ai)
- **Dia or Chrome browser** for portal login

---

## Setup

```bash
git clone https://github.com/jevdboi3303/uvic-coop-bot
cd uvic-coop-bot
chmod +x setup.sh
./setup.sh
```

This installs Python dependencies, Playwright's Chromium, frontend packages, and pulls the `llama3.2:3b` model.

---

## Running

Open **three terminals**:

**Terminal 1 — Ollama:**
```bash
ollama serve
```

**Terminal 2 — Backend:**
```bash
cd backend
source .venv/bin/activate
uvicorn main:app --reload
```

**Terminal 3 — Frontend:**
```bash
cd frontend
npm run dev
```

Then open **http://localhost:3000**

---

## First-time setup in the app

### 1. Launch your browser with remote debugging

The scraper connects to your real browser so UVic SSO doesn't flag it as a bot.

**Quit your browser completely**, then relaunch with the debug port:

**Dia:**
```bash
'/Applications/Dia.app/Contents/MacOS/Dia' --remote-debugging-port=9222
```

**Chrome:**
```bash
open -na "Google Chrome" --args --remote-debugging-port=9222
```

### 2. Fill in your profile

Go to the **Profile** page and fill in:
- Your name, email, UVic NetLink ID
- Skills (comma-separated)
- A short professional summary
- Your resume content (paste the full text — this is what the LLM uses to tailor your documents)

Upload your transcript PDF if required by jobs.

### 3. Scrape jobs

Click **Scrape Jobs** on the Jobs page. A new tab will open in your browser — sign in to the UVic portal as normal (SSO + Duo MFA). The scraper runs automatically once you're logged in.

### 4. Review and approve

Browse the scraped jobs. Click **Approve** on the ones you want to apply for, **Reject** the rest.

### 5. Generate documents

Go to the **Documents** page and click **Generate Docs**. For each approved job, the app generates:

```
data/applications/{job_id}_{company}/
├── cover_letter_job_{id}.pdf   ← tailored cover letter
├── resume_job_{id}.pdf         ← tailored resume
└── job_info.txt                ← deadline, apply URL, file list
```

Click the folder icon next to any ready job to open it in Finder.

### 6. Apply

Open each job folder and apply manually using the generated documents. The `job_info.txt` has the deadline and direct apply URL.

---

## Project structure

```
uvic-coop-bot/
├── backend/
│   ├── ai/
│   │   ├── cover_letter.py     # Ollama cover letter generation
│   │   ├── resume.py           # Ollama resume tailoring
│   │   └── pdf_utils.py        # reportlab PDF templates
│   ├── automation/
│   │   ├── browser.py          # CDP browser connection
│   │   ├── scraper.py          # LearningInMotion scraper
│   │   └── applicator.py       # Document packager
│   ├── routers/
│   │   ├── jobs.py
│   │   ├── applications.py
│   │   └── profile.py
│   ├── database.py
│   ├── main.py
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── pages/
│       │   ├── Dashboard.tsx
│       │   ├── Jobs.tsx
│       │   ├── Applications.tsx
│       │   └── Profile.tsx
│       └── api.ts
└── setup.sh
```

---

## Notes

- The LLM runs entirely locally — nothing leaves your machine
- Generated documents are saved to `backend/data/` which is gitignored
- The browser debug port (9222) only needs to be open while scraping; close it after
- `llama3.2:3b` is fast but small — richer profile content (more resume detail) produces better output
