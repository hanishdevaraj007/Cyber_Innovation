"""
Daily Digest Scheduler
Sends daily summary emails to all companies
Can be run as a cron job or scheduled task
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from models import Company
from email_service import EmailService
from datetime import datetime
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def send_all_digests():
    """Send daily digest to all active companies"""
    with app.app_context():
        email_service = EmailService(app)
        
        if not email_service.enabled:
            logger.warning("Email service is disabled. Configure SMTP settings in .env file.")
            return
        
        # Get all active companies
        companies = Company.query.filter_by(is_active=True).all()
        
        logger.info(f"Starting daily digest for {len(companies)} companies")
        
        success_count = 0
        failure_count = 0
        
        for company in companies:
            logger.info(f"Processing company: {company.name} (ID: {company.id})")
            
            try:
                success = email_service.send_daily_digest(company.id)
                
                if success:
                    success_count += 1
                    logger.info(f"✅ Digest sent successfully for {company.name}")
                else:
                    failure_count += 1
                    logger.warning(f"❌ Failed to send digest for {company.name}")
                    
            except Exception as e:
                failure_count += 1
                logger.error(f"❌ Error sending digest for {company.name}: {e}")
        
        logger.info(f"\nDaily digest complete:")
        logger.info(f"  Success: {success_count}/{len(companies)}")
        logger.info(f"  Failures: {failure_count}/{len(companies)}")
        
        return success_count, failure_count


def main():
    """Main entry point"""
    logger.info("="*60)
    logger.info("SafeMode Daily Digest Scheduler")
    logger.info(f"Run time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("="*60)
    
    success_count, failure_count = send_all_digests()
    
    if failure_count == 0:
        logger.info("\n🎉 All digests sent successfully!")
        sys.exit(0)
    else:
        logger.warning(f"\n⚠️  Some digests failed ({failure_count} failures)")
        sys.exit(1)


if __name__ == '__main__':
    main()
