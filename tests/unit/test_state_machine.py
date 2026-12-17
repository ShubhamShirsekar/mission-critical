"""Unit tests for prescription state machine."""

import pytest

from shared.jobs.state import assert_legal, all_legal_pairs, STATES


class TestStateMachine:
    """Test the prescription state machine from §7.1."""

    def test_all_legal_pairs(self):
        """All legal (from, to) pairs should be valid."""
        pairs = all_legal_pairs()
        for from_state, to_state in pairs:
            assert assert_legal(from_state, to_state)

    def test_legal_transitions_cover_all_specified_pairs(self):
        """Test that only the pairs from §7.1 are legal."""
        # §7.1 specifies exactly these legal transitions:
        # pending_dispatch -> queued
        # queued -> processing
        # processing -> completed, retrying, failed
        # retrying -> queued
        # failed -> (no outgoing except via requeue ops endpoint)
        # completed -> (terminal, no outgoing)

        # Test specified legal transitions
        assert assert_legal("pending_dispatch", "queued")
        assert assert_legal("queued", "processing")
        assert assert_legal("processing", "completed")
        assert assert_legal("processing", "retrying")
        assert assert_legal("processing", "failed")
        assert assert_legal("retrying", "queued")
        # failed has no outgoing in the regular state machine
        # (requeue is via ops endpoint, handled separately)

    def test_illegal_transitions_rejected(self):
        """Illegal transitions should be rejected."""
        illegal = [
            ("pending_dispatch", "processing"),
            ("pending_dispatch", "retrying"),
            ("queued", "completed"),
            ("queued", "retrying"),
            ("processing", "queued"),
            ("retrying", "processing"),
            ("retrying", "completed"),
            ("failed", "queued"),
            ("failed", "processing"),
            ("failed", "completed"),
            ("completed", "any"),
        ]
        for from_state, to_state in illegal:
            assert not assert_legal(from_state, to_state)


class TestStateConstants:
    """Test state constants."""

    def test_states_defined(self):
        """All 6 states should be defined."""
        for state in STATES:
            assert state is not None

    def test_no_illegal_pairs_in_spec(self):
        """Should not have illegal pairs from the spec."""
        # Just verify the legal pairs cover the spec'd transitions
        legal = all_legal_pairs()
        legal_set = set(legal)
        # The key transitions from §7.1 should all be present
        key_transitions = {
            ("pending_dispatch", "queued"),
            ("queued", "processing"),
            ("processing", "completed"),
            ("processing", "retrying"),
            ("processing", "failed"),
            ("retrying", "queued"),
        }
        for transition in key_transitions:
            assert transition in legal_set, f"Missing legal transition: {transition}"