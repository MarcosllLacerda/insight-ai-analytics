"""In-memory tracking for bounded upload batches in a single API process."""
import threading
from dataclasses import dataclass, field

from . import store


class ImportCancelled(ValueError):
    def __init__(self):
        super().__init__("Importação cancelada.")


@dataclass
class ImportJob:
    total: int
    completed: int = 0
    filename: str = ""
    stage: str = "reading"
    cancelled: threading.Event = field(default_factory=threading.Event)
    publication: threading.Lock = field(default_factory=threading.Lock)

    def check(self):
        if self.cancelled.is_set():
            raise ImportCancelled()

    def publish(self, *args):
        with self.publication:
            self.check()
            return store.save_frame(*args)

    def cancel(self):
        with self.publication:
            self.cancelled.set()

    def snapshot(self):
        return {"total": self.total, "completed": self.completed, "filename": self.filename,
                "stage": "cancelled" if self.cancelled.is_set() else self.stage}


LOCK = threading.Lock()
ACTIVE = {}


def register(workspace, run_id, total):
    job = ImportJob(total)
    with LOCK:
        if len(ACTIVE) >= 2:
            raise ValueError("Há dois lotes em processamento. Tente novamente em instantes.")
        if (workspace, run_id) in ACTIVE:
            raise ValueError("Identificador de importação já em uso.")
        ACTIVE[workspace, run_id] = job
    return job


def find(workspace, run_id):
    with LOCK:
        return ACTIVE.get((workspace, run_id))


def finish(workspace, run_id):
    with LOCK:
        ACTIVE.pop((workspace, run_id), None)
