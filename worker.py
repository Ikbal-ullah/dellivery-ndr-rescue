"""The night shift: finds new failed deliveries and finishes anything left half done.

Everything it needs is in the database, so after a restart it simply carries on.
"""

import logging
import os
import threading

import agent
import db
import writes

log = logging.getLogger("rescue")

TICK_SECONDS = 15
PAGE_GAP_SECONDS = 4  # and we also wait while chats need the TMS: customers come first
LONGEST_WAITS = 7  # but never over 28 seconds a page: 40 pages must fit in the 30-minute target
SWEEP_GAP_SECONDS = 120
REMIND_AFTER = os.environ.get("REMIND_AFTER_HOURS", "4") + " hours"
GIVE_UP_AFTER = os.environ.get("GIVE_UP_AFTER_HOURS", "12") + " hours"

_stop = threading.Event()


def start():
    _stop.clear()
    for job, gap in ((find_new, SWEEP_GAP_SECONDS), (tidy_up, TICK_SECONDS)):
        threading.Thread(target=_repeat, args=(job, gap), daemon=True).start()


def stop():
    _stop.set()


def _repeat(job, gap):
    while not _stop.is_set():
        try:
            job()
        except Exception as error:  # one bad round must not end the night shift
            log.error("%s failed: %s", job.__name__, type(error).__name__)
        _stop.wait(gap)


def find_new():
    """Pipeline step 1. We ask the TMS ourselves, because its webhook sometimes drops events."""
    client = writes.client_for(0)
    for number, ndr in enumerate(client.list_ndrs(), start=1):
        known = db.row("SELECT 1 AS ok FROM conversations WHERE tenant_id = 0 AND ndr_id = %s",
                       ndr["ndr_id"])
        if not known:
            agent.open_chat(0, ndr, "live")
        if number % 50 == 0:  # the end of a page
            for _ in range(LONGEST_WAITS):
                if _stop.wait(PAGE_GAP_SECONDS):
                    return
                if not client.is_busy():
                    break


def tidy_up():
    """Unanswered messages, unfinished bookings, reminders, then handing over to the desk."""
    jobs = [
        (agent.finish_message, "SELECT * FROM messages WHERE NOT handled"
                               " AND at < now() - interval '30 seconds' ORDER BY id LIMIT 20"),
        (agent.finish_write, "SELECT * FROM writes WHERE status = 'pending'"
                             " AND created_at < now() - interval '30 seconds' ORDER BY id LIMIT 20"),
        (agent.give_to_ops, "SELECT * FROM conversations WHERE status = 'waiting' AND source = 'live'"
                            f" AND reminded_at < now() - interval '{GIVE_UP_AFTER}' LIMIT 100"),
        (agent.remind, "SELECT * FROM conversations WHERE status = 'waiting' AND source = 'live'"
                       " AND reminded_at IS NULL AND NOT human"
                       f" AND opened_at < now() - interval '{REMIND_AFTER}' ORDER BY opened_at LIMIT 3"),
    ]
    for job, waiting in jobs:
        for item in db.rows(waiting):
            try:
                job(item)
            except Exception as error:  # one bad chat must not block the others
                log.error("%s failed: %s", job.__name__, type(error).__name__)
