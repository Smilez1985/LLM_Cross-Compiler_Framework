#!/usr/bin/env python3
"""
A job's refusal as get_job_status shows it (Core/job_service.JobRefusal): the framework's sentence and reason code
stay, text from outside the framework is returned marked and never in the message, and any other error's text is
hidden. The tools raise JobRefusal instead of attaching attributes to a ValueError (DESIGN round 140, step 5).
"""

import pytest

from orchestrator.Core.job_service import EXTERNAL_KEY, JOB_KINDS, JOB_STATES, JobRefusal, JobService


def _ended(work):
    jobs = JobService()
    job = jobs.start("probe", "mcp", work)
    return jobs.wait(job.job_id, 10)


def test_a_refusal_keeps_its_sentence_and_code_and_returns_external_text_marked():
    def work(handle):
        raise JobRefusal("The board refused the probe.", code="needs_person",
                         external_text=["sudo: a password is required", 42])

    job = _ended(work)
    assert job.state == "failed"
    assert job.error == {"code": "needs_person", "message": "The board refused the probe."}
    assert job.result[EXTERNAL_KEY] == ["sudo: a password is required", "42"]
    assert "sudo" not in job.error["message"]


def test_a_refusal_without_a_code_is_a_failure_without_external_text():
    refusal = JobRefusal("Not enough disk space.")
    assert isinstance(refusal, ValueError) and refusal.code == "failed" and refusal.external_text == []
    job = _ended(lambda handle: (_ for _ in ()).throw(refusal))
    assert job.error == {"code": "failed", "message": "Not enough disk space."} and not job.result


def test_any_other_error_is_reported_without_its_text():
    job = _ended(lambda handle: (_ for _ in ()).throw(RuntimeError("/home/someone/secret path")))
    assert job.error["code"] == "failed" and "someone" not in job.error["message"]


@pytest.mark.parametrize("names, schema_type", [(JOB_KINDS, "JobKind"), (JOB_STATES, "JobState")])
def test_the_job_tools_schema_names_the_kinds_and_states_the_service_knows(names, schema_type):
    from typing import get_args

    from orchestrator.schemas import jobs as schema
    assert get_args(getattr(schema, schema_type)) == names
