"""
The CI's download of the runtime layer's pinned source tarballs (scripts/runtime_toolbox.py fetch): a server that does
not answer for a moment is tried again after a pause (the CI job "Runtime layer tools" failed once on a connection
that timed out); an HTTP error answer is final at once; only https is fetched. The sha256 check stays runtime_layer's.
"""

import email.message
import importlib.util
import io
import urllib.error

import pytest

from conftest import REPO_ROOT

spec = importlib.util.spec_from_file_location("runtime_toolbox", REPO_ROOT / "scripts" / "runtime_toolbox.py")
assert spec is not None and spec.loader is not None
toolbox = importlib.util.module_from_spec(spec)
spec.loader.exec_module(toolbox)
URL = "https://busybox.net/downloads/busybox-1.38.0.tar.bz2"


class Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):   # the names of io.IOBase.__exit__
        return False


def opener_of(*outcomes):
    seen = []

    def opener(url, timeout):
        seen.append(url)
        outcome = outcomes[len(seen) - 1]
        if isinstance(outcome, BaseException):
            raise outcome
        return Answer(outcome)
    return opener, seen


def test_a_timeout_is_tried_again_after_a_pause():
    pauses = []
    opener, seen = opener_of(urllib.error.URLError(TimeoutError(110, "Connection timed out")), b"tarball")
    assert toolbox.fetch(URL, pauses=(1, 2), sleep=pauses.append, opener=opener) == b"tarball"
    assert seen == [URL, URL] and pauses == [1]


def test_it_gives_up_after_the_last_pause_and_an_http_error_is_final():
    pauses = []
    opener, seen = opener_of(TimeoutError(), ConnectionResetError(), TimeoutError())
    with pytest.raises(TimeoutError):
        toolbox.fetch(URL, pauses=(1, 2), sleep=pauses.append, opener=opener)
    assert len(seen) == 3 and pauses == [1, 2]
    opener, seen = opener_of(urllib.error.HTTPError(URL, 404, "Not Found", email.message.Message(), None))
    with pytest.raises(urllib.error.HTTPError):
        toolbox.fetch(URL, pauses=(1,), sleep=pauses.append, opener=opener)
    assert len(seen) == 1
    with pytest.raises(ValueError):
        toolbox.fetch("http://busybox.net/x", opener=opener)
