import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import logging
from config import config

logger = logging.getLogger(__name__)

def send_daily_report(jobs_found: int, auto_applied: list, manual_apply: list, errors: list) -> bool:
    """
    Sends a daily summary report via email.
    """
    if not config.gmail_user or not config.gmail_app_password or not config.report_email:
        logger.error("Email credentials or report email not configured.")
        return False
        
    subject = "Daily IT Job Search Agent Report"
    
    body = f"Hello {config.my_name},\n\nHere is your daily job search report:\n\n"
    body += f"Total jobs found today: {jobs_found}\n\n"
    
    body += f"--- Auto-Applied ({len(auto_applied)}) ---\n"
    for job in auto_applied:
        body += f"- {job['title']} at {job['company']} (Score: {job['score']})\n"
        
    body += f"\n--- Manual Action Required ({len(manual_apply)}) ---\n"
    for job in manual_apply:
        body += f"- {job['title']} at {job['company']} (Score: {job['score']})\n  Link: {job['url']}\n"
        
    if errors:
        body += f"\n--- Errors encountered ---\n"
        for error in errors:
            body += f"- {error}\n"
            
    body += "\nBest,\nYour Job Search Agent"

    msg = MIMEMultipart()
    msg['From'] = config.gmail_user
    msg['To'] = config.report_email
    msg['Subject'] = subject

    msg.attach(MIMEText(body, 'plain'))

    try:
        server = smtplib.SMTP_SSL('smtp.gmail.com', 465)
        server.login(config.gmail_user, config.gmail_app_password)
        server.send_message(msg)
        server.quit()
        logger.info("Successfully sent daily report.")
        return True
    except Exception as e:
        logger.error(f"Failed to send daily report: {e}")
        return False
