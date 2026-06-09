import logging
from config import config

logger = logging.getLogger(__name__)

def should_apply(match_score: int, company_name: str) -> bool:
    """
    Decides whether we should proceed with applying based on the config thresholds and blocklist.
    """
    if not match_score:
        return False
        
    if match_score < config.match_score_threshold:
        logger.info(f"Skipping {company_name}: Match score {match_score} is below threshold {config.match_score_threshold}.")
        return False
        
    if company_name.lower().strip() in config.blocklist_list:
        logger.info(f"Skipping {company_name}: Company is on the blocklist.")
        return False
        
    return True

def analyze_skills_gap(db_session) -> dict:
    """
    Analyzes historical data from the database to find frequent missing skills.
    This requires a more complex DB schema for full analytics, but for now we can 
    just query the DB if we stored the skills_gap JSON in the jobs table.
    We'll leave this as a stub that could query the DB in the future.
    """
    return {"status": "Not implemented fully yet, needs JSON column in DB"}
