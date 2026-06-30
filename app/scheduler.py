"""
scheduler.py
------------
BatchScheduler: bonus feature implementing scheduled batch processing.
Watches a configured "incoming" folder and automatically processes any
new PDF invoices dropped into it on a fixed interval, using APScheduler.
"""

from apscheduler.schedulers.background import BackgroundScheduler

from app.config import settings
from app.processor import InvoiceProcessor
from app.logger import activity_logger


class BatchScheduler:
    def __init__(self, interval_minutes: int = None):
        self.interval_minutes = interval_minutes or settings.BATCH_INTERVAL_MINUTES
        self.processor = InvoiceProcessor()
        self.scheduler = BackgroundScheduler()

    def _job(self):
        folder = settings.BATCH_FOLDER
        pdfs = list(folder.glob("*.pdf"))
        if not pdfs:
            return
        activity_logger.info(f"[Scheduler] Found {len(pdfs)} new file(s) in {folder}")
        results = self.processor.process_batch([str(p) for p in pdfs])
        for r, p in zip(results, pdfs):
            if r.success:
                # move processed file out of the watch folder to avoid reprocessing
                processed_dir = folder / "processed"
                processed_dir.mkdir(exist_ok=True)
                p.rename(processed_dir / p.name)

    def start(self):
        self.scheduler.add_job(
            self._job, "interval", minutes=self.interval_minutes, id="batch_invoice_job"
        )
        self.scheduler.start()
        activity_logger.info(
            f"Batch scheduler started: watching {settings.BATCH_FOLDER} every "
            f"{self.interval_minutes} minute(s)"
        )

    def stop(self):
        self.scheduler.shutdown()


if __name__ == "__main__":
    import time

    scheduler = BatchScheduler()
    scheduler.start()
    print(f"Watching {settings.BATCH_FOLDER} for new invoices. Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(5)
    except KeyboardInterrupt:
        scheduler.stop()
