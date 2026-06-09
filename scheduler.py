import logging
import time
from apscheduler.schedulers.background import BackgroundScheduler
from main import run_daily_pipeline

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def start_scheduler():
    scheduler = BackgroundScheduler()
    
    # Run everyday at 08:00 AM
    scheduler.add_job(run_daily_pipeline, 'cron', hour=8, minute=0)
    
    scheduler.start()
    logger.info("Scheduler started. The Job Search Agent will run daily at 08:00 AM.")
    
    try:
        # Keep the main thread alive
        while True:
            time.sleep(2)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        logger.info("Scheduler stopped.")

if __name__ == "__main__":
    start_scheduler()
