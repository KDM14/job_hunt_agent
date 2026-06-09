import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import List

class Settings(BaseSettings):
    # LLM (free default: Ollama). Read by `llm/client.py` via os.getenv.
    # Keep here only so config validation doesn't fail on missing Anthropic keys.
    llm_backend: str = Field("ollama", env="LLM_BACKEND")
    ollama_url: str = Field("http://localhost:11434", env="OLLAMA_URL")
    ollama_model: str = Field("llama3.1:8b", env="OLLAMA_MODEL")
    
    # Email Config
    gmail_user: str = Field(..., env='GMAIL_USER')
    gmail_app_password: str = Field(..., env='GMAIL_APP_PASSWORD')
    report_email: str = Field(..., env='REPORT_EMAIL')
    
    # Personal Info
    my_name: str = Field(..., env='MY_NAME')
    my_email: str = Field(..., env='MY_EMAIL')
    my_phone: str = Field(..., env='MY_PHONE')
    my_linkedin: str = Field(..., env='MY_LINKEDIN')
    my_github: str = Field(..., env='MY_GITHUB')
    
    # Job Search Prefs
    target_roles: str = Field(..., env='TARGET_ROLES')
    target_locations: str = Field(..., env='TARGET_LOCATIONS')
    experience_years: str = Field("0-Fresher", env='EXPERIENCE_YEARS')
    min_salary: int = Field(0, env='MIN_SALARY')
    
    # App Logic
    apply_limit_per_day: int = Field(10, env='APPLY_LIMIT_PER_DAY')
    match_score_threshold: int = Field(65, env='MATCH_SCORE_THRESHOLD')
    blocklist_companies: str = Field("", env='BLOCKLIST_COMPANIES')
    enable_jobspy: bool = Field(False, env="ENABLE_JOBSPY")
    # When false (default): pipeline generates tailored PDFs only—no outbound application emails.
    enable_auto_apply: bool = Field(False, env="ENABLE_AUTO_APPLY")
    
    # System Paths
    data_dir: str = "data"
    tailored_dir: str = "data/tailored"
    cover_letters_dir: str = "data/cover_letters"
    resume_path: str = "data/my_resume.pdf"
    resume_external_path: str = Field("", env="RESUME_PATH")
    db_path: str = "sqlite:///database/jobs.db"

    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')

    @property
    def roles_list(self) -> List[str]:
        return [role.strip() for role in self.target_roles.split(",") if role.strip()]

    @property
    def locations_list(self) -> List[str]:
        return [loc.strip() for loc in self.target_locations.split(",") if loc.strip()]
        
    @property
    def blocklist_list(self) -> List[str]:
        return [c.strip().lower() for c in self.blocklist_companies.split(",") if c.strip()]

try:
    # We instantiate this so that if variables are missing, it crashes early with clear errors.
    config = Settings()
except Exception as e:
    # Print warning but don't crash yet so setup.sh can run database creation
    print(f"Configuration Warning: {e}")
    # Create a dummy config for initial setup if .env is missing/empty
    class DummySettings:
        def __getattr__(self, name):
            return None
    config = DummySettings()
