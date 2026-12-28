#!/usr/bin/env python3
"""
The build requests and the builds with their logs where the person's records are (records_switch.py): the framework's
own stores (Core/request_store.py, Core/build_store.py) until the records moved into the store service llmcf-store, the
service's (build_client.py) from then on. `requests_of` and `builds_of` open them for a configuration. A module of its
own, because the own stores know the framework's build words and records_switch.py is used below them.
"""

from pathlib import Path
from typing import Any, Callable, Dict, Optional

from orchestrator.store_service.marker import Where, records_where
from orchestrator.store_service.records_switch import FollowingStore


class FollowingRequests(FollowingStore):
    """The build requests. A request stays with the store that began it: while one runs the records do not move."""

    def __init__(self, *args: Any, **fields: Any):
        super().__init__(*args, **fields)
        self._began: Dict[str, Any] = {}

    def begin(self, state: Any) -> bool:
        """As RequestStore.begin."""
        store, saved = self._changed("begin", state)
        self._began[str(state.request_id)] = store
        return bool(saved)

    def save(self, state: Any) -> bool:
        """As RequestStore.save, for a request that began here."""
        store = self._began.get(str(state.request_id))
        return store is not None and bool(store.save(state))

    def finish(self, state: Any) -> bool:
        """As RequestStore.finish."""
        store = self._began.pop(str(state.request_id), None)
        return store is not None and bool(store.finish(state))


def person_requests(state_dir: Any, *, where: Optional[Callable[[], Where]] = None) -> Any:
    """The build requests (Core/request_store.RequestStore or the service's)."""
    def own() -> Any:
        from orchestrator.Core.request_store import RequestStore
        return RequestStore(Path(state_dir))

    def service() -> Any:
        from orchestrator.store_service.build_client import ServiceRequests
        from orchestrator.store_service.runs_client import ServiceRuns
        return ServiceRequests(ServiceRuns(state_dir))
    return FollowingRequests(own, service, state_dir, ("begin", "prune"), where or records_where)


def person_builds(state_dir: Any, cache_dir: Any, *, actor: str = "cli",
                  where: Optional[Callable[[], Where]] = None) -> Any:
    """The build records with their logs (Core/build_store.OwnBuilds or the service's). Without a state folder (a
    stand-in configuration) the own ones, which keep no log then. `actor`: the person's channel for a deletion."""
    from orchestrator.Core.build_store import OwnBuilds
    if not state_dir:
        return OwnBuilds(None, cache_dir)

    def service() -> Any:
        from orchestrator.store_service.build_client import ServiceBuilds
        from orchestrator.store_service.runs_client import ServiceRuns
        return ServiceBuilds(ServiceRuns(state_dir, actor=actor))
    return FollowingStore(lambda: OwnBuilds(state_dir, cache_dir), service, state_dir, ("open",),
                          where or records_where)


def requests_of(config: Any) -> Any:
    """The build requests of a ConfigManager's person, or None for a stand-in configuration without a per-user
    folder."""
    try:
        state_dir = getattr(config, "user_state_dir", None)
    except Exception:  # noqa: BLE001 - ConfigManager raises AttributeError for unknown names
        state_dir = None
    return person_requests(state_dir) if isinstance(state_dir, (str, Path)) else None


def builds_of(config: Any, cache_dir: Any) -> Any:
    """The builds of a configuration's person; `cache_dir`: the cache folder of the own records."""
    from orchestrator.Core.build_logs import logs_dir
    logs = logs_dir(config)
    return person_builds(logs.parent if logs is not None else None, cache_dir)


__all__ = ["FollowingRequests", "builds_of", "person_builds", "person_requests", "requests_of"]
