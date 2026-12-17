"""Prescription job state machine from §7.1."""

# Legal state transitions from §7.1
# (from_state, to_state) pairs that are legal
LEGAL_TRANSITIONS = {
    "pending_dispatch": {"queued"},
    "queued": {"processing"},
    "processing": {"completed", "retrying", "failed"},
    "retrying": {"queued"},
    "failed": set(),  # No outgoing transitions from failed (requeue is via ops endpoint)
}

# Requeue transition (ops endpoint)
REQUEUE_TRANSITION = "pending_dispatch"  # failed → pending_dispatch


def assert_legal(from_state: str, to_state: str) -> bool:
    """Check if a state transition is legal per §7.1."""
    if from_state == "failed" and to_state == REQUEUE_TRANSITION:
        return True  # Requeue is handled via ops endpoint, not regular state machine
    return to_state in LEGAL_TRANSITIONS.get(from_state, set())


# All 6 states
STATES = ["pending_dispatch", "queued", "processing", "retrying", "failed", "completed"]


def all_legal_pairs():
    """Get all legal (from, to) pairs."""
    pairs = []
    for from_state in STATES:
        for to_state in LEGAL_TRANSITIONS.get(from_state, set()):
            pairs.append((from_state, to_state))
    # Add requeue transition
    pairs.append(("failed", REQUEUE_TRANSITION))
    return pairs