"""Admit investigation requests and coordinate billing and freight workers."""
import logging
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import BoundedSemaphore

from src.agents.specialists import specialist
from src.ml.cutoff_risk import priority
from src.observability import agent_activity
from src.pipeline.checks import reconcile

LOG = logging.getLogger("uvicorn.error")
RUN_SLOTS = BoundedSemaphore(4)
WORKERS = ThreadPoolExecutor(max_workers=8, thread_name_prefix="shipment-agent")


class CapacityExceeded(Exception):
    pass


@contextmanager
def investigation_slot():
    if not RUN_SLOTS.acquire(blocking=False):
        LOG.info("investigation admission=busy")
        raise CapacityExceeded
    try:
        yield
    finally:
        RUN_SLOTS.release()


def tracked_specialist(activity, domain, checks, snapshot, focus):
    agent_activity.mark(activity, domain, "Working")
    try:
        report = specialist(domain, checks, snapshot, focus)
    except Exception:
        agent_activity.mark(activity, domain, "Failed")
        raise
    status = "Completed"
    if report["warning"]:
        status = "Completed with local fallback"
    elif not report["facts"]:
        status = "Completed · no open checks"
    agent_activity.mark(activity, domain, status)
    report["status"] = status
    return report


def investigate(s, focus, revision=None):
    with investigation_slot():
        checks = reconcile(s)
        risk = priority(s)
        s = {**s, "_triage": risk["probability_open_at_cutoff"]}
        domains = ("freight", "billing") if focus == "freight" else ("billing", "freight")
        activity = agent_activity.begin(revision or s["source_version"], domains)
        tasks = [WORKERS.submit(tracked_specialist, activity, domain, checks, s, focus) for domain in domains]
        try:
            reports = [task.result() for task in tasks]
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()
        return {"checks": checks, "risk": risk, "agents": reports,
                "facts": [fact for report in reports for fact in report["facts"]],
                "engine": " / ".join(dict.fromkeys(report["engine"] for report in reports)),
                "warning": " ".join(report["agent"] + ": " + report["warning"] for report in reports if report["warning"])}
