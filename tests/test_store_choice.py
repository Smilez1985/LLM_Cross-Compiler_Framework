"""The first choice of the knowledge base's store, asked once by the installers (`llm-cli knowledge storage choose`;
docs/DESIGN.md, Secrets, sign-in and accounts, step 1 of the account llmcf): Qdrant Edge, the default, or the
Markdown vault, kept as the setting knowledge_store. Once chosen (or changed by the person), it is never asked again;
where something is kept already, a different store is the change of store with everything taken over and checked."""

from pathlib import Path

import test_vault_store
from test_doctor_fixes import run_cli
from test_rag import make_rag  # noqa: F401 - the fixture

from orchestrator.Core import store_switch


def framework_of(rag):
    return test_vault_store.TestTheChangeOfStoreByThePerson().framework(rag)


def fill(rag):
    test_vault_store.TestTheChangeOfStore().fill(rag)


def state_of(rag) -> Path:
    return Path(rag.config.user_state_dir)


def test_without_a_terminal_nothing_is_chosen_and_the_installer_asks_next_time(make_rag, monkeypatch):
    rag = make_rag()
    fm = framework_of(rag)
    result, out = run_cli(fm, monkeypatch, "knowledge", "storage", "choose")
    assert result.exit_code == 0, out
    assert "Nothing was chosen" in out and "asks again" in out
    assert not store_switch.chosen(state_of(rag)) and not rag.vault_mode()


def test_enter_keeps_qdrant_edge_and_it_is_never_asked_again(make_rag, monkeypatch):
    rag = make_rag()
    fm = framework_of(rag)
    result, out = run_cli(fm, monkeypatch, "knowledge", "storage", "choose", terminal=True, answer="\n")
    assert result.exit_code == 0, out
    assert "Qdrant Edge (the default)" in out and "by words only" in out and "corrected through Ditto" in out
    assert "kept in Qdrant Edge" in out
    assert store_switch.read_choice(state_of(rag))["how"] == "kept" and store_switch.chosen(state_of(rag))
    result, out = run_cli(fm, monkeypatch, "knowledge", "storage", "choose", "vault", terminal=True, answer="y\n")
    assert "chosen before" in out and "knowledge storage switch" in out and not rag.vault_mode()


def test_the_vault_without_any_data_is_set_at_once_and_saved(make_rag, monkeypatch):
    rag = make_rag()
    fm = framework_of(rag)
    saved = []
    monkeypatch.setattr(rag.config, "save_user_config", lambda: saved.append(True) or True, raising=False)
    assert not store_switch.has_data(state_of(rag))
    result, out = run_cli(fm, monkeypatch, "knowledge", "storage", "choose", terminal=True, answer="vault\n")
    assert result.exit_code == 0, out
    assert "will be kept in the Markdown vault" in out and rag.vault_mode() and saved
    assert store_switch.read_choice(state_of(rag))["how"] == "set"


def test_with_data_a_different_store_is_the_change_with_everything_taken_over(make_rag, monkeypatch):
    rag = make_rag()
    fill(rag)
    fm = framework_of(rag)
    assert store_switch.has_data(state_of(rag))
    result, out = run_cli(fm, monkeypatch, "knowledge", "storage", "choose", "vault", terminal=True, answer="\n")
    assert result.exit_code == 0, out
    assert "Taken over:" in out and "Nothing was changed" in out and not rag.vault_mode()
    assert not store_switch.chosen(state_of(rag))   # the person said no: asked again next time
    result, out = run_cli(fm, monkeypatch, "knowledge", "storage", "choose", "vault", terminal=True, answer="y\n")
    assert result.exit_code == 0, out
    assert "kept in the Markdown vault now" in out and rag.vault_mode()
    assert store_switch.read_choice(state_of(rag))["how"] == "switched"


def test_setting_without_data_is_refused_where_a_store_has_a_folder(make_rag):
    import pytest
    rag = make_rag()
    fill(rag)
    with pytest.raises(store_switch.SwitchFailed, match="takes everything over"):
        store_switch.set_without_data(rag.config, state_of(rag), "vault")
    with pytest.raises(store_switch.SwitchFailed, match="no store"):
        store_switch.set_without_data(rag.config, state_of(rag), "elsewhere")
    assert not rag.vault_mode()


def test_a_change_the_person_made_counts_as_the_choice(make_rag):
    rag = make_rag()
    store_switch.write_record(state_of(rag), {"to": "vault", "from": "qdrant-edge"})
    assert store_switch.chosen(state_of(rag))
