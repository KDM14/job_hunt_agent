import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
import os
import logging
from config import config

logger = logging.getLogger(__name__)

def send_application_email(to_email: str, job_title: str, company_name: str, resume_path: str, cover_letter_path: str) -> bool:
    """
    Sends an email application via Gmail SMTP.
    """
    if not config.gmail_user or not config.gmail_app_password:
        logger.error("Gmail credentials are not configured.")
        return False
        
    subject = f"Application for {job_title} — {config.my_name}"
    
    # Very basic plain text fallback or body
    body = f"Hi Hiring Team at {company_name},\n\nI am writing to apply for the {job_title} position. Please find my tailored resume and cover letter attached.\n\nBest regards,\n{config.my_name}\n{config.my_phone}\n{config.my_linkedin}"

    msg = MIMEMultipart()
    msg['From'] = config.gmail_user
    msg['To'] = to_email
    msg['Subject'] = subject
    
    # BCC yourself
    msg['Bcc'] = config.gmail_user

    msg.attach(MIMEText(body, 'plain'))

    # Attach Resume
    if os.path.exists(resume_path):
        with open(resume_path, "rb") as f:
            part = MIMEApplication(f.read(), Name=os.path.basename(resume_path))
            part['Content-Disposition'] = f'attachment; filename="{os.path.basename(resume_path)}"'
            msg.attach(part)
    else:
        logger.error(f"Resume not found at {resume_path}")
        return False

    # Attach Cover Letter
    if os.path.exists(cover_letter_path):
        with open(cover_letter_path, "rb") as f:
            part = MIMEApplication(f.read(), Name=os.path.basename(cover_letter_path))
            part['Content-Disposition'] = f'attachment; filename="{os.path.basename(cover_letter_path)}"'
            msg.attach(part)
    else:
        logger.error(f"Cover letter not found at {cover_letter_path}")
        return False

    try:
        server = smtplib.SMTP_SSL('smtp.gmail.com', 465)
        server.login(config.gmail_user, config.gmail_app_password)
        # to_addrs should be a list containing To and Bcc
        server.send_message(msg, to_addrs=[to_email, config.gmail_user])
        server.quit()
        logger.info(f"Successfully sent application email to {to_email} for {company_name}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email to {to_email}: {e}")
        return False
