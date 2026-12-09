"""Bounded provider-reported step observations, without assuming cache semantics."""

import hashlib
import json
import re
import uuid


def record_step(connection, task_id, attempt_id, part):
    """Store numeric fields only; duplicate identified parts are ignored."""
    if not isinstance(part, dict):
        return
    identifier = part.get("partID", part.get("id"))
    identified = isinstance(identifier, str) and bool(
        re.fullmatch(r"[A-Za-z0-9_-]{1,128}", identifier)
    )
    # Provider-supplied identifiers are untrusted and may contain sensitive text.
    event_key = (
        hashlib.sha256(identifier.encode()).hexdigest()
        if identified
        else uuid.uuid4().hex
    )
    if (
        identified
        and connection.execute(
            "SELECT 1 FROM usage_steps WHERE task_id=? AND event_key=?",
            (task_id, identifier),
        ).fetchone()
    ):
        return
    usage = {}
    tokens = part.get("tokens")
    if isinstance(tokens, dict):
        for key in ("input", "output", "reasoning"):
            value = tokens.get(key)
            if type(value) is int and 0 <= value < 10**15:
                usage[key] = value
        cache = tokens.get("cache")
        if isinstance(cache, dict):
            for key in ("read", "write"):
                value = cache.get(key)
                if type(value) is int and 0 <= value < 10**15:
                    usage["cache_" + key] = value
    cost = part.get("cost")
    if type(cost) in (int, float) and 0 <= cost < 1e12:
        usage["reported_cost"] = cost
    connection.execute(
        "INSERT OR IGNORE INTO usage_steps VALUES (?,?,?,?,?)",
        (task_id, attempt_id, event_key, int(identified), json.dumps(usage)),
    )


_FIELDS = (
    "input",
    "output",
    "reasoning",
    "cache_read",
    "cache_write",
    "reported_cost",
)


def _aggregate(samples, complete):
    values = {}
    for key in _FIELDS:
        if complete and all(key in item for item in samples):
            values[key] = {
                "value": sum(item[key] for item in samples),
                "observed_complete": True,
            }
        else:
            values[key] = {"value": None, "observed_complete": False}
    values["estimated_cost"] = {"value": None, "observed_complete": False}
    values["subscription_usage"] = {"value": None, "observed_complete": False}
    return values


def summary(connection, task_id):
    rows = connection.execute(
        "SELECT identified,attempt_id,usage FROM usage_steps WHERE task_id=? ORDER BY rowid LIMIT 10001",
        (task_id,),
    ).fetchall()
    if not rows:
        return {
            "observed_steps": None,
            "identified_steps": None,
            "observed_step_sums": None,
            "last_step_usage": None,
            "aggregate": None,
            "observed_attempts": None,
            "complete": False,
            "semantics": "unknown",
            "estimated_cost": None,
            "subscription_usage": None,
            "unknown": list(_FIELDS) + ["estimated_cost", "subscription_usage"],
        }
    complete_ids = len(rows) <= 10000 and all(row[0] for row in rows)
    samples = [json.loads(row[2]) for row in rows[:10000]]
    attempts = {row[1] for row in rows[:10000]}
    sums = {
        key: sum(item[key] for item in samples)
        if complete_ids and all(key in item for item in samples)
        else None
        for key in _FIELDS
    }
    missing = [key for key in _FIELDS if sums[key] is None]
    return {
        "observed_steps": len(samples),
        "identified_steps": sum(1 for row in rows[:10000] if row[0]),
        "observed_step_sums": sums,
        "last_step_usage": samples[-1] if samples else None,
        "aggregate": _aggregate(samples, complete_ids),
        "observed_attempts": len(attempts),
        "complete": False,
        "semantics": "unverified; observed fields may overlap or omit steps",
        "estimated_cost": None,
        "subscription_usage": None,
        "unknown": missing + ["estimated_cost", "subscription_usage"],
    }
