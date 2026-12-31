"""Ditto's archive as a file (DESIGN, Ditto; decision round 173): the signed export, what an import does with the
person's own file, another person's and an unsigned one, how evidence of another computer never counts until this one
finds it itself, and how everything a file brought goes again. Real storage (Qdrant Edge and the Markdown vault) with
the fake embedders; the service, the command line and the window."""

import hashlib
import io
import json
import zipfile
from types import SimpleNamespace

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from orchestrator.Core import archive_file, archive_foreign
from orchestrator.Core.archive_import import FileLook, FileRemoved, FileStep, FileTaken
from orchestrator.Core.ditto_archive import ArchiveError, Candidate, DittoArchive, entry_id
from orchestrator.rag.errors import KnowledgeBaseError
from orchestrator.schemas.archive import ArchiveEntry, CompetingClaim, VariantFact, VariantScope, foreign_file
from orchestrator.store_service.archive_client import ServiceArchive
from orchestrator.store_service.client import StoreRefused
from test_archive_snapshots import KEY, offer, said
from test_rag import make_rag  # noqa: F401 - the fixture
from test_store_crawl import records, service  # noqa: F401 - the fixture

MINE, THEIRS = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
RAM = "target:rk3588/ram"
PAGES = [f"https://{host}.example.org/x" for host in "pqr"]
WHEN = "2026-12-01T10:00:00Z"


def entry(value="6 TOPS", key=KEY, evidence=None, text="", **more):
    kind = more.pop("kind", "entry")
    copied = more.pop("copied_at", "")
    link = {"kind": "copy", "copied_from": entry_id(key), "copied_at": copied} if kind == "copy" else {}
    return ArchiveEntry.model_validate({
        "id": entry_id(key, copied) if copied else entry_id(key), "key": key, "created": WHEN,
        "text": text or f"The NPU has {value}.", "ground": "sources", "evidence": evidence or PAGES[:2],
        "value_type": "text", "value": value.lower(), **link, **more})


def variant(value="8 TOPS", evidence=None, **more):
    return CompetingClaim(value_type="text", value=value.lower(), text=f"The NPU has {value}.",
                          evidence=evidence or PAGES[2:], independent_sources=1, **more)


def written(folder, *entries, key=MINE):
    """The bytes of a file with `entries`, signed with `key`."""
    folder.mkdir(exist_ok=True)
    done = archive_file.write(entries, folder, key)
    data = done.path.read_bytes()
    done.path.unlink()
    return data


def files_of(folder):
    return [p.name for p in folder.iterdir() if p.is_file()]


def repacked(data, change):
    """The file with its members changed by `change(members)`."""
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        members = {n: zf.read(n) for n in zf.namelist()}
    change(members)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in members.items():
            zf.writestr(name, content)
    return out.getvalue()


def unsigned(data):
    return repacked(data, lambda members: members.pop(archive_file.SIGNATURE))


@pytest.fixture(params=["qdrant-edge", "vault"])
def archive(request, make_rag):  # noqa: F811
    """An empty archive on a computer whose vault holds the key MINE."""
    rag = make_rag(knowledge_store=request.param)
    return DittoArchive(lambda: rag, rag.config, own_key=MINE.public_key)


@pytest.fixture
def vault(make_rag, monkeypatch):  # noqa: F811
    """The same in the Markdown vault only, for the rules both stores share."""
    rag = make_rag(knowledge_store="vault")
    it = DittoArchive(lambda: rag, rag.config, own_key=MINE.public_key)
    monkeypatch.setattr(it, "rag", rag, raising=False)   # for the test that breaks a write
    return it


def only(archive, key=KEY):
    found, = [e for e in archive.entries() if e.key == key]
    return found


def actions(look):
    return [s.action for s in look.steps]


class TestTheFile:

    def test_it_is_signed_named_after_its_time_and_never_overwrites(self, tmp_path):
        done = archive_file.write([entry(), entry("1 TOPS", kind="copy", copied_at=WHEN)], tmp_path, MINE)
        assert done.path.name.startswith("ditto-archive-2") and done.path.suffix == ".llmcfditto"
        assert (done.entries, done.copies) == (1, 1) and files_of(tmp_path) == [done.path.name]
        data = archive_file.load(done.path)
        mine, theirs = archive_file.read(data, MINE.public_key()), archive_file.read(data, THEIRS.public_key())
        assert (mine.signature, theirs.signature, archive_file.read(data).signature) == ("own", "foreign", "foreign")
        assert mine.signer == done.signer
        assert archive_file.read(unsigned(data), MINE.public_key()).signature == "unsigned"
        first = mine.entries[0]
        assert first is not None and (first.key, first.value) == (KEY, "6 tops")
        with zipfile.ZipFile(done.path) as zf:
            line = zf.read("entries.jsonl").decode().splitlines()[0]
        assert "independent_sources" not in line and "vector" not in line

    def test_a_file_that_is_there_stays(self, tmp_path, monkeypatch):
        monkeypatch.setattr(archive_file, "file_name", lambda created: "ditto-archive-20261201T100000Z")
        archive_file.write([entry()], tmp_path, MINE)
        with pytest.raises(ArchiveError, match="is there already"):
            archive_file.write([entry("7 TOPS")], tmp_path, MINE)
        assert len(files_of(tmp_path)) == 1

    def test_an_empty_archive_or_a_missing_folder_writes_nothing(self, tmp_path):
        with pytest.raises(ArchiveError, match="nothing to save"):
            archive_file.write([], tmp_path, MINE)
        with pytest.raises(ArchiveError):
            archive_file.write([entry()], tmp_path / "missing", MINE)
        assert files_of(tmp_path) == []

    @pytest.mark.parametrize("change,reason", [
        (lambda m: m.update({"entries.jsonl": m["entries.jsonl"].replace(b"6 tops", b"9 tops")}), "damaged"),
        (lambda m: m.update({"llmcf-ditto.json": m["llmcf-ditto.json"].replace(b'"copies": 0', b'"copies": 1')}),
         "signature does not fit"),
        (lambda m: m.update({"llmcf-ditto.sig": b"{}"}), "signature does not fit"),
        (lambda m: m.update({"extra.txt": b"x"}), "damaged"),
        (lambda m: m.pop("entries.jsonl"), "damaged"),
        (lambda m: m.pop("llmcf-ditto.json"), "no file of Ditto's archive"),
        (lambda m: m.update({"llmcf-ditto.json": m["llmcf-ditto.json"].replace(b"llmcf-ditto/1", b"llmcf-ditto/2")}),
         "newer version"),
    ])
    def test_a_changed_file_is_refused_whole(self, tmp_path, vault, change, reason):
        data = repacked(written(tmp_path, entry()), change)
        for act in (vault.look_at_file, vault.take_file):
            with pytest.raises(ArchiveError, match=reason):
                act(data)
        assert vault.entries(kind="") == []

    def test_what_is_no_file_of_the_archive_is_said(self, tmp_path):
        with pytest.raises(ArchiveError, match="no file of Ditto's archive"):
            archive_file.read(b"no zip at all")
        with pytest.raises(ArchiveError, match="cannot be read"):
            archive_file.load(tmp_path / "missing")
        big = tmp_path / "big"
        with open(big, "wb") as f:
            f.truncate(archive_file.MAX_FILE + 1)
        with pytest.raises(ArchiveError, match="larger than"):
            archive_file.load(big)

    def test_its_signature_is_no_pack_s_and_no_model_archive_s(self, tmp_path):
        from orchestrator.Core import community_pack as cp
        with zipfile.ZipFile(io.BytesIO(written(tmp_path, entry()))) as zf:
            head, raw = zf.read(archive_file.MANIFEST), zf.read(archive_file.SIGNATURE)
        signature = cp.PackSignature.model_validate_json(raw)
        assert cp.verify_ditto_archive(head, signature, [MINE.public_key()]) == signature.key_id
        with pytest.raises(cp.PackError):
            cp.verify_model_archive(head, signature, [MINE.public_key()])

    def test_the_hand_off_to_the_community_refuses_it_whatever_its_name(self, tmp_path):
        from orchestrator.Core.community_manager import submit_contribution
        from orchestrator.Core.community_pack import PackError
        done = archive_file.write([entry()], tmp_path, MINE)
        renamed = tmp_path / "module.zip"
        renamed.write_bytes(done.path.read_bytes())
        for path in (done.path, renamed):
            with pytest.raises(PackError, match="never handed to the community"):
                submit_contribution(path, "somebody/packs", "recipe")


class TestTheOwnFile:

    def test_a_whole_archive_comes_back_as_it_was(self, archive, tmp_path):
        archive.confirm(offer(archive).id)
        archive.confirm(offer(archive, "7 TOPS", host="b").id)
        offer(archive, "32 GB", RAM, "c")
        before = said(archive)
        data = written(tmp_path, *archive.entries(kind=""))
        for e in archive.entries(kind=""):
            archive.delete(e.id)
        look = archive.look_at_file(data)
        assert actions(look) == ["new", "new", "copy"] and look.confirmed == 1 and look.signature == "own"
        assert archive.entries(kind="") == [], "looking changes nothing"
        done = archive.take_file(data)
        assert done.backup == "" and done.look == look and said(archive) == before, "it was empty: nothing to save"
        again = archive.take_file(data)
        assert not again.look.changes and again.backup == "" and set(actions(again.look)) == {"known"}
        assert archive.snapshots() == [] and archive.search("NPU TOPS")[0].entry.key == KEY

    def test_it_never_replaces_an_entry(self, vault, tmp_path):
        kept = offer(vault, "6 TOPS")
        vault.confirm(kept.id)
        data = written(tmp_path, entry("7 TOPS", status="confirmed", confirmed_by="person"),
                       entry("no value", RAM, value_type="text"))
        offer(vault, "32 GB", RAM, "c")
        done = vault.take_file(data)
        assert actions(done.look) == ["variant", "variant"] and done.backup.startswith("archive_pre_import_")
        here = only(vault)
        assert here.value == kept.value and here.confirmed_by == "person"
        assert [(c.value, c.confirmed_by) for c in here.competing] == [("7 tops", "person")]
        vault.restore_snapshot(done.backup)
        assert only(vault).competing == []

    def test_the_same_statement_joins_and_the_person_s_confirmation_holds(self, vault, tmp_path):
        got = vault.record(Candidate(KEY, "The NPU has 6 TOPS.", "sources", PAGES[:1], "text", "6 TOPS", "web"))
        assert got.outcome == "created", got
        here = got.entry
        assert here.status == "unconfirmed"
        done = vault.take_file(written(tmp_path, entry(evidence=PAGES[1:], status="confirmed", confirmed_by="person")))
        joined = only(vault)
        assert actions(done.look) == ["joins"] and done.look.confirmed == 1
        assert joined.confirmed_by == "person" and set(joined.evidence) == set(PAGES) and joined.unchecked == {}
        assert joined.independent_sources == here.independent_sources, "three hosts of one domain are one source"

    def test_ditto_s_own_confirmation_is_worked_out_again_here(self, vault, tmp_path):
        vault.take_file(written(tmp_path, entry(status="confirmed", confirmed_by="ditto")))
        assert only(vault).status == "unconfirmed", "one domain is not enough at this computer's level"

    def test_what_another_computer_brought_there_stays_unchecked_here(self, vault, tmp_path):
        name = "ditto-archive-20261101T100000Z-0123abcd"
        vault.take_file(written(tmp_path, entry(unchecked={p: name for p in PAGES[:2]})))
        assert foreign_file(only(vault)) == name and only(vault).independent_sources == 0

    def test_an_entry_that_does_not_pass_the_checks_is_refused_with_the_reason(self, vault, tmp_path):
        private = entry("see /home/" + "somebody/work", text="The SDK is where the value says.")
        data = written(tmp_path, private, entry("32 GB", RAM))
        look = vault.take_file(data).look
        assert actions(look) == ["refused", "new"] and "cannot be kept" in look.steps[0].why
        assert [e.key for e in vault.entries()] == [RAM]

    def test_a_line_that_is_no_entry_is_refused_alone(self, vault, tmp_path):
        def change(members):
            body = members["entries.jsonl"] + b'{"key": "no entry"}\n'
            head = json.loads(members["llmcf-ditto.json"])
            head.update(entries=head["entries"] + 1, size=len(body), sha256=hashlib.sha256(body).hexdigest())
            members.update({"entries.jsonl": body, "llmcf-ditto.json": json.dumps(head).encode()})
            members.pop("llmcf-ditto.sig")
        look = vault.take_file(repacked(written(tmp_path, entry()), change)).look
        assert actions(look) == ["new", "refused"] and "no archive entry" in look.steps[1].why


class TestAnotherPersonsFile:

    @pytest.mark.parametrize("sign", ["another key", "none"])
    def test_everything_is_unconfirmed_and_counts_for_nothing(self, archive, tmp_path, sign):
        fact = {"text": "On the X board it has 8 TOPS.", "words": "X board", "address": PAGES[2],
                "quote": "On the X board it has 8 TOPS"}
        data = written(tmp_path, entry(status="confirmed", confirmed_by="person", competing=[
            variant(status="confirmed", confirmed_by="person", reason=VariantFact(**fact),
                    applies_to=[VariantScope(**fact, scope="board")])]),
            entry("1 TOPS", kind="copy", copied_at=WHEN), key=THEIRS)
        done = archive.take_file(data if sign == "another key" else unsigned(data))
        here = only(archive)
        assert done.look.signature == ("foreign" if sign == "another key" else "unsigned")
        assert done.look.copies_left_out == 1 and done.look.confirmed == 0 and archive.entries(kind="copy") == []
        assert (here.status, here.independent_sources, here.manufacturer) == ("unconfirmed", 0, "")
        assert foreign_file(here) == done.look.name and set(here.unchecked) == set(here.evidence)
        claim, = here.competing
        assert (claim.status, claim.independent_sources, foreign_file(claim)) == ("unconfirmed", 0, done.look.name)
        assert [f.unchecked for f in claim.applies_to] == [done.look.name]

    def test_it_takes_no_confirmation_away_and_is_no_rival(self, vault, tmp_path):
        here = offer(vault)
        vault.confirm(here.id)
        vault.take_file(written(tmp_path, entry("9 TOPS"), key=THEIRS))
        after = only(vault)
        assert (after.value, after.status, after.confirmed_by) == (here.value, "confirmed", "person")
        assert [c.value for c in after.competing] == ["9 tops"]

    def test_the_same_source_found_here_counts_from_then_on(self, archive, tmp_path):
        name = archive.take_file(written(tmp_path, entry(), key=THEIRS)).look.name
        found = archive.record(
            Candidate(KEY, "The NPU has 6 TOPS.", "sources", PAGES[:1], "text", "6 TOPS", "web")).entry
        assert found.unchecked == {PAGES[1]: name} and found.independent_sources == 1 and foreign_file(found) == ""

    def test_a_statement_found_here_takes_the_place_of_a_foreign_one(self, vault, tmp_path):
        vault.take_file(written(tmp_path, entry("9 TOPS"), key=THEIRS))
        found = vault.record(Candidate(KEY, "The NPU has 6 TOPS.", "sources", PAGES[2:], "text", "6 TOPS", "web")).entry
        assert found.value == "6 tops" and [c.value for c in found.competing] == ["9 tops"]
        assert only(vault).value == "6 tops"

    def test_everything_a_file_brought_goes_again(self, archive, tmp_path):
        offer(archive)
        before = said(archive)
        value = only(archive).value
        name = archive.take_file(written(tmp_path, entry("9 TOPS"), entry("32 GB", RAM), key=THEIRS)).look.name
        archive.confirm(only(archive, RAM).id)
        assert only(archive, RAM).confirmed_by == "person", "the person's own decision here"
        file, = archive_foreign.files(archive.entries())
        assert (file.name, file.alone, file.confirmed, file.beside) == (name, 1, 1, 1)
        done = archive.forget_file(name)
        assert (done.removed, done.changed) == (1, 1) and done.backup.startswith("archive_pre_remove_")
        assert said(archive) == before and only(archive).value == value and only(archive).competing == []
        assert archive_foreign.files(archive.entries()) == []
        with pytest.raises(ArchiveError, match="nothing unchecked"):
            archive.forget_file(name)

    def test_a_write_that_breaks_names_the_snapshot(self, vault, tmp_path, monkeypatch):
        offer(vault, "32 GB", RAM, "c")
        before = said(vault)
        kind = vault.rag.with_collection("ditto_archive", type)
        with monkeypatch.context() as broken:
            broken.setattr(kind, "upsert", lambda self, points: (_ for _ in ()).throw(OSError("the disk went away")))
            with pytest.raises(ArchiveError, match="is in the snapshot archive_pre_import_"):
                vault.take_file(written(tmp_path, entry(), key=THEIRS))
        vault.restore_snapshot(vault.snapshots()[0].name)
        assert said(vault) == before


class TestTheReaders:

    def test_a_foreign_lesson_is_named_and_heals_nothing_here(self, vault, tmp_path):
        from orchestrator.Core import build_lessons as bl
        from orchestrator.Core.self_healing_manager import KNOWN_ISSUES
        cause = KNOWN_ISSUES[0][1]
        found = bl.fingerprint("Rockchip", "rkllm", "w4a16", "0123456789ab")
        assert found is not None
        rows = [ArchiveEntry(id=entry_id(k), key=k, text="A build taught this.", ground="tested", created=WHEN,
                             evidence=["build:req_0123abcd"])
                for k in (bl.lesson_key(found, cause), bl.healing_key("Rockchip", cause))]
        name = vault.take_file(written(tmp_path, *rows, key=THEIRS)).look.name
        lesson, = bl.lessons_for(vault, found)
        assert lesson.file == name and not lesson.healed
        assert name in lesson.text() and "another computer" in lesson.text()
        vault.forget_file(name)
        vault.take_file(written(tmp_path, *rows))
        lesson, = bl.lessons_for(vault, found)
        assert lesson.file == "" and lesson.healed

    def test_every_reader_says_unchecked_and_names_the_file(self, vault, tmp_path, monkeypatch):
        from click.testing import CliRunner

        from orchestrator import cli
        from orchestrator.Core.archive_markdown import write_markdown
        name = vault.take_file(written(tmp_path, entry(competing=[variant()]), key=THEIRS)).look.name
        monkeypatch.setattr(cli, "_archive", lambda ctx: vault)
        shown = CliRunner().invoke(cli.ditto_archive, ["show", only(vault).id], obj=cli.FrameworkContext()).output
        assert shown.count(name) >= 3 and "unchecked" in shown
        done = write_markdown(vault.entries(), tmp_path)
        assert name in "".join(p.read_text(encoding="utf-8") for p in done.folder.rglob("*.md"))


class TestInTheService:

    def test_the_service_knows_the_own_key_and_records_first(self, service, tmp_path, monkeypatch):  # noqa: F811
        monkeypatch.setattr(service.host, "own_key", lambda caller, folder: MINE.public_key())
        archive = ServiceArchive(service.kb(), actor="gui")
        offer(archive, "32 GB", RAM, "c")
        data = written(tmp_path, entry(status="confirmed", confirmed_by="person"), entry("64 GB", RAM))
        look = archive.look_at_file(data)
        assert look.signature == "own" and sorted(actions(look)) == ["new", "variant"] and len(archive.entries()) == 1
        done = archive.take_file(data)
        assert done.look == look and done.backup.startswith("archive_pre_import_")
        assert records(service)[-2:] == [("archive.file_take", "started"), ("archive.file_take", "ok")]
        foreign = archive.take_file(written(tmp_path, entry("5 TOPS"), key=THEIRS))
        gone = archive.forget_file(foreign.look.name)
        assert (gone.removed, gone.changed) == (0, 1) and gone.backup.startswith("archive_pre_remove_")
        assert records(service)[-1] == ("archive.file_remove", "ok")

    def test_the_own_key_counts_while_the_vault_has_not_moved(self, service, tmp_path, monkeypatch):  # noqa: F811
        import base64
        secret = base64.b64encode(MINE.private_bytes_raw()).decode()
        archive = ServiceArchive(service.kb(), actor="gui")
        archive.knowledge.framework.secrets_manager = SimpleNamespace(get_secret=lambda name: secret)
        data = written(tmp_path, entry(status="confirmed", confirmed_by="person"))
        assert archive.look_at_file(data).signature == "own"
        monkeypatch.setattr(service.host, "own_key", lambda caller, folder: THEIRS.public_key())
        assert archive.look_at_file(data).signature == "foreign", "a key in the service's vault decides"
        monkeypatch.undo()
        assert archive.take_file(data).look.confirmed == 1 and archive.entries()[0].confirmed_by == "person"
        with pytest.raises(StoreRefused, match="own_key must be a public key"):
            archive._request("archive.file_look", data=base64.b64encode(data).decode(), own_key="zz")

    def test_a_reason_comes_back_in_the_window_s_language(self, service, tmp_path):  # noqa: F811
        from orchestrator.utils.said import in_language
        archive = ServiceArchive(service.kb(), actor="gui")
        step, = archive.look_at_file(written(tmp_path, entry("see /home/" + "somebody/x", text="A sentence."))).steps
        assert "cannot be kept" in step.why and "lässt sich nicht aufbewahren" in in_language(step.why, "de")

    @pytest.mark.parametrize("actor", ["", "ditto", "mcp"])
    def test_nobody_but_the_person_changes_anything(self, service, tmp_path, actor):  # noqa: F811
        data = written(tmp_path, entry(), key=THEIRS)
        name = "ditto-archive-20261101T100000Z-0123abcd"
        other = ServiceArchive(service.kb(), actor=actor)
        for act in (lambda: other.take_file(data), lambda: other.forget_file(name)):
            with pytest.raises(PermissionError, match="person's own action"):
                act()
        assert ServiceArchive(service.kb(), actor="cli").entries() == []

    def test_a_refused_file_and_an_answer_of_another_shape_are_said(self, service, monkeypatch):  # noqa: F811
        archive = ServiceArchive(service.kb(), actor="gui")
        with pytest.raises(KnowledgeBaseError, match="no file of Ditto's archive"):
            archive.look_at_file(b"nothing")
        monkeypatch.setattr(archive, "_request", lambda op, **fields: {"look": {"name": "x", "steps": 3}})
        with pytest.raises(KnowledgeBaseError, match="cannot read"):
            archive.look_at_file(b"x")

    def test_no_tool_of_an_ai_names_the_file(self):
        from pathlib import Path

        import orchestrator.tools
        texts = [p.read_text(encoding="utf-8") for p in Path(orchestrator.tools.__path__[0]).glob("*.py")]
        assert not [w for w in ("take_file", "forget_file(", "archive_file", "archive_import") for t in texts
                    if f".{w}" in t or f"import {w}" in t]


class TestTheCommandLine:

    @pytest.fixture
    def run(self, vault, monkeypatch):
        from click.testing import CliRunner

        from orchestrator import cli
        from orchestrator.Core import person_keys
        monkeypatch.setattr(cli, "_archive", lambda ctx: vault)
        monkeypatch.setattr(person_keys, "user_keys", lambda secrets: SimpleNamespace(signing_key=lambda: MINE))
        monkeypatch.setattr(cli.FrameworkContext, "manager", SimpleNamespace(secrets_manager=None))
        return lambda *args, **more: CliRunner().invoke(cli.ditto_archive, list(args), obj=cli.FrameworkContext(),
                                                       **more)

    def test_export_import_files_and_remove(self, run, vault, tmp_path):
        offer(vault)
        out = run("export", "--to", str(tmp_path), "--format", "file", "--json")
        assert out.exit_code == 0, out.output
        assert json.loads(out.output)["entries"] == 1 and archive_file.is_archive_file(json.loads(out.output)["file"])
        file = tmp_path / "theirs.llmcfditto"
        file.write_bytes(written(tmp_path / "w", entry("32 GB", RAM), key=THEIRS))
        asked = " ".join(run("import", str(file), input="n\n").output.split())
        assert "Signed with another key" in asked and "Nothing was changed" in asked and len(vault.entries()) == 1
        done = json.loads(run("import", str(file), "--yes", "--json").output)
        assert (done["new"], done["signature"]) == (1, "foreign") and len(vault.entries()) == 2
        assert "brings nothing new" in run("import", str(file)).output
        assert done["file"] in run("files").output.replace("\n", "")
        assert json.loads(run("files", "--json").output) == [
            {"file": done["file"], "alone": 1, "confirmed": 0, "beside": 0}]
        assert "Nothing was changed" in run("remove-file", done["file"], input="n\n").output
        assert json.loads(run("remove-file", done["file"], "--yes", "--json").output)["removed"] == 1
        assert len(vault.entries()) == 1 and "nothing unchecked" in run("files").output
        assert run("import", str(file), "--json").exit_code == 2 and run("remove-file", "nope", "--yes").exit_code == 1


class TestTheWindow:

    LOOK = FileLook("ditto-archive-20261201T100000Z-0123abcd", WHEN, "3.4.0", "foreign", "ab12",
                    (FileStep(KEY, "The NPU has 6 TOPS.", "new"), FileStep(RAM, "Much.", "no_place", "why not")), 2)

    @pytest.fixture
    def window(self, qapp, tmp_path, monkeypatch):
        pytest.importorskip("PySide6")
        from orchestrator.Core import person_keys
        from orchestrator.Core.config_manager import ConfigManager
        from orchestrator.gui import ditto_archive_window as module
        from test_ditto_archive_gui import FakeArchive, make_entry, on_gui_thread, wait_until
        look = self.LOOK

        class Archive(FakeArchive):
            def look_at_file(self, data):
                return look

            def take_file(self, data):
                self.calls.append(("take", (data,), on_gui_thread()))
                return FileTaken(look, "archive_pre_import_9")

            def forget_file(self, name):
                self.calls.append(("remove", (name,), on_gui_thread()))
                return FileRemoved(name, "archive_pre_remove_9", 1, 0)

        item = make_entry(1)
        rows = [item.model_copy(update={"unchecked": {item.evidence[0]: look.name}})]
        archive, told, asked = Archive(rows), [], []
        monkeypatch.setattr(module, "plain_box", lambda parent, kind, title, text: told.append((kind, text)))
        monkeypatch.setattr(person_keys, "user_keys", lambda secrets: SimpleNamespace(signing_key=lambda: MINE))
        framework = SimpleNamespace(config=ConfigManager(tmp_path / "configs"), ditto_archive=archive,
                                    secrets_manager=None)
        shown = module.DittoArchiveWindow(framework, None, lang="de")

        def settle():
            wait_until(qapp, lambda: not shown._jobs)
        settle()
        yield SimpleNamespace(it=shown, archive=archive, told=told, asked=asked, settle=settle, module=module,
                              calls=lambda name: [c for c in archive.calls if c[0] == name])
        shown.close()
        shown.deleteLater()

    def test_export_writes_the_signed_file(self, window, tmp_path, monkeypatch):
        out = tmp_path / "out"
        out.mkdir()
        monkeypatch.setattr(window.module.QFileDialog, "getExistingDirectory", lambda *a: str(out))
        window.it.btn_export_file.click()
        window.settle()
        file, = out.iterdir()
        assert archive_file.read(file.read_bytes(), MINE.public_key()).signature == "own"
        assert window.told[0][0] == "information" and file.name in window.told[0][1]

    @pytest.mark.parametrize("yes", [True, False])
    def test_import_shows_everything_first_and_cancel_is_the_default(self, window, tmp_path, monkeypatch, yes):
        from orchestrator.gui import archive_import_dialog as dialog
        file, seen = tmp_path / "a.llmcfditto", []
        file.write_bytes(b"data")
        monkeypatch.setattr(window.module.QFileDialog, "getOpenFileName", lambda *a: (str(file), ""))

        def decide(shown):
            table = shown.table
            cells = [[item.text() if (item := table.item(r, c)) else "" for c in range(4)] for r in range(2)]
            seen.append((shown.lbl_look.text(), cells, shown.btn_cancel.isDefault(), shown.btn_import.isEnabled()))
            return dialog.QDialog.DialogCode.Accepted if yes else dialog.QDialog.DialogCode.Rejected
        monkeypatch.setattr(dialog.ArchiveImportDialog, "exec", decide)
        window.it.btn_import_file.click()
        window.settle()
        (head, cells, default, enabled), = seen
        assert "Signiert mit einem anderen Schlüssel (ab12)" in head and "Neuer Eintrag: 1" in head
        assert cells[1] == ["Kein Platz hier", RAM, "Much.", "why not"] and default and enabled
        assert window.calls("take") == ([("take", (b"data",), False)] if yes else [])
        assert ("archive_pre_import_9" in window.told[0][1]) if yes else window.told == []

    @pytest.mark.parametrize("yes", [True, False])
    def test_a_file_s_entries_go_after_a_yes(self, window, monkeypatch, yes):
        monkeypatch.setattr(window.module.QInputDialog, "getItem",
                            lambda parent, title, label, items, *rest: (items[0], True))
        monkeypatch.setattr(window.module, "ask", lambda parent, title, text: window.asked.append(text) or yes)
        window.it.btn_remove_file.click()
        window.settle()
        assert self.LOOK.name in window.asked[0]
        assert window.calls("remove") == ([("remove", (self.LOOK.name,), False)] if yes else [])

    def test_a_refused_file_and_an_archive_without_one_are_said(self, window, tmp_path, monkeypatch):
        def refuse(data):
            raise ArchiveError("no file")
        file = tmp_path / "a"
        file.write_bytes(b"data")
        monkeypatch.setattr(window.module.QFileDialog, "getOpenFileName", lambda *a: (str(file), ""))
        window.archive.look_at_file = refuse
        window.it.btn_import_file.click()
        window.settle()
        window.archive.items = []
        window.it.btn_remove_file.click()
        window.settle()
        assert window.told[1][0] == "information" and "nichts Ungeprüftes" in window.told[1][1]
        assert window.told[0][0] == "warning" and "no file" in window.told[0][1]
        assert window.it.btn_import_file.isEnabled()

    def test_the_question_of_the_assistant_names_the_file_and_the_unchecked_sources(self, qapp):
        pytest.importorskip("PySide6")
        from orchestrator.gui.claim_question import question_text
        name = self.LOOK.name
        pending = SimpleNamespace(entry=entry(unchecked={p: name for p in PAGES[:2]}), path="a.b", format_id="rkllm",
                                  shown_value="6 TOPS", needed=5, variants=[])
        text = question_text(pending, "de")
        assert text.count(name) == 3 and "zählen nicht" in text
