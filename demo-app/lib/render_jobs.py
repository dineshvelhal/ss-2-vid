"""Make videos in the background, so that changing pages doesn't stop them."""
import logging
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import ss2vid
import streamlit as st

from lib.projects import fingerprint

LOG = logging.getLogger(__name__)


@dataclass
class Job:
    config: Path
    status: Literal["running", "done", "failed", "cancelled"] = "running"
    stage: str = "voice"
    fraction: float = 0.0  # of the current stage
    result: ss2vid.RenderResult | None = None
    error: str | None = None
    files: tuple = ()  # the fingerprint of the project as it was rendered
    stop: threading.Event = field(default_factory=threading.Event, repr=False)


class RenderJobs:
    """Runs one render at a time and remembers the latest."""

    def __init__(self):
        self._lock = threading.Lock()
        self._job: Job | None = None

    def latest(self) -> Job | None:
        return self._job

    def start(self, config: Path) -> Job:
        with self._lock:
            if self._job and self._job.status == "running":
                raise RuntimeError("A video is already being made.")
            job = self._job = Job(config)
        # The thread must never call Streamlit: it belongs to no browser session.
        threading.Thread(target=self._run, args=(job,), name="render", daemon=True).start()
        return job

    def cancel(self) -> None:
        if self._job:
            self._job.stop.set()

    @staticmethod
    def _run(job: Job) -> None:
        def report(stage: str, fraction: float) -> None:
            job.stage, job.fraction = stage, fraction

        # The status is set last: it tells the page that everything else is ready.
        try:
            project = ss2vid.load(job.config)
            job.files = fingerprint(job.config, project)
            job.result = ss2vid.render(project, on_progress=report, should_cancel=job.stop.is_set)
            job.status = "done"
        except ss2vid.RenderCancelled:
            job.status = "cancelled"
        except ss2vid.Ss2vidError as e:
            job.error = str(e)
            job.status = "failed"
        except BaseException as e:
            LOG.exception("Render failed")
            job.error = f"Something unexpected went wrong ({type(e).__name__}: {e}). The app's log has the details."
            job.status = "failed"


@st.cache_resource
def get_jobs() -> RenderJobs:
    """Shared by every session of this app."""
    return RenderJobs()
