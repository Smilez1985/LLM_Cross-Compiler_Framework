"""The variants of an entry in Ditto > Ditto's Archive... (step 3b of the archive's phase 2): shown in full with their
reason, scope and state, in both languages, and confirmed, taken back and removed by mouse."""

import pytest

pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)

from orchestrator.gui import ditto_archive_window as daw  # noqa: E402
from orchestrator.schemas.archive import CompetingClaim, VariantFact, VariantScope  # noqa: E402
from test_ditto_archive_gui import FakeArchive, make_entry, make_window, select, wait_until  # noqa: E402,F401

PAGE = "https://example3.org/notes"
QUOTE = "It stopped working on the Example Board 5 with kernel 6.12.4"


def claim(value="8 tops", **more):
    return CompetingClaim(value_type="number", value=value, text=f"It has {value}.",
                          evidence=["https://example2.org/b"], independent_sources=1, **more)


def full():
    parts = {"quote": QUOTE, "address": PAGE, "origin": "forum"}
    return claim(reason=VariantFact(text="It is overclocked.", words="stopped", **parts),
                 applies_to=[VariantScope(text="Seen on that board.", words="Example Board 5", scope="board", **parts)],
                 state="broken", state_fact=VariantFact(text="The driver is gone.", words="6.12.4", **parts))


class ActingArchive(FakeArchive):
    def __init__(self, entries):
        super().__init__(entries)
        self.acts = []

    def confirm_variant(self, entry_id, value):
        self.acts.append(("confirm", entry_id, value))

    def unconfirm_variant(self, entry_id, value):
        self.acts.append(("unconfirm", entry_id, value))

    def delete_variant(self, entry_id, value):
        self.acts.append(("delete", entry_id, value))


def test_a_variant_is_shown_in_full(qapp, make_window):  # noqa: F811
    window = make_window(FakeArchive([make_entry(1, competing=[full()])]))
    select(qapp, window, 0)
    text = window.lbl_detail.text()
    assert "Variant, kept apart: 8 tops (1 independent source(s), not confirmed)" in text
    assert f"Why it differs: It is overclocked. (forum: {PAGE})" in text
    assert "Applies to the board Example Board 5: Seen on that board." in text
    assert "State: broken since 6.12.4: The driver is gone." in text


def test_a_variant_is_shown_in_german(qapp, make_window):  # noqa: F811
    window = make_window(FakeArchive([make_entry(1, competing=[full(), claim("9 tops")])]))
    window.lang = "de"
    select(qapp, window, 0)
    text = window.lbl_detail.text()
    assert "Variante, getrennt aufbewahrt: 8 tops (1 unabhängige Quelle(n), nicht bestätigt)" in text
    assert "Gilt für das Board Example Board 5" in text and "funktioniert nicht mehr seit 6.12.4" in text
    assert "Warum sie abweicht: Grund unbekannt" in text and "Stand: unbekannt" in text


def test_the_buttons_act_on_the_chosen_variant(qapp, make_window, monkeypatch):  # noqa: F811
    archive = ActingArchive([make_entry(1, competing=[claim(), claim("9 tops", status="confirmed",
                                                                     confirmed_by="person")]), make_entry(2)])
    window = make_window(archive)
    buttons = (window.btn_variant_confirm, window.btn_variant_unconfirm, window.btn_variant_delete)
    select(qapp, window, 1)
    assert not window.cb_variant.isEnabled() and not any(b.isEnabled() for b in buttons)
    select(qapp, window, 0)
    assert [b.isEnabled() for b in buttons] == [True, False, True]
    window.btn_variant_confirm.click()
    wait_until(qapp, lambda: not window._jobs)
    select(qapp, window, 0)
    window.cb_variant.setCurrentIndex(1)
    assert [b.isEnabled() for b in buttons] == [False, True, True]
    window.btn_variant_unconfirm.click()
    wait_until(qapp, lambda: not window._jobs)
    select(qapp, window, 0)
    window.cb_variant.setCurrentIndex(1)
    answers = [False, True]
    monkeypatch.setattr(daw, "ask", lambda *a, **k: answers.pop(0))
    window.btn_variant_delete.click()
    assert [a[0] for a in archive.acts] == ["confirm", "unconfirm"]          # "No": nothing happens
    window.btn_variant_delete.click()
    wait_until(qapp, lambda: not window._jobs)
    first = window.entries[0].id
    assert archive.acts == [("confirm", first, "8 tops"), ("unconfirm", first, "9 tops"), ("delete", first, "9 tops")]
