#!/usr/bin/env python3
"""
Deep Ingest's crawler in a child process of the person's GUI or CLI (part 2b of step 2 of the account llmcf; DESIGN,
Secrets, sign-in and accounts, step (2); decision round 149).

It runs under the person's account, with the network and without any access to the store service's data: it reads
the pages (Core/crawler_manager.CrawlerManager) and hands each one to `llmcf-store` (knowledge_client.ServiceKnowledge),
which cleans, chunks and stores it with its own models. The parent (ServiceKnowledge.ingest_url) starts it with this
Python:

    python -m orchestrator.store_service.crawl_child

and writes one line of JSON to its input, the job: {url, options, actor, topic, address, config}; `config` is
{"folder": the person's settings folder} or {"values": {...}}. A later line `stop` ends the crawl after the current
page. Its output holds lines of JSON only: {"progress": [page, pages, url]} while it crawls, then
{"result": {...}}, the result of RAGManager.ingest_url (Core/rag_manager.deep_ingest). Its log goes to its error
output. A crash ends it without a result; the parent then reports a failure, and the pages stored stay.
"""

import json
import sys
import threading
from types import SimpleNamespace
from typing import Any, Dict, TextIO


def _config(found: Any) -> Any:
    """The person's settings: a ConfigManager over their folder, or the values the parent gave."""
    if isinstance(found, dict) and isinstance(found.get("folder"), str) and found["folder"]:
        from orchestrator.Core.config_manager import ConfigManager
        return ConfigManager(found["folder"])
    if isinstance(found, dict) and isinstance(found.get("values"), dict):
        return dict(found["values"])
    return {}


def _job(line: str) -> Dict[str, Any]:
    job = json.loads(line)
    if not isinstance(job, dict) or not isinstance(job.get("url"), str) or not job["url"]:
        raise ValueError("the job names no address")
    for key in ("options", "config"):
        if job.get(key) is not None and not isinstance(job[key], dict):
            raise ValueError(f"the job's {key} is not an object")
    return job


def run(stdin: TextIO, stdout: TextIO) -> int:
    """Reads the job from `stdin`, crawls, writes progress and the result to `stdout`."""
    from orchestrator.Core.rag_manager import deep_ingest
    from orchestrator.store_service import protocol
    from orchestrator.store_service.knowledge import plain
    from orchestrator.store_service.knowledge_client import ServiceKnowledge
    lock = threading.Lock()

    def emit(message: Dict[str, Any]) -> None:
        with lock:
            stdout.write(json.dumps(message, ensure_ascii=False) + "\n")
            stdout.flush()
    try:
        job = _job(stdin.readline())
    except ValueError as e:
        emit({"result": {"success": False, "outcome": "failure", "message": f"The crawler got no job: {e}"}})
        return 2
    stop = threading.Event()

    def listen() -> None:
        for line in stdin:
            if line.strip() == "stop":
                stop.set()
                return
    threading.Thread(target=listen, name="crawl-stop", daemon=True).start()
    framework = SimpleNamespace(config=_config(job.get("config")))
    kb = ServiceKnowledge(framework, address=job.get("address") or None)
    result = deep_ingest(kb, framework, job["url"], job.get("options") or {}, stop,
                         lambda page, pages, url: emit({"progress": [int(page), int(pages), str(url)]}),
                         actor=str(job.get("actor") or ""), topic=str(job.get("topic") or ""))
    emit({"result": plain({**result, **protocol.why(result.get("message"), "message")})})
    return 0


def main() -> int:
    out = sys.stdout
    sys.stdout = sys.stderr   # the output holds the protocol's lines only; anything printed goes to the log
    return run(sys.stdin, out)


if __name__ == "__main__":
    sys.exit(main())
