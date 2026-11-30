import logging
import threading
from typing import Optional

from app.infrastructure.database.analytics_repo_impl import AnalyticsRepositorySQL

logger = logging.getLogger(__name__)

_stop_event = threading.Event()
_thread: Optional[threading.Thread] = None
_INTERVAL_SECONDS = 24 * 60 * 60


def start_data_retention_scheduler() -> None:
    global _thread
    if _thread and _thread.is_alive():
        return
    _stop_event.clear()
    _thread = threading.Thread(target=_run_scheduler, name="data-retention-daily-cleanup", daemon=True)
    _thread.start()


def stop_data_retention_scheduler() -> None:
    _stop_event.set()


def _purge() -> None:
    counts = AnalyticsRepositorySQL().purge_expired_research_data()
    logger.info("Retention cleanup completed: %s", counts)


def _run_scheduler() -> None:
    while not _stop_event.is_set():
        try:
            _purge()
        except Exception as exc:
            logger.warning("Retention cleanup failed: %s", exc)
        if _stop_event.wait(_INTERVAL_SECONDS):
            return
