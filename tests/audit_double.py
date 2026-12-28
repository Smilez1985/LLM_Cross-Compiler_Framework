"""What the tests' own audit logs share with the real one: they take only an entry the real log takes. A stand-in that
takes any outcome, field or channel hides the entry the real log refuses (tests/test_audit_outcomes.py keeps every
stand-in on it)."""

from typing import Any

from orchestrator.tools.audit import AuditLog


def taken(*args: Any, **kwargs: Any) -> None:
    """Checks the arguments of a record() call as the real log does; its ValueError is the test's failure."""
    AuditLog.prepared(*args, **kwargs)
