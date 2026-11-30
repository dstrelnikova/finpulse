from app.application.services import data_retention_scheduler


def test_scheduler_runs_cleanup_immediately_after_start_or_restart(monkeypatch):
    calls = []

    class StopAfterOneWait:
        def __init__(self):
            self.waited = False

        def is_set(self):
            return False

        def wait(self, seconds):
            assert seconds == data_retention_scheduler._INTERVAL_SECONDS
            self.waited = True
            return True

    stop_event = StopAfterOneWait()
    monkeypatch.setattr(data_retention_scheduler, "_stop_event", stop_event)
    monkeypatch.setattr(data_retention_scheduler, "_purge", lambda: calls.append("purge"))

    data_retention_scheduler._run_scheduler()

    assert calls == ["purge"]
    assert stop_event.waited
