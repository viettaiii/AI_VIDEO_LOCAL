"""In-process background task runner. Swap behind this interface if a process pool is ever needed."""

import logging
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

log = logging.getLogger(__name__)


class TaskRunner:
    def __init__(self, max_workers: int = 1):
        self._pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="task")
        self._cancel: dict[str, threading.Event] = {}
        self._lock = threading.Lock()

    def submit(self, task_id: str, fn: Callable[[threading.Event], None]) -> None:
        event = threading.Event()
        with self._lock:
            self._cancel[task_id] = event

        def _run() -> None:
            try:
                fn(event)
            except Exception:  # job functions record their own failures; this is a last resort
                log.exception("Unhandled error in task %s", task_id)
            finally:
                with self._lock:
                    self._cancel.pop(task_id, None)

        self._pool.submit(_run)

    def request_cancel(self, task_id: str) -> bool:
        with self._lock:
            event = self._cancel.get(task_id)
        if event is None:
            return False
        event.set()
        return True

    def shutdown(self) -> None:
        with self._lock:
            for e in self._cancel.values():
                e.set()
        self._pool.shutdown(wait=True, cancel_futures=True)
