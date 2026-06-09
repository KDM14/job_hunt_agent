# Autonomous IT Job Search Agent

A fully autonomous, AI-powered agent that runs daily to find relevant IT jobs, tailor your resume to the specific job description using Claude (Anthropic), generate a personalized cover letter, and (optionally) email applications on your behalf.

## Features

- **Daily Job Scraping**: Uses `jobspy` to scrape LinkedIn, Indeed, and Glassdoor for your specific target roles and locations.
- **AI Resume Tailoring**: Leverages Claude 3.5 Sonnet to rewrite your base resume, adding relevant keywords from the JD and scoring the match.
- **PDF Generation**: Automatically converts your tailored resume and dynamically generated cover letter into clean PDF formats.
- **Automated Applications**: Can send application emails automatically via Gmail SMTP for jobs that accept email submissions. (Defaults to flagging ATS portals for manual review).
- **Daily Reporting**: Sends a summary email every day with jobs found, matched, and applied to.

## Setup Instructions

### Prerequisites
- Python 3.11+
- Anthropic API Key (for Claude)
- Gmail account with an App Password enabled (for sending emails/reports)
- Your base resume in PDF format

### Step-by-Step Guide

1. **Run Setup Script**
   Open your terminal and run:
   ```bash
   bash setup.sh
   ```
   This will create a virtual environment, install all dependencies, install Playwright browsers, create necessary folders, and initialize the SQLite database.

2. **Configure Environment Variables**
   The setup script created a `.env` file for you based on `.env.example`. Open the `.env` file and fill in all your details:
   - `ANTHROPIC_API_KEY`: Your API key from Anthropic console.
   - `GMAIL_USER`: Your Gmail address.
   - `GMAIL_APP_PASSWORD`: Your 16-character Google App Password (search "App Passwords" in your Google Account security settings).
   - Fill in your personal details, target roles, locations, etc.

3. **Add Your Base Resume**
   Place your current resume PDF inside the `data/` folder and name it exactly:
   ```
   data/my_resume.pdf
   ```

## Usage

### Run Manually (Testing)
To test the pipeline and do a one-off run immediately:
```bash
source venv/bin/activate
python main.py
```

### Run Daily Automatically (Scheduler)
To keep the agent running in the background so it executes every day at 8:00 AM:
```bash
source venv/bin/activate
python scheduler.py
```

## Viewing Database & Output
- Generated Resumes: `data/tailored/`
- Generated Cover Letters: `data/cover_letters/`
- Logs: `logs/agent.log`
- Database: You can view `database/jobs.db` using any SQLite viewer (like DBeaver or SQLite Browser).

## Dashboard (Manual Apply + Downloads)
Run the local dashboard to review jobs, open apply links, download the tailored resume/cover letter, and update statuses:

```bash
source venv/bin/activate
streamlit run dashboard.py
```

## Troubleshooting

- **No Jobs Found**: Job boards frequently change their HTML structure or implement rate-limiting. `jobspy` handles most of this, but if it fails, try running the script again later, or broaden your search terms in the `.env` file.
- **Claude API Errors**: Ensure your Anthropic account has billing set up and sufficient credits.
- **Email Errors**: If you get SMTP authentication errors, double-check that you generated an App Password specifically for this script and that 2-Step Verification is enabled on your Google account.
