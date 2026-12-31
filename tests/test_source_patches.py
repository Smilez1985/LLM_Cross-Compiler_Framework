"""A hardware module's own changes of llama.cpp (DESIGN, Ditto; decision round 138, step 3e): patch files in
modules/patches/, checked by fixed rules (Core/source_patches.py), added and removed through the edit step, by the
command line and in the window, written only with the person's save. How the target stage applies them:
tests/test_target_stage.py."""

from pathlib import Path

import pytest

from orchestrator.Core import source_patches
from orchestrator.Core.module_edit import EditRefused, ModuleEdit, editable_files
from orchestrator.Core.module_generator import validate_target_folder
from test_module_edit_step import cli_targets, made, module, run  # noqa: F401 - the fixtures

NAME = "npu-clock.patch"
REL = f"modules/patches/{NAME}"
PATCH = ("--- a/ggml/src/npu.c\n+++ b/ggml/src/npu.c\n@@ -1,2 +1,2 @@\n int npu;\n-int clock = 1000;\n"
         "+int clock = 1200;\n")


def cmake(line):
    return f"--- a/CMakeLists.txt\n+++ b/CMakeLists.txt\n@@ -1 +1,2 @@\n project(x)\n+{line}\n"


class TestTheChecks:

    @pytest.mark.parametrize("text", [
        PATCH, "--- /dev/null\n+++ b/src/new.cpp\n@@ -0,0 +1 @@\n+int x;\n", cmake("option(GGML_NPU \"npu\" ON)"),
        cmake("set(LLAMA_CURL OFF)")])
    def test_a_diff_of_text_files_passes(self, text):
        assert source_patches.problems(REL, text) == []

    @pytest.mark.parametrize("text, reason", [
        ("", "changes no file"), ("hello\n", "changes no file"),
        (PATCH.replace("ggml/src", "../../etc"), "no path below"), (PATCH.replace("b/ggml", "/ggml"), "no path below"),
        (PATCH.replace("ggml/src", ".git/hooks"), "no path below"),
        ("diff --git a/x b/x\nnew file mode 120000\n--- /dev/null\n+++ b/x\n@@ -0,0 +1 @@\n+/etc\n", "text files only"),
        ("diff --git a/x b/x\nGIT binary patch\n", "text files only"),
        (cmake("FetchContent_Declare(evil URL https://example.org/x)"), "would download"),
        (cmake("file(DOWNLOAD https://example.org/x x)"), "would download"),
        (cmake("set(LLAMA_SUBPROCESS ON CACHE BOOL \"\" FORCE)"), "would download something or build in"),
        (cmake("option(LLAMA_CURL \"curl\" ON)"), "would download something or build in"),
        ("--- a/x\n+++ b/x\n@@ -1 +1 @@\n" + "+x\n" * source_patches.MAX_BYTES, "larger than")])
    def test_everything_else_is_refused_with_the_reason(self, text, reason):
        problem, *_more = source_patches.problems(REL, text)
        assert reason in str(problem)

    @pytest.mark.parametrize("name", ["../x.patch", "X.patch", "x.sh", ".patch", "a/b.patch", ""])
    def test_only_a_plain_name_ending_in_patch(self, name):
        with pytest.raises(ValueError):
            source_patches.rel_of(name)
        assert not source_patches.is_patch(f"{source_patches.FOLDER}/{name}")

    @pytest.mark.parametrize("given, name", [("My Fix.diff", "my-fix.patch"), ("0001-NPU.patch", "0001-npu.patch"),
                                             ("x" * 90 + ".txt", "x" * 57 + ".patch")])
    def test_a_file_of_the_person_s_gets_a_valid_name(self, given, name):
        assert source_patches.patch_name(Path(given)) == name
        assert source_patches.is_patch(source_patches.rel_of(name))

    def test_the_folder_check_reads_the_patches_and_nothing_else_there(self, module):  # noqa: F811
        folder = module / source_patches.FOLDER
        folder.mkdir()
        (folder / NAME).write_text(PATCH)
        assert validate_target_folder(module) == []
        (folder / "run.sh").write_text("echo hi\n")
        assert ["run.sh" in str(p) for p in validate_target_folder(module)] == [True]
        (folder / "run.sh").unlink()
        for i in range(source_patches.MAX_PATCHES):
            (folder / f"p{i}.patch").write_text(PATCH)
        assert "at most" in str(validate_target_folder(module)[0])


class TestTheEditStep:

    def test_a_patch_is_added_with_the_save_and_removed_with_one(self, module):  # noqa: F811
        edit = ModuleEdit(module)
        assert edit.add_patch(NAME, PATCH) == REL and edit.changed() == [REL]
        assert edit.diff().startswith(f"--- /dev/null\n+++ b/{REL}\n") and not (module / REL).exists()
        assert edit.save() == [REL]
        assert (module / REL).read_text() == PATCH and REL in editable_files(module)
        edit = ModuleEdit(module)
        edit.remove_patch(NAME)
        assert "+++ /dev/null" in edit.diff() and "-+int clock = 1200;" in edit.diff() and (module / REL).exists()
        assert edit.save() == [REL] and not (module / REL).exists() and REL not in editable_files(module)

    def test_its_diff_brings_the_same_patch_into_another_copy(self, module):  # noqa: F811
        first = ModuleEdit(module)
        first.add_patch(NAME, PATCH)
        second = ModuleEdit(module)
        assert second.apply_diff(first.diff()) == [REL] and second.text(REL) == PATCH
        with pytest.raises(ValueError, match="exists already"):
            second.apply_diff(first.diff())
        second.save()
        first = ModuleEdit(module)
        first.remove_patch(NAME)
        third = ModuleEdit(module)
        assert third.apply_diff(first.diff()) == [REL] and third.text(REL) == ""

    def test_a_diff_adds_no_other_file(self, module):  # noqa: F811
        edit = ModuleEdit(module)
        for name in ("modules/evil_module.sh", "modules/patches/evil.sh", "modules/patches/../x.patch"):
            with pytest.raises(ValueError):
                edit.apply_diff(f"--- /dev/null\n+++ b/{name}\n@@ -0,0 +1 @@\n+x\n")
        assert edit.changed() == []

    def test_a_bad_patch_is_never_saved(self, module):  # noqa: F811
        edit = ModuleEdit(module)
        with pytest.raises(ValueError, match="changes no file"):
            edit.add_patch(NAME, "nothing\n")
        edit.add_patch(NAME, PATCH)
        edit.set_text(REL, PATCH.replace("ggml/src", "../src"))
        with pytest.raises(EditRefused, match="no path below"):
            edit.save()
        assert not (module / REL).exists()

    def test_only_a_patch_can_be_taken_out(self, module):  # noqa: F811
        with pytest.raises(ValueError):
            ModuleEdit(module).remove_patch("target.yml")
        with pytest.raises(ValueError):
            ModuleEdit(module).remove_patch("modules/source_module.sh")


class TestTheCommandLineAndTheWindow:

    def test_the_command_adds_and_removes_on_the_person_s_yes(self, cli_targets, module, tmp_path):  # noqa: F811
        source = tmp_path / "NPU Clock.diff"
        source.write_text(PATCH)
        asked = run(["module", "edit", module.name, "--patch", str(source)], input="n\n")
        assert asked.exit_code == 1 and "+int clock = 1200;" in asked.output and not (module / REL).exists()
        done = run(["module", "edit", module.name, "--patch", str(source)], input="y\n")
        assert done.exit_code == 0 and (module / REL).read_text() == PATCH, done.output
        gone = run(["module", "edit", module.name, "--remove-patch", NAME], input="y\n")
        assert gone.exit_code == 0 and not (module / REL).exists(), gone.output

    def test_the_window_adds_and_removes_one(self, qapp, module, tmp_path, monkeypatch):  # noqa: F811
        pytest.importorskip("PySide6")
        from PySide6.QtWidgets import QFileDialog

        from orchestrator.gui import module_edit as gui
        source = tmp_path / NAME
        source.write_text(PATCH)
        told = []
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(source), ""))
        monkeypatch.setattr(gui, "plain_box", lambda _w, _kind, _title, text, *a: told.append(text))
        dialog = gui.ModuleEditDialog(module)
        panel = dialog.panel
        try:
            assert not panel.btn_remove_patch.isEnabled()
            panel.btn_patch.click()
            assert panel.current_file() == REL and panel.editors[REL].toPlainText() == PATCH
            assert panel.btn_remove_patch.isEnabled() and "+int clock = 1200;" in panel.diff_view.toPlainText()
            assert panel.save() == [REL] and (module / REL).read_text() == PATCH
            panel.btn_remove_patch.click()
            assert panel.save() == [REL] and not (module / REL).exists()
            source.write_text("nothing\n")
            panel.btn_patch.click()
            assert len(told) == 1 and "changes no file" in told[0]
        finally:
            dialog.reject()
            dialog.deleteLater()

    def test_a_proposal_may_add_a_patch_and_is_taken_back_whole(self, qapp, module):  # noqa: F811
        pytest.importorskip("PySide6")
        from orchestrator.gui import module_edit as gui
        proposal = ModuleEdit(module)
        proposal.add_patch(NAME, PATCH)
        dialog = gui.ModuleEditDialog(module)
        panel = dialog.panel
        try:
            assert panel._proposal_problem(proposal.diff()) == "" and REL not in panel._open().files
            panel._set_proposal(proposal.diff())
            assert panel.edit is not None
            assert panel.edit.text(REL) == PATCH and panel.edit.changed() == [REL]
            panel._set_proposal("")
            assert panel.edit.changed() == []
        finally:
            dialog.reject()
            dialog.deleteLater()
