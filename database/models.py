from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Float
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(255), nullable=False)
    company = Column(String(255), nullable=False)
    location = Column(String(255))
    source = Column(String(50))
    url = Column(String(1024), unique=True, nullable=False)
    apply_url = Column(String(1024), nullable=True)
    apply_email = Column(String(255), nullable=True)
    jd_text = Column(Text)
    found_date = Column(DateTime, default=datetime.utcnow)
    match_score = Column(Float, nullable=True)
    match_score_before = Column(Float, nullable=True)
    status = Column(String(50), default="found") # found, applied, manual, skip

    # Store structured AI outputs (JSON serialized as text for SQLite portability)
    keywords_added_json = Column(Text, nullable=True)
    skills_gap_json = Column(Text, nullable=True)
    recommendations_json = Column(Text, nullable=True)
    
    application = relationship("Application", back_populates="job", uselist=False)

    def __repr__(self):
        return f"<Job {self.id}: {self.title} at {self.company}>"

class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey('jobs.id'), nullable=False)
    sent_at = Column(DateTime, default=datetime.utcnow)
    email_to = Column(String(255))
    subject = Column(String(255))
    resume_path = Column(String(1024))
    cover_letter_path = Column(String(1024))
    method = Column(String(50)) # email, portal
    status = Column(String(50), default="queued")  # queued, sent, failed
    error = Column(Text, nullable=True)
    
    job = relationship("Job", back_populates="application")

    def __repr__(self):
        return f"<Application {self.id} for Job {self.job_id}>"
