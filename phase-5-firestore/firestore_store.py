"""Reusable Firestore store for chat sessions & messages (Phase 5)."""

from __future__ import annotations

import datetime
import random
import time


def _utcnow() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def create_session(db, session_id: str) -> None:
    """Create (or reset) a session document with a zeroed message counter (provided)."""
    db.collection("sessions").document(session_id).set(
        {"id": session_id, "created_at": _utcnow(), "message_count": 0}
    )


def _apply(transaction, session_ref, msg_ref, role: str, text: str, now: str) -> str:
    """Transaction body: append the message AND bump the session counter, atomically."""
    snap = session_ref.get(transaction=transaction)
    data = snap.to_dict() if getattr(snap, "exists", False) else None
    count = (data or {}).get("message_count", 0)

    transaction.set(msg_ref, {"role": role, "text": text, "created_at": now})
    if data is not None:
        transaction.update(session_ref, {"message_count": count + 1})
    else:
        transaction.set(
            session_ref,
            {"id": session_ref.id, "created_at": now, "message_count": 1},
            merge=True,
        )
    return msg_ref.id


def run_in_transaction(db, func, *, rounds: int = 6):
    """Run ``func(transaction)`` in a Firestore transaction — works on real + fake (provided)."""
    txn = db.transaction()
    if getattr(txn, "_fake", False):
        return func(txn)
    from google.api_core import exceptions as gexc  # imported lazily so offline tests need no GCP deps
    from google.cloud import firestore

    delay = 0.05
    for attempt in range(rounds):
        try:
            return firestore.transactional(func)(txn)
        except (gexc.Aborted, ValueError) as exc:
            gave_up = isinstance(exc, gexc.Aborted) or "Failed to commit transaction" in str(exc)
            if not gave_up or attempt == rounds - 1:
                raise
            time.sleep(delay + random.uniform(0, delay))
            delay = min(delay * 2, 2.0)
            txn = db.transaction()


def send_message(db, session_id: str, role: str, text: str, now: str | None = None) -> str:
    """Atomically append a message to a session and increment its counter. Returns message id."""
    now = now or _utcnow()
    session_ref = db.collection("sessions").document(session_id)
    msg_ref = session_ref.collection("messages").document()
    return run_in_transaction(db, lambda t: _apply(t, session_ref, msg_ref, role, text, now))


def get_session(db, session_id: str) -> dict | None:
    """Return the session document, or None if it doesn't exist (provided)."""
    return db.collection("sessions").document(session_id).get().to_dict()


def list_messages(db, session_id: str) -> list[dict]:
    """Return all messages in a session (provided)."""
    coll = db.collection("sessions").document(session_id).collection("messages")
    return [snap.to_dict() for snap in coll.stream()]
