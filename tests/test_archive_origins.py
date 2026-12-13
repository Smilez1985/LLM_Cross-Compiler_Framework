"""Ditto's archive, phase 2, part 3, step 3a (DESIGN, the row "Ditto's archive keeps the origin of every source";
decision round 138): every evidence item has its origin, worked out by the framework; the manufacturer of a key (a
vendor row whose chips or targets name its subject, with its websites and GitHub owners, or the manifest's repository of
a project) is the one source of truth: its value takes the place of an entry no source of the manufacturer backs, the
old value stays as a competing claim, and the other values no longer stop Ditto from confirming the manufacturer's.
Real embedded storage with the fake embedders; documentation addresses only."""

from types import SimpleNamespace

import pytest

from orchestrator.Core.archive_claims import ClaimOffer, check_claim
from orchestrator.Core.archive_origins import Origins, github_repository, key_parts
from orchestrator.Core.ditto_archive import DittoArchive, set_level
from orchestrator.utils import archive_sources
from test_ditto_archive import Clock
from test_knowledge_tools import make_rag  # noqa: F401 - the fixture

TABLE = {"suffixes": ["co.uk"], "listen": [],
         "vendors": [{"vendor": "Chip Maker", "domains": ["chipmaker.com"], "repositories": ["chipmaker-ai"],
                      "chips": ["RK3588"]},
                     {"vendor": "Board Maker", "domains": ["boardmaker.com"], "targets": ["Rockchip"],
                      "chips": ["RK3588"]},
                     {"vendor": "Other Maker", "domains": ["othermaker.com"], "chips": ["Hailo-8"]}]}
PROJECTS = [SimpleNamespace(name="llama.cpp", repository="https://github.com/ggml-org/llama.cpp")]
KEY = "chip:rk3588/npu_tops"
SPEC = "The RK3588 has a built-in NPU with up to {tops} TOPS of INT8 compute for AI workloads and four big cores."


def origins() -> Origins:
    return Origins(TABLE, lambda: PROJECTS)


class TestOrigins:

    @pytest.mark.parametrize("address, key, origin", [
        ("build:a_0123456789abcdef", KEY, "build"),
        ("test:t_0123456789abcdef", KEY, "test"),
        ("https://www.chipmaker.com/rk3588", KEY, "vendor"),
        ("https://boardmaker.com/rock/rk3588", KEY, "vendor"),               # a board maker that names the chip
        ("https://othermaker.com/rk3588", KEY, "other"),                     # a maker's page about another chip
        ("https://github.com/chipmaker-ai/toolkit/blob/main/README.md", KEY, "vendor"),
        ("https://github.com/chipmaker-ai/toolkit/issues/12", KEY, "vendor"),   # everything in it counts
        ("https://github.com/someone/toolkit-fork", KEY, "repository"),
        ("https://github.com/someone/toolkit-fork/issues/7", KEY, "issue"),
        ("https://github.com/someone/toolkit-fork/pull/8", KEY, "pull_request"),
        ("https://forum.example.org/t/rk3588-npu", KEY, "forum"),
        ("https://example.org/rk3588", KEY, "other"),
        ("https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md", "project:llama.cpp/build_flag", "vendor"),
        ("https://github.com/ggml-org/llama.cpp/issues/100", "project:llama.cpp/build_flag", "vendor"),
        ("https://github.com/someone/llama.cpp/issues/3", "project:llama.cpp/build_flag", "issue"),  # a fork's issue
        ("https://github.com/ggml-org/llama.cpp/issues/100", KEY, "issue"),   # another key: not its manufacturer
    ])
    def test_the_framework_gives_every_source_its_origin(self, address, key, origin):
        assert origins().origin(address, key) == origin

    def test_the_manufacturer_is_named_for_the_key_s_subject_only(self):
        found = origins()
        assert found.manufacturer("https://chipmaker.com/x", KEY) == "Chip Maker"
        assert found.manufacturer("https://chipmaker.com/x", "chip:hailo-8/tops") == ""
        assert found.manufacturer("https://othermaker.com/x", "chip:Hailo_8/tops") == "Other Maker"   # spelling aside
        assert found.manufacturer("https://boardmaker.com/x", "target:rockchip/kernel") == "Board Maker"
        assert found.manufacturer("https://chipmaker.com/x", "vendor_page:Chip-Maker/0123456789ab") == "Chip Maker"
        assert found.manufacturer("https://github.com/ggml-org/llama.cpp", "project:llama.cpp/x") == "project llama.cpp"
        assert found.manufacturer("https://github.com/ggml-org/llama.cpp", "project:whisper.cpp/x") == ""

    def test_an_unreadable_manifest_names_no_manufacturer(self):
        def broken():
            raise OSError("gone")
        assert Origins(TABLE, broken).origin("https://github.com/ggml-org/llama.cpp", "project:llama.cpp/x") == \
            "repository"

    def test_keys_and_github_addresses_are_read_strictly(self):
        assert key_parts("chip:RK3588/npu_tops") == ("chip", "rk3588") and key_parts("nothing") == ("", "")
        assert github_repository("https://github.com/Owner/Repo.git/tree/x") == "owner/repo"
        assert github_repository("https://gitlab.com/owner/repo") == ""
        assert github_repository("https://github.com/x") == ""

    def test_a_vendor_s_github_owner_is_the_vendor(self):
        for address in ("https://github.com/chipmaker-ai/x", "https://github.com/CHIPMAKER-AI/x/issues/1"):
            found = archive_sources.vendor_of(address, TABLE)
            assert found is not None and found["vendor"] == "Chip Maker", address
        assert archive_sources.vendor_of("https://github.com/other/x", TABLE) is None
        assert archive_sources.vendor_of("https://gitlab.com/chipmaker-ai/x", TABLE) is None

    def test_the_shipped_table_names_the_vendors_github_owners(self):
        table = archive_sources.load_table()
        for address, vendor in (("https://github.com/airockchip/rknn-llm", "Rockchip"),
                                ("https://github.com/hailo-ai/hailort", "Hailo"),
                                ("https://github.com/openvinotoolkit/openvino", "Intel"),
                                ("https://github.com/ROCm/ROCm", "AMD"),
                                ("https://github.com/NVIDIA/TensorRT-LLM", "NVIDIA"),
                                ("https://github.com/axelera-ai/axelera-models", "Axelera AI")):
            found = archive_sources.vendor_of(address, table)
            assert found is not None and found["vendor"] == vendor, address
        owners = [o.lower() for row in table["vendors"] for o in row.get("repositories") or []]
        assert len(owners) == len(set(owners))
        found = Origins(table, lambda: [])
        assert found.origin("https://github.com/airockchip/rknn-llm/issues/1", "chip:rk3588/npu_tops") == "vendor"

    def test_the_real_manifest_makes_llama_cpp_its_own_manufacturer(self):
        found = Origins(archive_sources.load_table())
        assert found.origin("https://github.com/ggml-org/llama.cpp/blob/master/README.md",
                            "project:llama.cpp/backend") == "vendor"


@pytest.fixture
def world(make_rag):
    rag = make_rag()
    archive = DittoArchive(lambda: rag, rag.config, table=TABLE, clock=Clock(), projects=lambda: PROJECTS)
    return rag, archive


def claim(world, address, tops, n=0):
    """The claim of a page that says `tops` TOPS, taken into the knowledge base first; returns the archive's result."""
    rag, archive = world
    assert rag.ingest_document(address, f"# RK3588 ({n})\n\nPage {n}. " + SPEC.format(tops=tops),
                               {"content_type": "html", "title": "RK3588"})
    candidate, reason = check_claim(rag, TABLE, ClaimOffer(
        KEY, "number", f"{tops} TOPS", f"The NPU of the RK3588 has {tops} TOPS.", address,
        f"a built-in NPU with up to {tops} TOPS of INT8 compute"))
    assert candidate is not None, reason
    return archive.record(candidate)


class TestTheManufacturerIsTheStandard:

    def test_the_manufacturer_s_value_takes_the_place_of_one_no_manufacturer_backs(self, world):
        _, archive = world
        for i in (1, 2):
            claim(world, f"https://site{i}.org/rk3588", 8, i)
        result = claim(world, "https://www.chipmaker.com/rk3588", 6, 3)
        assert result.outcome == "replaced"
        entry, = archive.entries()
        assert entry.value == "6 tops" and entry.manufacturer == "Chip Maker"
        assert entry.origins == {"https://www.chipmaker.com/rk3588": "vendor"}
        old, = entry.competing                          # nothing dropped: the old value with all its sources
        assert old.value == "8 tops" and old.evidence == ["https://site1.org/rk3588", "https://site2.org/rk3588"]
        assert old.origins == {"https://site1.org/rk3588": "other", "https://site2.org/rk3588": "other"}
        assert old.independent_sources == 2 and archive.copies(KEY) == []

    def test_the_other_values_do_not_stop_ditto_confirming_the_manufacturer_s(self, world):
        rag, archive = world
        set_level(rag.config, "low", save=False)
        claim(world, "https://site9.org/rk3588", 8, 9)                       # a deviation first
        claim(world, "https://www.chipmaker.com/rk3588", 6, 1)
        for i in (2, 3):
            result = claim(world, f"https://site{i}.org/rk3588", 6, i)
        entry = result.entry
        assert entry.value == "6 tops" and entry.independent_sources == 3 and [c.value for c in entry.competing] == [
            "8 tops"]
        assert entry.status == "confirmed" and entry.confirmed_by == "ditto"

    def test_without_the_manufacturer_another_value_still_stops_the_confirmation(self, world):
        rag, archive = world
        set_level(rag.config, "low", save=False)
        for i in (1, 2, 3):
            claim(world, f"https://site{i}.org/rk3588", 6, i)
        assert archive.entries()[0].status == "confirmed"
        claim(world, "https://site9.org/rk3588", 8, 9)
        entry, = archive.entries()
        assert entry.status == "unconfirmed" and entry.manufacturer == ""

    def test_two_values_of_manufacturers_stay_side_by_side_and_the_person_decides(self, world):
        rag, archive = world
        set_level(rag.config, "low", save=False)
        claim(world, "https://www.chipmaker.com/rk3588", 6, 1)
        result = claim(world, "https://boardmaker.com/rk3588", 8, 2)      # the board maker says otherwise
        assert result.outcome == "contested"
        for i in (3, 4):
            claim(world, f"https://site{i}.org/rk3588", 6, i)
        entry, = archive.entries()
        assert entry.value == "6 tops" and [c.value for c in entry.competing] == ["8 tops"]
        assert entry.independent_sources == 3 and entry.status == "unconfirmed"

    def test_a_competing_claim_with_the_manufacturer_s_value_joins_the_entry(self, world):
        _, archive = world
        claim(world, "https://site1.org/rk3588", 8, 1)
        claim(world, "https://site2.org/rk3588", 6, 2)                       # a competing claim of 6
        claim(world, "https://www.chipmaker.com/rk3588", 6, 3)
        entry, = archive.entries()
        assert entry.value == "6 tops" and set(entry.evidence) == {"https://www.chipmaker.com/rk3588",
                                                                   "https://site2.org/rk3588"}
        assert [c.value for c in entry.competing] == ["8 tops"]

    def test_a_value_the_person_confirmed_is_kept_as_a_copy_too(self, world):
        _, archive = world
        first = claim(world, "https://site1.org/rk3588", 8, 1).entry
        archive.confirm(first.id)
        claim(world, "https://www.chipmaker.com/rk3588", 6, 2)
        entry, = archive.entries()
        copy, = archive.copies(KEY)
        assert entry.value == "6 tops" and [c.value for c in entry.competing] == ["8 tops"]
        assert copy.value == "8 tops" and copy.confirmed_by == "person"

    def test_a_manufacturer_page_about_another_chip_takes_nothing_over(self, world):
        rag, archive = world
        claim(world, "https://site1.org/rk3588", 8, 1)
        result = claim(world, "https://othermaker.com/rk3588", 6, 2)
        assert result.outcome == "contested" and archive.entries()[0].value == "8 tops"

    def test_the_origins_come_back_from_storage_with_the_current_table(self, world):
        rag, archive = world
        claim(world, "https://www.chipmaker.com/rk3588", 6, 1)
        again = DittoArchive(lambda: rag, rag.config, table={"vendors": []}, clock=Clock(), projects=lambda: [])
        entry, = again.entries()
        assert entry.origins == {"https://www.chipmaker.com/rk3588": "other"} and entry.manufacturer == ""
