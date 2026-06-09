import logging
import os
import sys
import json
from datetime import datetime

# Ensure logs directory exists before FileHandler
os.makedirs("logs", exist_ok=True)

# Setup basic logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join('logs', 'agent.log')),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

from config import config
from database.db import SessionLocal, init_db
from database.models import Job, Application
from parsers.resume_parser import parse_resume
from parsers.jd_parser import clean_jd_text, extract_emails
from agents.job_searcher import search_jobs
from agents.resume_tailor import tailor_resume
from agents.cover_letter import generate_cover_letter
from agents.recruiter_brain import should_apply
from agents.email_sender import send_application_email
from agents.reporter import send_daily_report
from generators.pdf_generator import generate_pdf
from llm.client import ollama_preflight_error

def run_daily_pipeline():
    logger.info("========================================")
    logger.info("Starting Daily Job Search Pipeline")
    logger.info("========================================")
    
    # 1. Initialize DB and Session
    init_db()
    db = SessionLocal()
    
    auto_applied = []
    manual_apply = []
    errors = []
    raw_jobs = []
    
    try:
        preflight = ollama_preflight_error()
        if preflight:
            for line in preflight.strip().splitlines():
                logger.error(line)
            errors.append(preflight)
            return

        # 2. Parse Base Resume
        resume_path = config.resume_path
        candidate_paths = []
        if getattr(config, "resume_external_path", None):
            candidate_paths.append(config.resume_external_path)
        # Helpful fallback for local runs: allow an absolute resume on Desktop without requiring env edits.
        candidate_paths.extend(
            [
                os.path.expanduser("~/Desktop/Dhanush_CV.pdf"),
                os.path.expanduser("~/Desktop/Dhanush_CV.docx"),
            ]
        )
        for p in candidate_paths:
            if p and os.path.exists(p):
                resume_path = p
                break

        if not resume_path or not os.path.exists(resume_path):
            error_msg = f"Base resume not found. Expected at {config.resume_path}" + (
                f" or RESUME_PATH={config.resume_external_path}" if getattr(config, "resume_external_path", None) else ""
            )
            logger.error(error_msg)
            errors.append(error_msg)
            return

        base_resume_text = parse_resume(resume_path)
        if not base_resume_text:
            error_msg = "Could not extract text from base resume."
            logger.error(error_msg)
            errors.append(error_msg)
            return
            
        # 3. Search for Jobs
        raw_jobs = search_jobs(config.roles_list, config.locations_list)
        logger.info(f"Retrieved {len(raw_jobs)} potential jobs.")
        
        # 4. Process each job
        applications_today = 0
        
        for idx, r_job in enumerate(raw_jobs):
            if applications_today >= config.apply_limit_per_day:
                logger.info(f"Reached daily application limit of {config.apply_limit_per_day}.")
                break
                
            # Check if job already exists by URL
            existing_job = db.query(Job).filter(Job.url == r_job['url']).first()
            if existing_job:
                logger.debug(f"Job already in DB, skipping: {r_job['url']}")
                continue
                
            logger.info(f"Processing new job: {r_job['title']} at {r_job['company']}")
            
            clean_jd = clean_jd_text(r_job['jd_text'])
            apply_url = r_job.get("apply_url") or r_job.get("url")
            emails = extract_emails(clean_jd)
            apply_email = emails[0] if emails else None
            
            # Tailor Resume via Claude
            logger.info(f"Tailoring resume for {r_job['company']}...")
            tailor_result = tailor_resume(clean_jd, base_resume_text)
            
            if not tailor_result:
                logger.warning("Tailoring failed, skipping job.")
                errors.append(f"Tailoring failed for {r_job['title']} at {r_job['company']}")
                continue
            if isinstance(tailor_result, dict) and tailor_result.get("error") == "anthropic_low_credits":
                errors.append("Anthropic API credits too low; stopping further tailoring for today.")
                break
                
            match_score = tailor_result.get('match_score_after', 0)
            match_score_before = tailor_result.get('match_score_before', None)
            tailored_text = tailor_result.get('tailored_resume', '')
            
            # Create Job record
            job = Job(
                title=r_job['title'],
                company=r_job['company'],
                location=r_job['location'],
                source=r_job['source'],
                url=r_job['url'],
                apply_url=apply_url,
                apply_email=apply_email,
                jd_text=clean_jd,
                match_score=match_score,
                match_score_before=match_score_before,
                keywords_added_json=json.dumps(tailor_result.get("keywords_added", [])),
                skills_gap_json=json.dumps(tailor_result.get("skills_gap", [])),
                recommendations_json=json.dumps(tailor_result.get("recommendations", [])),
                status="found"
            )
            db.add(job)
            db.commit()
            db.refresh(job)
            
            # Check if we should prepare tailored materials (recommended apply)
            if should_apply(match_score, job.company):
                logger.info(f"Match score {match_score} meets threshold. Preparing tailored materials.")
                
                # Generate PDFs
                safe_company = "".join(x for x in job.company if x.isalnum() or x in " -_").strip()
                safe_role = "".join(x for x in job.title if x.isalnum() or x in " -_").strip()[:60]
                resume_out_path = os.path.join(config.tailored_dir, f"tailored_resume_{safe_company}.pdf")
                cl_out_path = os.path.join(config.cover_letters_dir, f"cover_letter_{safe_company}.pdf")
                
                generate_pdf(tailored_text, resume_out_path)
                
                # Generate Cover Letter
                cl_text = generate_cover_letter(job.title, job.company, clean_jd, tailored_text)
                if cl_text:
                    generate_pdf(cl_text, cl_out_path)
                
                auto_send = bool(
                    getattr(config, "enable_auto_apply", False) and apply_email
                )

                if auto_send:
                    sent = send_application_email(
                        to_email=apply_email,
                        job_title=job.title,
                        company_name=job.company,
                        resume_path=resume_out_path,
                        cover_letter_path=cl_out_path,
                    )
                    app_record = Application(
                        job_id=job.id,
                        email_to=apply_email,
                        subject=f"Application for {job.title} — {config.my_name}",
                        resume_path=resume_out_path,
                        cover_letter_path=cl_out_path,
                        method="email",
                        status="sent" if sent else "failed",
                        error=None if sent else "SMTP send failed",
                    )
                    db.add(app_record)
                    job.status = "applied" if sent else "manual"
                    db.commit()

                    if sent:
                        auto_applied.append({"title": job.title, "company": job.company, "score": match_score, "url": job.url})
                        applications_today += 1
                    else:
                        manual_apply.append({"title": job.title, "company": job.company, "score": match_score, "url": apply_url or job.url})
                        applications_today += 1
                else:
                    if getattr(config, "enable_auto_apply", False) and not apply_email:
                        logger.warning(
                            "ENABLE_AUTO_APPLY is on but this listing has no application email in the JD — "
                            "cannot send SMTP. Apply via the portal URL or dashboard web-search buttons."
                        )
                    # Dashboard-only: tailored PDFs saved; you apply manually on LinkedIn / Naukri / company site.
                    job.status = "manual"
                    app_record = Application(
                        job_id=job.id,
                        email_to=apply_email,
                        resume_path=resume_out_path,
                        cover_letter_path=cl_out_path,
                        method="dashboard",
                        status="ready",
                    )
                    db.add(app_record)
                    db.commit()

                    manual_apply.append({"title": job.title, "company": job.company, "score": match_score, "url": apply_url or job.url})
                    applications_today += 1
                
            else:
                job.status = "skip"
                db.commit()
                
    except Exception as e:
        logger.error(f"Pipeline error: {e}")
        errors.append(str(e))
    finally:
        db.close()
        
    # 5. Send Report
    logger.info("Sending daily report...")
    send_daily_report(len(raw_jobs), auto_applied, manual_apply, errors)
    logger.info("Pipeline completed.")

if __name__ == "__main__":
    run_daily_pipeline()
