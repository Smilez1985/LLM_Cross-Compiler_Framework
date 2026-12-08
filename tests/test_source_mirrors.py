"""
The runtime layer's tools are built from pinned source tarballs, each with its url and further https addresses of the
same file (`mirrors`, DESIGN round 141): an address that does not answer or gives other bytes is noted and the next
one is tried; the one sha256 pin decides, so a mirror can never bring other bytes. The same rule holds for the
toolbox sources of a build's preload (scripts/preload_lock.py), and the pins stand in the offline version inventory
(orchestrator/runtime/build/versions.py) with the version the build compiles. The Dockerfile checks the same files by
the same sha256.
"""

import email.message
import re
import sys
import urllib.error
from typing import Any, Dict

import pytest

from conftest import REPO_ROOT
from orchestrator.Core import runtime_layer as layer
from orchestrator.runtime.build import versions
from orchestrator.utils.helpers import sha256_bytes

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import preload_lock  # noqa: E402

GOOD = b"the pinned tarball"
PIN: Dict[str, Any] = {"url": "https://first.example/tool-1.0.tar.gz", "mirrors": ["https://second.example/tool_1.0.orig.tar.gz"],
       "sha256": sha256_bytes(GOOD), "file": "tool-1.0.tar.gz", "version": "1.0"}


def fetch_of(answers):
    """A fetch that gives per address its answer (bytes, or an error raised), and notes the addresses asked."""
    asked = []

    def fetch(url):
        asked.append(url)
        answer = answers[url]
        if isinstance(answer, BaseException):
            raise answer
        return answer
    return fetch, asked


class TestFetchSource:
    def test_the_url_comes_first_and_a_mirror_is_not_asked_when_it_answers(self):
        fetch, asked = fetch_of({PIN["url"]: GOOD})
        assert layer.fetch_source(PIN, fetch) == GOOD and asked == [PIN["url"]]
        assert layer.source_addresses(PIN) == [PIN["url"], *PIN["mirrors"]]

    def test_an_address_that_does_not_answer_is_followed_by_the_mirror(self):
        fetch, asked = fetch_of({PIN["url"]: urllib.error.URLError(TimeoutError(110, "Connection timed out")),
                                 PIN["mirrors"][0]: GOOD})
        assert layer.fetch_source(PIN, fetch) == GOOD and asked == layer.source_addresses(PIN)

    def test_other_bytes_are_never_taken_and_the_mirror_is_asked(self):
        fetch, asked = fetch_of({PIN["url"]: b"a changed file", PIN["mirrors"][0]: GOOD})
        assert layer.fetch_source(PIN, fetch) == GOOD and len(asked) == 2

    def test_when_no_address_gives_the_file_every_address_is_named_with_its_reason(self):
        fetch, _asked = fetch_of({PIN["url"]: urllib.error.HTTPError(PIN["url"], 404, "Not Found",
                                                                         email.message.Message(), None),
                                  PIN["mirrors"][0]: b"other bytes"})
        with pytest.raises(layer.SourceUnavailable) as failed:
            layer.fetch_source(PIN, fetch)
        text = str(failed.value)
        assert text.startswith("tool-1.0.tar.gz could not be fetched")
        assert PIN["url"] in text and "Not Found" in text
        assert PIN["mirrors"][0] in text and "not the pinned file" in text
        assert isinstance(failed.value, OSError), "the callers' handling of a failed download covers it"

    def test_a_pin_without_mirrors_has_its_url_only(self):
        pin = {key: value for key, value in PIN.items() if key != "mirrors"}
        fetch, asked = fetch_of({pin["url"]: ConnectionResetError()})
        with pytest.raises(layer.SourceUnavailable):
            layer.fetch_source(pin, fetch)
        assert asked == [pin["url"]]

    def test_the_build_context_takes_each_source_through_its_addresses(self, tmp_path, monkeypatch):
        monkeypatch.setattr(layer, "BUILD_SOURCES", {"tool": PIN})
        fetch, asked = fetch_of({PIN["url"]: TimeoutError(), PIN["mirrors"][0]: GOOD})
        context = layer.builder_context(tmp_path, fetch)
        assert (context / PIN["file"]).read_bytes() == GOOD and asked == layer.source_addresses(PIN)


class TestThePins:
    def test_every_address_is_https_and_every_pin_names_its_version_in_its_file(self):
        for name, pin in layer.BUILD_SOURCES.items():
            assert isinstance(pin["mirrors"], list), name
            assert all(url.startswith("https://") for url in layer.source_addresses(pin)), name
            assert re.fullmatch(r"[0-9a-f]{64}", pin["sha256"]), name
            assert pin["file"].startswith(f"{name}-{pin['version']}.tar."), name
            assert all(pin["version"] in url for url in layer.source_addresses(pin)), name

    def test_the_dockerfile_checks_the_same_files_by_the_same_sha256(self):
        text = (layer.SHIPPED_DIR / "toolbox" / "Dockerfile").read_text(encoding="utf-8")
        checked = dict((file, sha) for sha, file in re.findall(r'echo "([0-9a-f]{64})  (\S+)" \| sha256sum -c', text))
        assert checked == {pin["file"]: pin["sha256"] for pin in layer.BUILD_SOURCES.values()}
        for pin in layer.BUILD_SOURCES.values():
            assert f"tar -x{'J' if pin['file'].endswith('.xz') else 'j' if pin['file'].endswith('.bz2') else 'z'}f " \
                   f"{pin['file']}" in text, pin["file"]

    def test_the_pins_stand_in_the_version_inventory(self):
        listed = {p.what: p for p in versions.inventory() if p.path == versions.RUNTIME_LAYER}
        assert set(listed) == {f"BUILD_SOURCES.{name}" for name in layer.BUILD_SOURCES}
        for name, pin in layer.BUILD_SOURCES.items():
            place = listed[f"BUILD_SOURCES.{name}"]
            assert place.kind == "source-pin" and place.pinned and place.version == pin["version"]
            assert pin["file"] in place.note and f"{len(pin['mirrors'])} mirror" in place.note

    def test_an_unreadable_runtime_layer_file_lists_nothing_and_does_not_fail(self, tmp_path):
        assert list(versions._runtime_layer_sources(tmp_path)) == []
        (tmp_path / versions.RUNTIME_LAYER).parent.mkdir(parents=True)
        (tmp_path / versions.RUNTIME_LAYER).write_text("BUILD_SOURCES = {", encoding="utf-8")
        assert list(versions._runtime_layer_sources(tmp_path)) == []


class TestThePreloadsSources:
    def test_the_preload_takes_the_next_address_when_one_fails(self, tmp_path, monkeypatch):
        asked, said = [], []

        def fetch(url, dest, sha256="", size=0):
            asked.append((url, sha256))
            if url == PIN["url"]:
                raise preload_lock.PreloadError(f"{url}: timed out")
            dest.write_bytes(GOOD)
        monkeypatch.setattr(preload_lock, "_fetch", fetch)
        monkeypatch.setattr(preload_lock, "say", said.append)
        preload_lock._fetch_any(layer.source_addresses(PIN), tmp_path / "tool.tar", PIN["sha256"])
        assert (tmp_path / "tool.tar").read_bytes() == GOOD
        assert asked == [(url, PIN["sha256"]) for url in layer.source_addresses(PIN)]
        assert said == [f"{PIN['url']}: timed out; trying the next address"]

    def test_the_preload_names_every_address_when_none_gives_the_file(self, tmp_path, monkeypatch):
        def fetch(url, dest, sha256="", size=0):
            raise preload_lock.PreloadError(f"{url}: refused")
        monkeypatch.setattr(preload_lock, "_fetch", fetch)
        monkeypatch.setattr(preload_lock, "say", lambda _text: None)
        with pytest.raises(preload_lock.PreloadError) as failed:
            preload_lock._fetch_any(layer.source_addresses(PIN), tmp_path / "tool.tar", PIN["sha256"])
        assert all(f"{url}: refused" in str(failed.value) for url in layer.source_addresses(PIN))

    def test_the_recipe_carries_the_mirrors_and_a_mirror_that_is_not_https_is_refused(self, tmp_path, monkeypatch):
        from types import SimpleNamespace

        from orchestrator.Core import toolbox_preload
        recipe = toolbox_preload.sources()
        by_file = {pin["file"]: pin for pin in layer.BUILD_SOURCES.values()}
        assert {p["file"]: p["mirrors"] for p in recipe} == {f: pin["mirrors"] for f, pin in by_file.items()}
        images = SimpleNamespace(ImageFilesError=RuntimeError,   # save_pinned makes the folder, as the real one does
                                 save_pinned=lambda ref, out, *args: out.mkdir(parents=True))
        monkeypatch.setattr(preload_lock, "_image_files", lambda: images)
        monkeypatch.setattr(preload_lock, "say", lambda _text: None)
        asked = []
        monkeypatch.setattr(preload_lock, "_fetch_any", lambda addresses, dest, sha256: asked.append(addresses))
        pin = {"file": PIN["file"], "url": PIN["url"], "mirrors": PIN["mirrors"], "sha256": PIN["sha256"]}
        preload_lock._gather_toolbox({"base": "b", "sources": [pin]}, "linux/amd64", tmp_path / "one")
        assert asked == [layer.source_addresses(PIN)]
        bad = dict(pin, mirrors=["http://second.example/tool_1.0.orig.tar.gz"])
        with pytest.raises(preload_lock.PreloadError, match="https addresses"):
            preload_lock._gather_toolbox({"base": "b", "sources": [bad]}, "linux/amd64", tmp_path / "two")
