"""Credential vault: keyring probe, explicit storage choices, format v3 (AES-256-GCM, entries bound to their name and
vault, Argon2id), rotation, the cross-process lock and cred/ records.

Keys and tokens are built at runtime; the keyring is in memory (or a fake backend), nothing leaves the machine.
"""

import base64
import io
import json
import os
import shlex
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import REPO_ROOT
from orchestrator.Core import secrets_manager as secrets_module
from orchestrator.Core import vault_key
from orchestrator.Core.doctor import Severity, check_secrets
from orchestrator.Core.secrets_manager import SecretsManager, credential_name, git_work_tree, origin_hash
from orchestrator.utils.file_lock import file_lock

KEY = "sk-" + "proj-" + "Vault0123456789abcdefABCDEF"
HF = "hf_" + "VaultTokenAbCdEfGhIjKlMnOpQrSt"
SERVICE = vault_key.KEYRING_SERVICE


@pytest.fixture(autouse=True)
def fresh_vault_state():
    """Each test probes its own keyring, asks its own passphrase and derives its own keys."""
    vault_key.reset_probe()
    vault_key.clear_derived_keys()
    yield
    vault_key.set_passphrase_prompt(None)
    vault_key.reset_probe()
    vault_key.clear_derived_keys()


@pytest.fixture
def use_backend():
    """Installs a keyring backend for one test (restored afterwards)."""
    keyring = pytest.importorskip("keyring")
    previous = keyring.get_keyring()

    def install(backend):
        keyring.set_keyring(backend)
        return backend

    yield install
    keyring.set_keyring(previous)


def backend_class(get=None, set_=None, delete=None, name="ScriptedKeyring", module=None):
    from keyring.backend import KeyringBackend

    class Scripted(KeyringBackend):
        priority = 1

        def __init__(self):
            super().__init__()
            self.store = {}

        def get_password(self, service, username):
            return get(self, service, username) if get else self.store.get((service, username))

        def set_password(self, service, username, password):
            if set_:
                return set_(self, service, username, password)
            self.store[(service, username)] = password

        def delete_password(self, service, username):
            if delete:
                return delete(self, service, username)
            self.store.pop((service, username), None)

    Scripted.__name__ = Scripted.__qualname__ = name
    if module:
        Scripted.__module__ = module
    return Scripted


def vault(tmp_path, **kwargs) -> SecretsManager:
    sm = SecretsManager(tmp_path / "state", **kwargs)
    assert sm.initialize(), sm.storage_error
    return sm


def failure(sm: SecretsManager) -> vault_key.StorageError:
    """The storage error of a vault whose initialize() failed (it always names one then)."""
    assert sm.storage_error is not None
    return sm.storage_error


def store_json(sm) -> dict:
    return json.loads(sm.secrets_file.read_text(encoding="utf-8"))


def key_slot(sm, previous=False) -> tuple:
    """(service, user) of the vault's key in the keyring: each vault has its own service."""
    service = vault_key.vault_service(store_json(sm)["vault_id"])
    return service, vault_key.KEY_ENTRY + (vault_key.PREVIOUS_SUFFIX if previous else "")


def all_bytes(folder: Path) -> bytes:
    return b"".join(p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file())


def helper_command(*argv) -> str:
    return subprocess.list2cmdline(argv) if os.name == "nt" else shlex.join(argv)


# ======================================================================================================
# Keyring
# ======================================================================================================

class TestKeyring:

    def test_keyring_holds_only_a_small_versioned_key(self, memory_keyring, tmp_path):
        sm = vault(tmp_path)
        assert sm.set_secret("hf_token", HF)

        value = memory_keyring.store[key_slot(sm)]
        assert value.startswith("v3:") and len(value) < 100
        assert (SERVICE, vault_key.KEY_ENTRY) not in memory_keyring.store, "a new vault has its own entry"
        data = store_json(sm)
        assert data["version"] == 3 and data["protection"] == "keyring"
        kid = value.split(":")[1]
        assert data["kid"] == kid and data["entries"]["hf_token"]["kid"] == kid
        assert vault_key.check_matches([vault_key.parse_key(value)], data["vault_id"], data["check"])
        assert vault(tmp_path).get_secret("hf_token") == HF

    def test_8kb_record_round_trips_while_the_keyring_entry_stays_small(self, memory_keyring, tmp_path):
        token = "eyJ" + "a" * 4000 + "." + "b" * 2000 + "." + "c" * 2200  # synthetic JWT-sized bundle, ~8 KB
        record = {"kind": "oauth", "access_token": token, "refresh_token": "r" * 64, "id_token": token[::-1],
                  "expires_at": 1_900_000_000, "client_id": "app-test-client"}
        name = credential_name("openai", "siwc")
        sm = vault(tmp_path)
        assert sm.set_record(name, record)

        assert vault(tmp_path).get_record(name) == {**record, "v": 1}
        assert all(len(v) < 100 for v in memory_keyring.store.values())
        assert len(sm.secrets_file.read_bytes()) > 8000

    def test_nothing_is_stored_in_plaintext(self, memory_keyring, tmp_path, monkeypatch):
        marker_key = "sk-" + "ant-" + "PlainMarker0123456789abcdef"
        marker_refresh = "rt-" + "PlainRefreshMarker0123456789"
        captured = []
        real_replace = os.replace

        def capture(src, dst):
            captured.append(Path(src).read_bytes())  # the temp file, just before it is put in place
            return real_replace(src, dst)

        monkeypatch.setattr(os, "replace", capture)
        sm = vault(tmp_path)
        assert sm.set_secret("cred/anthropic/api_key", marker_key)
        assert sm.set_record("cred/openai/siwc", {"kind": "oauth", "refresh_token": marker_refresh})
        assert sm.get_secret("cred/anthropic/api_key") == marker_key

        on_disk = all_bytes(tmp_path) + b"".join(captured)
        assert captured
        for marker in (marker_key, marker_refresh, "refresh_token"):
            assert marker.encode() not in on_disk, marker
        assert all(marker_key not in v and marker_refresh not in v for v in memory_keyring.store.values())

    def test_failing_keyring_gives_a_clear_error_and_writes_nothing(self, use_backend, tmp_path):
        def broken(*args):
            raise RuntimeError("Secret Service not available")

        backend = use_backend(backend_class(get=broken, set_=broken, delete=broken)())
        sm = SecretsManager(tmp_path / "state")

        assert sm.initialize() is False
        error = failure(sm)
        assert error.code == "storage.keyring_unavailable"
        for choice in ("secret_storage", "helper", "passphrase", "insecure", "ephemeral"):
            assert choice in error.message
        assert sm.set_secret("hf_token", HF) is False and sm.get_secret("hf_token") is None
        assert not (tmp_path / "state").exists() and backend.store == {}

    def test_a_keyring_that_keeps_nothing_is_not_used(self, use_backend, tmp_path):
        """Like keyring.backends.null: without the probe every secret would be written under a key that is gone at the
        next start."""
        use_backend(backend_class(get=lambda self, s, u: None, set_=lambda self, s, u, p: None)())
        sm = SecretsManager(tmp_path / "state")
        assert sm.initialize() is False
        assert failure(sm).code == "storage.keyring_unavailable"
        assert "does not keep" in failure(sm).message
        assert not (tmp_path / "state").exists()

    def test_hung_keyring_probe_times_out_within_three_seconds(self, use_backend, tmp_path):
        release = threading.Event()

        def hang(self, service, username, password):
            release.wait(30)

        backend = use_backend(backend_class(set_=hang)())
        try:
            start = time.monotonic()
            sm = SecretsManager(tmp_path / "state")
            assert sm.initialize() is False
            elapsed = time.monotonic() - start
            assert elapsed <= vault_key.PROBE_TIMEOUT + 1.0, elapsed
            assert failure(sm).code == "storage.keyring_unavailable"
            assert "did not answer" in failure(sm).message
            assert not (tmp_path / "state").exists() and backend.store == {}
        finally:
            release.set()

    def test_probe_runs_once_per_process(self, memory_keyring, tmp_path, monkeypatch):
        probes = []
        real_set = memory_keyring.set_password

        def counting_set(service, username, password):
            if service == vault_key.PROBE_SERVICE:
                probes.append(username)
            real_set(service, username, password)

        monkeypatch.setattr(memory_keyring, "set_password", counting_set)
        vault(tmp_path)
        vault(tmp_path)
        assert len(probes) == 1
        assert not any(service == vault_key.PROBE_SERVICE for service, _ in memory_keyring.store), \
            "the probe entry is removed"

    def test_windows_credentials_stay_on_the_local_machine(self, use_backend, tmp_path):
        seen = []

        def record_set(self, service, username, password):
            seen.append((service, username, getattr(self, "persist", None)))
            self.store[(service, username)] = password

        cls = backend_class(set_=record_set, name="WinVaultKeyring", module="keyring.backends.Windows")
        cls.persist = "enterprise"  # keyring's default, CRED_PERSIST_ENTERPRISE, roams
        use_backend(cls())

        sm = vault(tmp_path)
        assert sm.set_secret("hf_token", HF)

        assert any(s == vault_key.PROBE_SERVICE for s, _, _ in seen)
        assert any(u == vault_key.KEY_ENTRY for _, u, _ in seen)
        assert all(persist == "local machine" for _, _, persist in seen), seen

    def test_missing_key_for_an_existing_vault_is_reported_and_nothing_is_overwritten(self, memory_keyring,
                                                                                         tmp_path):
        sm = vault(tmp_path)
        assert sm.set_secret("hf_token", HF)
        before = sm.secrets_file.read_bytes()
        memory_keyring.store.clear()  # e.g. a new keyring after a reinstall

        fresh = vault(tmp_path)

        assert fresh._load_failed and fresh.load_error is not None and "missing" in fresh.load_error
        assert fresh.get_secret("hf_token") is None
        assert fresh.set_secret("cred/openai/api_key", KEY) is False
        assert fresh.secrets_file.read_bytes() == before
        assert not any(user == vault_key.KEY_ENTRY for _, user in memory_keyring.store), \
            "no new key for a vault with entries"
        finding = check_secrets(SimpleNamespace(secrets_manager=fresh))[0]
        assert finding.severity == Severity.ERROR and "missing" in finding.message

    def test_an_empty_vault_whose_key_is_gone_gets_a_new_key(self, memory_keyring, tmp_path):
        sm = vault(tmp_path)
        assert sm.set_secret("hf_token", HF) and sm.delete_secret("hf_token")
        memory_keyring.store.clear()
        fresh = vault(tmp_path)
        assert not fresh._load_failed, "nothing to lose"
        assert fresh.set_secret("cred/openai/api_key", KEY)
        assert vault(tmp_path).get_secret("cred/openai/api_key") == KEY


# ======================================================================================================
# Rotation
# ======================================================================================================

class TestRotation:

    def test_rotation_replaces_the_key_and_leaves_no_old_one(self, memory_keyring, tmp_path):
        sm = vault(tmp_path)
        assert sm.set_secret("hf_token", HF) and sm.set_secret("cred/openai/api_key", KEY)
        old_value = memory_keyring.store[key_slot(sm)]
        old_key = vault_key.parse_key(old_value)

        assert sm.rotate_key()

        new_value = memory_keyring.store[key_slot(sm)]
        assert new_value != old_value
        assert key_slot(sm, previous=True) not in memory_keyring.store
        assert old_value not in memory_keyring.store.values()
        data = store_json(sm)
        new_kid = vault_key.parse_key(new_value).kid
        assert data["kid"] == new_kid and {e["kid"] for e in data["entries"].values()} == {new_kid}
        same_id = vault_key.VaultKey(new_kid, old_key.key)
        for name, entry in data["entries"].items():
            for key in (old_key, same_id):
                with pytest.raises(vault_key.EntryUnreadable):
                    vault_key.unseal([key], data["vault_id"], name, entry)
        assert not vault_key.check_matches([old_key, same_id], data["vault_id"], data["check"])
        fresh = vault(tmp_path)
        assert fresh.get_secret("hf_token") == HF and fresh.get_secret("cred/openai/api_key") == KEY

    def test_interrupted_rotation_is_completed_on_the_next_start(self, memory_keyring, tmp_path, monkeypatch):
        sm = vault(tmp_path)
        assert sm.set_secret("hf_token", HF)

        def crash(path, data):
            raise OSError(28, "No space left on device")

        with monkeypatch.context() as m:
            m.setattr(SecretsManager, "_write_atomic", staticmethod(crash))
            assert sm.rotate_key() is False
        previous = key_slot(sm, previous=True)
        assert previous in memory_keyring.store, "the old key is kept until every entry is re-encrypted"
        assert sm.get_secret("hf_token") == HF

        fresh = vault(tmp_path)

        assert fresh.get_secret("hf_token") == HF
        assert previous not in memory_keyring.store
        current = vault_key.parse_key(memory_keyring.store[key_slot(fresh)])
        assert {e["kid"] for e in store_json(fresh)["entries"].values()} == {current.kid}

    def test_a_long_running_process_follows_a_rotation_by_another_one(self, memory_keyring, tmp_path):
        cli = vault(tmp_path)
        mcp = vault(tmp_path)
        assert cli.set_secret("hf_token", HF)
        assert mcp.get_secret("hf_token") == HF

        assert cli.rotate_key()

        assert mcp.get_secret("hf_token") == HF
        assert mcp.set_secret("cred/openai/api_key", KEY), "writes use the new key, never the removed one"
        fresh = vault(tmp_path)
        assert fresh.get_secret("hf_token") == HF and fresh.get_secret("cred/openai/api_key") == KEY
        kids = {e["kid"] for e in store_json(fresh)["entries"].values()}
        assert kids == {store_json(fresh)["kid"]}


# ======================================================================================================
# Location and locking
# ======================================================================================================

class TestLocationAndLock:

    @pytest.mark.parametrize("marker", ["dir", "file"], ids=["repository", "worktree"])
    def test_a_store_inside_a_git_work_tree_is_refused(self, memory_keyring, tmp_path, marker):
        repo = tmp_path / "checkout"
        repo.mkdir()
        if marker == "dir":
            (repo / ".git").mkdir()
        else:
            (repo / ".git").write_text("gitdir: /elsewhere/.git/worktrees/x\n")
        sm = SecretsManager(repo / "config")

        assert sm.initialize() is False
        assert failure(sm).code == "storage.in_git_tree" and str(repo) in failure(sm).message
        assert sm.set_secret("hf_token", HF) is False
        assert not (repo / "config").exists()
        assert git_work_tree(tmp_path / "elsewhere" / "secrets.store") is None

    @pytest.mark.skipif(os.name != "posix", reason="symlinks need privileges on Windows")
    def test_a_store_linked_into_a_git_work_tree_is_refused(self, memory_keyring, tmp_path):
        repo = tmp_path / "dotfiles"
        (repo / ".git").mkdir(parents=True)
        (tmp_path / "state").mkdir()
        os.symlink(repo / "secrets.store", tmp_path / "state" / "secrets.store")
        sm = SecretsManager(tmp_path / "state")
        assert sm.initialize() is False and failure(sm).code == "storage.in_git_tree"
        assert not (repo / "secrets.store").exists()

    def test_framework_boot_refuses_a_state_folder_inside_a_repository(self, make_framework, tmp_path,
                                                                          monkeypatch):
        repo = tmp_path / "project"
        (repo / ".git").mkdir(parents=True)
        monkeypatch.setenv("LLM_FRAMEWORK_HOME", str(repo / ".llm-framework"))
        fm = make_framework(initialize=False)
        assert fm.initialize() is False
        assert fm.init_error.code == "storage.in_git_tree"
        assert not (repo / ".llm-framework" / "secrets.store").exists()

    def test_a_writer_waits_for_the_lock_of_another_process(self, memory_keyring, tmp_path):
        sm = vault(tmp_path)
        held, release = threading.Event(), threading.Event()

        def other_process():
            with file_lock(sm.secrets_file.with_name("secrets.store.lock")):
                held.set()
                release.wait(10)

        holder = threading.Thread(target=other_process)
        holder.start()
        assert held.wait(10)
        timer = threading.Timer(0.5, release.set)
        timer.start()
        start = time.monotonic()
        assert sm.set_secret("hf_token", HF)
        assert time.monotonic() - start >= 0.4
        holder.join(10)
        assert vault(tmp_path).get_secret("hf_token") == HF

    def test_a_lock_held_too_long_fails_the_write_cleanly(self, memory_keyring, tmp_path, monkeypatch):
        sm = vault(tmp_path)
        assert sm.set_secret("hf_token", HF)
        before = sm.secrets_file.read_bytes()
        monkeypatch.setattr(secrets_module, "LOCK_TIMEOUT", 0.3)
        held, release = threading.Event(), threading.Event()

        def other_process():
            with file_lock(sm.secrets_file.with_name("secrets.store.lock")):
                held.set()
                release.wait(10)

        holder = threading.Thread(target=other_process)
        holder.start()
        try:
            assert held.wait(10)
            assert sm.set_secret("cred/openai/api_key", KEY) is False
            assert sm.secrets_file.read_bytes() == before
        finally:
            release.set()
            holder.join(10)

    def test_credential_lock_serializes_one_credential(self, memory_keyring, tmp_path):
        from orchestrator.utils.file_lock import LockTimeout
        sm = vault(tmp_path)
        results = []

        def second_refresh(name):
            try:
                with sm.credential_lock(name, timeout=0.2):
                    results.append(name)
            except LockTimeout:
                results.append("waited")

        locks = tmp_path / "state" / "locks"
        with sm.credential_lock("cred/openai/api_key"):
            assert len(list(locks.glob("*.lock"))) == 1, "the held credential's own lock file"
            for name in ("cred/openai/api_key", "cred/anthropic/api_key"):
                worker = threading.Thread(target=second_refresh, args=(name,))
                worker.start()
                worker.join(10)
        assert results == ["waited", "cred/anthropic/api_key"]
        if os.name != "nt":  # filelock removes a released lock file on Windows only; on POSIX both stay
            assert len(list(locks.glob("*.lock"))) == 2

    def test_two_processes_writing_at_once_lose_nothing(self, tmp_path):
        state = tmp_path / "state"
        assert vault(tmp_path, storage="insecure").set_secret("seed", "0")  # key file and vault exist
        script = (
            "import sys\n"
            "from pathlib import Path\n"
            "from orchestrator.Core.secrets_manager import SecretsManager\n"
            "sm = SecretsManager(Path(sys.argv[1]), storage='insecure')\n"
            "assert sm.initialize(), sm.storage_error\n"
            "for n in range(200):\n"
            "    assert sm.set_secret(f'{sys.argv[2]}-{n}', f'value-{sys.argv[2]}-{n}'), n\n"
        )
        env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}
        env["PYTHONPATH"] = str(REPO_ROOT)
        procs = [subprocess.Popen([sys.executable, "-c", script, str(state), name], env=env, cwd=tmp_path,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE) for name in ("gui", "mcp")]
        for proc in procs:
            _, err = proc.communicate(timeout=300)
            assert proc.returncode == 0, err.decode(errors="replace")[-2000:]

        fresh = vault(tmp_path, storage="insecure")
        names = fresh.list_secrets()
        assert len(names) == 401
        for name in ("gui", "mcp"):
            for n in (0, 99, 199):
                assert fresh.get_secret(f"{name}-{n}") == f"value-{name}-{n}"


# ======================================================================================================
# Explicit storage choices
# ======================================================================================================

class TestStorageChoices:

    def test_wrong_passphrase_leaves_the_vault_untouched(self, use_backend, tmp_path):
        use_backend(backend_class(get=lambda *a: None, set_=lambda *a: None)())  # no usable keyring at all
        prompts = []

        def prompt(new):
            prompts.append(new)
            return "correct horse battery staple"

        vault_key.set_passphrase_prompt(prompt)
        sm = vault(tmp_path, storage="passphrase")
        assert sm.set_secret("hf_token", HF)
        assert prompts == [True]
        before = sm.secrets_file.read_bytes()
        assert store_json(sm)["kdf"]["name"] == "argon2id"

        vault_key.clear_derived_keys()
        vault_key.set_passphrase_prompt(lambda new: "wrong horse battery staple")
        wrong = SecretsManager(tmp_path / "state", storage="passphrase")
        assert wrong.initialize() is False
        assert failure(wrong).code == "storage.wrong_passphrase"
        assert wrong.set_secret("cred/openai/api_key", KEY) is False and wrong.get_secret("hf_token") is None
        assert sm.secrets_file.read_bytes() == before
        assert sorted(p.name for p in sm.secrets_file.parent.glob(".*")) == []

        vault_key.set_passphrase_prompt(prompt)
        assert vault(tmp_path, storage="passphrase").get_secret("hf_token") == HF

    def test_passphrase_is_asked_once_per_process(self, memory_keyring, tmp_path):
        prompts = []
        vault_key.set_passphrase_prompt(lambda new: prompts.append(new) or "a long enough passphrase")
        assert vault(tmp_path, storage="passphrase").set_secret("hf_token", HF)
        assert vault(tmp_path, storage="passphrase").get_secret("hf_token") == HF
        assert prompts == [True]

    def test_passphrase_without_a_terminal_fails_clearly(self, memory_keyring, tmp_path, monkeypatch):
        monkeypatch.setattr(sys, "stdin", io.StringIO(""))
        monkeypatch.setenv("LLM_SECRET_PASSPHRASE", "never read from the environment")
        sm = SecretsManager(tmp_path / "state", storage="passphrase")
        assert sm.initialize() is False
        assert failure(sm).code == "storage.passphrase_needed"
        assert not (tmp_path / "state" / "secrets.store").exists()

    def test_argon2id_uses_the_second_recommendation_of_rfc_9106(self):
        """RFC 9106 section 4: t=3 passes, 64 MiB, p=4 lanes, a 128-bit salt and a 256-bit tag."""
        params = vault_key.new_argon2_params()
        assert (params["name"], params["t"], params["m"], params["p"]) == ("argon2id", 3, 64 * 1024, 4)
        assert len(base64.b64decode(params["salt"])) == 16 and params["salt"] != vault_key.new_argon2_params()["salt"]
        key = vault_key.derive_key("secret", params)
        assert len(key) == 32 and key == vault_key.derive_key("secret", params) != vault_key.derive_key("other", params)

    @pytest.mark.parametrize("change", [
        {"t": 1}, {"t": 10 ** 6}, {"m": 8 * 1024}, {"m": 2 ** 30}, {"p": 0}, {"p": 1000}, {"t": True}, {"t": "3"},
        {"m": 65536.0}, {"name": "scrypt"}, {"salt": "!!"}, {"salt": "c2hvcnQ="}, {"salt": None}])
    def test_tampered_key_derivation_parameters_are_refused(self, change):
        params = {**vault_key.new_argon2_params(), **change}
        with pytest.raises(vault_key.StorageError):
            vault_key.derive_key("secret", params)

    def test_a_computer_without_argon2id_says_so(self, monkeypatch):
        def unsupported(**kwargs):
            raise vault_key.UnsupportedAlgorithm("argon2id")

        monkeypatch.setattr(vault_key, "Argon2id", unsupported)
        with pytest.raises(vault_key.StorageUnavailable) as error:
            vault_key.derive_key("secret", vault_key.new_argon2_params())
        assert error.value.code == "storage.unavailable" and "Argon2id" in error.value.message

    def test_credential_helper_runs_without_a_shell(self, use_backend, tmp_path):
        use_backend(backend_class(get=lambda *a: None, set_=lambda *a: None)())
        script = tmp_path / "helper.py"
        script.write_text("print('helper-output-' + 'x' * 40)\n")
        marker = tmp_path / "shell-ran"
        command = helper_command(sys.executable, str(script), "$(touch " + str(marker) + ")", ";", "rm", "-rf", "/")

        sm = vault(tmp_path, storage="helper", helper=command)
        assert sm.set_secret("hf_token", HF)
        assert not marker.exists()
        assert store_json(sm)["protection"] == "helper"
        vault_key.clear_derived_keys()
        assert vault(tmp_path, storage="helper", helper=command).get_secret("hf_token") == HF

        other = tmp_path / "other.py"
        other.write_text("print('another-output-' + 'y' * 40)\n")
        before = sm.secrets_file.read_bytes()
        vault_key.clear_derived_keys()
        mismatch = SecretsManager(tmp_path / "state", storage="helper", helper=helper_command(sys.executable, str(other)))
        assert mismatch.initialize() is False and failure(mismatch).code == "storage.helper_mismatch"
        assert sm.secrets_file.read_bytes() == before

    def test_failing_helper_explains_without_leaking(self, memory_keyring, tmp_path):
        leaked = "sk-" + "proj-" + "LeakedFromStderr0123456789"
        script = tmp_path / "fail.py"
        script.write_text(f"import sys\nprint('stdout-secret-value')\nprint('denied {leaked}', file=sys.stderr)\n"
                          "sys.exit(3)\n")
        sm = SecretsManager(tmp_path / "state", storage="helper", helper=helper_command(sys.executable, str(script)))
        assert sm.initialize() is False
        message = failure(sm).message
        assert failure(sm).code == "storage.helper_failed" and "exit code 3" in message
        assert leaked not in message and "stdout-secret-value" not in message
        assert not (tmp_path / "state" / "secrets.store").exists()

        empty = SecretsManager(tmp_path / "state2", storage="helper", helper="")
        assert empty.initialize() is False and "secret_helper" in failure(empty).message

    def test_insecure_key_file_only_when_chosen(self, use_backend, tmp_path):
        use_backend(backend_class(get=lambda *a: None, set_=lambda *a: None)())
        assert SecretsManager(tmp_path / "state").initialize() is False
        key_file = tmp_path / "state" / "secrets.store.insecure-key"
        assert not key_file.exists(), "never a silent fallback"

        sm = vault(tmp_path, storage="insecure")
        assert sm.set_secret("hf_token", HF)
        content = json.loads(key_file.read_text())
        assert "NOT ENCRYPTED AT REST" in content["warning"] and content["current"].startswith("v3:")
        if os.name == "posix":
            assert key_file.stat().st_mode & 0o777 == 0o600
        assert store_json(sm)["protection"] == "insecure"
        findings = check_secrets(SimpleNamespace(secrets_manager=sm))
        assert any(f.code == "secrets.storage" and f.severity == Severity.WARN for f in findings)
        assert vault(tmp_path, storage="insecure").get_secret("hf_token") == HF

    def test_ephemeral_keeps_everything_in_memory(self, use_backend, tmp_path):
        use_backend(backend_class(get=lambda *a: None, set_=lambda *a: None)())
        sm = vault(tmp_path, storage="ephemeral")
        assert sm.set_secret("cred/openai/api_key", KEY) and sm.get_secret("cred/openai/api_key") == KEY
        assert sm.list_secrets() == ["cred/openai/api_key"]
        assert sm.rotate_key() and sm.get_secret("cred/openai/api_key") == KEY
        assert sm.delete_secret("cred/openai/api_key") and sm.get_secret("cred/openai/api_key") is None
        assert not (tmp_path / "state").exists(), "nothing is written, not even the audit log"
        findings = check_secrets(SimpleNamespace(secrets_manager=sm))
        assert any(f.code == "secrets.storage" and f.severity == Severity.INFO for f in findings)

    def test_ephemeral_from_the_environment_boots_without_a_keyring(self, make_framework, memory_keyring,
                                                                    tmp_path, monkeypatch):
        def broken(*args):
            raise RuntimeError("no keyring in CI")

        monkeypatch.setattr(memory_keyring, "set_password", broken)
        monkeypatch.setenv("LLM_SECRET_STORAGE", "ephemeral")
        fm = make_framework()
        assert fm.secrets_manager.storage_mode == "ephemeral"
        assert fm.secrets_manager.set_secret("hf_token", HF)
        assert not (tmp_path / "state" / "secrets.store").exists()

    def test_unknown_storage_choice_is_an_error(self, memory_keyring, tmp_path):
        sm = SecretsManager(tmp_path / "state", storage="cloud")
        assert sm.initialize() is False and failure(sm).code == "storage.invalid_mode"

    def test_vault_of_another_protection_is_not_opened(self, memory_keyring, tmp_path):
        sm = vault(tmp_path)
        assert sm.set_secret("hf_token", HF)
        before = sm.secrets_file.read_bytes()
        other = SecretsManager(tmp_path / "state", storage="insecure")
        assert other.initialize() is False
        assert failure(other).code == "storage.mode_mismatch" and "'keyring'" in failure(other).message
        assert sm.secrets_file.read_bytes() == before
        assert not (tmp_path / "state" / "secrets.store.insecure-key").exists()

    def test_change_storage_moves_the_vault_and_removes_the_old_key(self, memory_keyring, tmp_path):
        saved = {}
        config = SimpleNamespace(user_state_dir=tmp_path / "state", config_dir=tmp_path / "configs",
                                 set=lambda k, v: saved.__setitem__(k, v),
                                 save_user_config=lambda: saved.__setitem__("saved", True))
        sm = SecretsManager(SimpleNamespace(config=config))
        assert sm.initialize() and sm.set_secret("hf_token", HF)
        slot = key_slot(sm)

        assert sm.change_storage("insecure")

        assert slot not in memory_keyring.store
        assert saved == {"secret_storage": "insecure", "saved": True}
        assert store_json(sm)["protection"] == "insecure"
        assert vault(tmp_path, storage="insecure").get_secret("hf_token") == HF

        vault_key.set_passphrase_prompt(lambda new: "moving to a passphrase")
        assert sm.change_storage("passphrase")
        assert not (tmp_path / "state" / "secrets.store.insecure-key").exists()
        assert vault(tmp_path, storage="passphrase").get_secret("hf_token") == HF
        with pytest.raises(vault_key.StorageError):
            sm.change_storage("ephemeral")

    def test_leaving_a_passphrase_forgets_its_keys_and_the_keyring_is_probed_anew(self, memory_keyring, tmp_path,
                                                                                    monkeypatch):
        """change_storage: the keys derived from the old passphrase leave this process (clear_derived_keys), and a
        move to the keyring probes it again (reset_probe), since the person may have unlocked it meanwhile."""
        config = SimpleNamespace(user_state_dir=tmp_path / "state", config_dir=tmp_path / "configs",
                                 set=lambda k, v: None, save_user_config=lambda: True)
        sm = SecretsManager(SimpleNamespace(config=config))
        assert sm.initialize() and sm.set_secret("hf_token", HF)
        vault_key.set_passphrase_prompt(lambda new: "a passphrase for now")
        assert sm.change_storage("passphrase")
        assert vault_key._derived_cache
        probes = []
        real_reset = vault_key.reset_probe
        monkeypatch.setattr(vault_key, "reset_probe", lambda: (probes.append(1), real_reset()))
        assert sm.change_storage("keyring")
        assert probes == [1] and not vault_key._derived_cache
        assert sm.get_secret("hf_token") == HF


# ======================================================================================================
# Format v3
# ======================================================================================================

def rewrite(sm, change) -> bytes:
    """Changes the vault file by hand; returns its bytes."""
    data = store_json(sm)
    change(data)
    sm.secrets_file.write_text(json.dumps(data), encoding="utf-8")
    return sm.secrets_file.read_bytes()


def flip(text: str) -> str:
    """The base64 text with one bit of its last byte changed."""
    raw = bytearray(base64.b64decode(text))
    raw[-1] ^= 1
    return base64.b64encode(bytes(raw)).decode()


class TestFormat:

    def test_an_entry_is_aes_256_gcm_bound_to_the_format_the_vault_and_its_name(self, memory_keyring, tmp_path):
        """Opened with cryptography's AESGCM alone, so the format is what the design says."""
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        sm = vault(tmp_path)
        assert sm.set_secret("hf_token", HF)
        data = store_json(sm)
        kind, kid, key = memory_keyring.store[key_slot(sm)].split(":")
        raw = base64.urlsafe_b64decode(key)
        entry = data["entries"]["hf_token"]
        assert (kind, len(raw)) == ("v3", 32) and set(entry) == {"kid", "nonce", "ct"} and entry["kid"] == kid
        nonce, sealed = base64.b64decode(entry["nonce"]), base64.b64decode(entry["ct"])
        assert len(nonce) == 12 and len(sealed) == len(HF) + 16, "the 128-bit tag is part of ct"
        bound = b"llmcf-vault/v3\0" + data["vault_id"].encode() + b"\0hf_token"
        assert AESGCM(raw).decrypt(nonce, sealed, bound) == HF.encode()

    def test_every_encryption_has_a_new_nonce(self, memory_keyring, tmp_path):
        sm = vault(tmp_path)
        nonces = set()
        for _ in range(20):
            assert sm.set_secret("hf_token", HF)
            data = store_json(sm)
            nonces |= {data["entries"]["hf_token"]["nonce"], data["check"]["nonce"]}
        assert len(nonces) == 40

    def test_an_entry_under_another_name_does_not_open(self, memory_keyring, tmp_path):
        sm = vault(tmp_path)
        assert sm.set_secret("hf_token", HF) and sm.set_secret("github_token", "gh-placeholder-token")

        def swap(data):
            entries = data["entries"]
            entries["hf_token"], entries["github_token"] = entries["github_token"], entries["hf_token"]

        rewrite(sm, swap)
        fresh = vault(tmp_path)
        assert fresh.get_secret("hf_token") is None and fresh.get_secret("github_token") is None
        assert "DECRYPTION_FAIL" in fresh.audit_log_file.read_text()

    def test_an_entry_of_another_vault_does_not_open_even_with_the_same_key(self):
        key = vault_key.new_key()
        entry = key.seal("a" * 16, "hf_token", HF.encode())
        assert vault_key.unseal([key], "a" * 16, "hf_token", entry) == HF.encode()
        with pytest.raises(vault_key.EntryUnreadable):
            vault_key.unseal([key], "b" * 16, "hf_token", entry)

    @pytest.mark.parametrize("part", ["nonce", "ct"])
    def test_a_changed_entry_is_not_read_and_the_others_are(self, memory_keyring, tmp_path, part):
        sm = vault(tmp_path)
        assert sm.set_secret("hf_token", HF) and sm.set_secret("github_token", "gh-placeholder-token")
        rewrite(sm, lambda data: data["entries"]["hf_token"].update({part: flip(data["entries"]["hf_token"][part])}))
        fresh = vault(tmp_path)
        assert fresh.get_secret("hf_token") is None
        assert fresh.get_secret("github_token") == "gh-placeholder-token"

    @pytest.mark.parametrize("entry", [{"nonce": "!!"}, {"nonce": "AAAA"}, {"ct": ""}, {"ct": "ä"}, {"kid": "00000000"}])
    def test_a_damaged_entry_raises_one_kind_of_error(self, entry):
        key = vault_key.VaultKey("12345678", b"k" * 32)
        with pytest.raises(vault_key.EntryUnreadable):
            vault_key.unseal([key], "a" * 16, "hf_token", {**key.seal("a" * 16, "hf_token", b"x"), **entry})

    def test_the_check_token_is_no_entry(self, memory_keyring, tmp_path):
        """Its name is one no secret can have, so it is never an entry's value, nor an entry the check token."""
        sm = vault(tmp_path)
        assert sm.set_secret(vault_key.CHECK_NAME, "x") is False
        rewrite(sm, lambda data: data["entries"].update(hf_token=data["check"]))
        assert vault(tmp_path).get_secret("hf_token") is None

    @pytest.mark.parametrize("change, reason", [
        (lambda data: data.update(version=2), "version 2"),
        (lambda data: data.update(version=4), "version 4"),
        (lambda data: data.pop("version"), "no format version"),
        (lambda data: data.update(version=True), "no format version"),
        (lambda data: data.pop("check"), "damaged header"),
        (lambda data: data.update(vault_id="../x"), "damaged header"),
        (lambda data: data.pop("kid"), "damaged header"),
        (lambda data: data.pop("protection"), "damaged header"),
        (lambda data: data.update(kdf=[]), "damaged header"),
        (lambda data: data.pop("entries"), "no entries"),
        (lambda data: data["entries"]["hf_token"].pop("nonce"), "damaged entry"),
    ], ids=["v2", "v4", "no-version", "bool", "no-check", "vault-id", "no-kid", "no-protection", "kdf", "no-entries",
            "entry"])
    def test_another_version_or_a_damaged_file_is_refused_and_never_written(self, memory_keyring, tmp_path, change,
                                                                            reason):
        sm = vault(tmp_path)
        assert sm.set_secret("hf_token", HF)
        before, keys = rewrite(sm, change), dict(memory_keyring.store)
        fresh = vault(tmp_path)
        assert fresh.load_error is not None and reason in fresh.load_error
        assert fresh.get_secret("hf_token") is None and fresh.set_secret("github_token", "x") is False
        assert fresh.rotate_key() is False and fresh.secrets_file.read_bytes() == before
        assert memory_keyring.store == keys
        finding = check_secrets(SimpleNamespace(secrets_manager=fresh))[0]
        assert finding.severity == Severity.ERROR and reason in finding.message

    def test_a_flat_store_of_name_and_token_is_refused(self, memory_keyring, tmp_path):
        store = tmp_path / "state" / "secrets.store"
        store.parent.mkdir()
        store.write_text(json.dumps({"hf_token": "gAAAAABkZ1"}))
        sm = vault(tmp_path)
        assert sm.load_error is not None and "no format version" in sm.load_error
        assert sm.set_secret("hf_token", HF) is False and not memory_keyring.store

    def test_a_store_in_the_config_folder_is_left_alone(self, memory_keyring, tmp_path):
        other = SecretsManager(tmp_path / "configs")
        assert other.initialize() and other.set_secret("hf_token", HF)
        config = SimpleNamespace(user_state_dir=tmp_path / "state", config_dir=tmp_path / "configs")
        sm = SecretsManager(SimpleNamespace(config=config))
        assert sm.initialize() and sm.list_secrets() == [] and sm.load_error is None
        assert sorted(p.name for p in (tmp_path / "state").iterdir() if p.suffix != ".lock") == ["secrets.store"]

    @pytest.mark.parametrize("value", ["", "v2:12345678:" + "A" * 43 + "=", "A" * 43 + "=", "v3:xyz:" + "A" * 43 + "=",
                                       "v3:12345678:" + "A" * 40, "v3:12345678:" + "A" * 43 + "=x"])
    def test_only_a_key_of_this_format_is_a_key(self, value):
        with pytest.raises(ValueError):
            vault_key.parse_key(value)

    def test_a_key_survives_its_stored_form_and_never_shows_in_a_repr(self):
        key = vault_key.new_key()
        assert vault_key.parse_key(vault_key.format_key(key) + "\n") == key and len(key.key) == 32
        assert repr(key.key) not in repr(key)

    def test_a_provider_key_name_is_a_name_like_any_other(self, memory_keyring, tmp_path):
        """The key of a provider is stored under its cred/ name only; no other name leads to it."""
        sm = vault(tmp_path)
        assert sm.set_secret("cred/openai/api_key", KEY)
        assert sm.get_record("cred/openai/api_key") == {"v": 1, "kind": "api_key", "secret": KEY}
        assert sm.get_secret("openai" + "_api_key") is None and sm.list_secrets() == ["cred/openai/api_key"]
        assert sm.get_record("hf_token") is None, "only credentials have records"
        assert sm.delete_secret("cred/openai/api_key") and sm.list_secrets() == []


class TestRecords:

    def test_credential_names_and_origins(self):
        assert credential_name("anthropic", "api_key") == "cred/anthropic/api_key"
        bound = credential_name("lmstudio", "key", origin="http://127.0.0.1:1234/v1")
        assert bound.startswith("cred/lmstudio/key@") and len(bound.split("@")[1]) == 16
        assert origin_hash("HTTP://LocalHost/v1") == origin_hash("http://localhost:80")
        assert origin_hash("https://localhost") != origin_hash("http://localhost")
        for bad in (("Anthropic", "api_key"), ("a/b", "api_key"), ("x", "")):
            with pytest.raises(ValueError):
                credential_name(*bad)
        with pytest.raises(ValueError):
            origin_hash("file:///etc/passwd")

    @pytest.mark.parametrize("name, record", [
        ("hf_token", {"kind": "api_key", "secret": "x"}),
        ("cred/openai/api_key", {"kind": "password", "secret": "x"}),
        ("cred/openai/api_key", {"kind": "api_key", "secret": float("nan")}),
        ("cred/openai/api_key", {"kind": "api_key", "secret": object()}),
        ("cred/openai/api_key", {"kind": "api_key", "secret": "x" * 70_000}),
    ], ids=["not-cred", "kind", "nan", "object", "too-large"])
    def test_invalid_records_are_refused(self, memory_keyring, tmp_path, name, record):
        sm = vault(tmp_path)
        assert sm.set_record(name, record) is False
        assert sm.list_secrets() == []

    def test_reads_are_audited_once_per_process(self, memory_keyring, tmp_path):
        sm = vault(tmp_path)
        assert sm.set_secret("hf_token", HF)
        for _ in range(3):
            assert sm.get_secret("hf_token") == HF
        assert vault(tmp_path).get_secret("hf_token") == HF
        log = sm.audit_log_file.read_text()
        assert log.count("ACTION=READ KEY=hf_token") == 1
        assert log.count("ACTION=WRITE KEY=hf_token") == 1
        assert HF not in log


# ======================================================================================================
# Review findings (adversarial pass)
# ======================================================================================================

def lock_is_free(sm) -> bool:
    """True when another process could take the vault lock right now."""
    from orchestrator.utils.file_lock import LockTimeout
    try:
        with file_lock(sm.secrets_file.with_name("secrets.store.lock"), timeout=0.2):
            return True
    except LockTimeout:
        return False


class TestReviewFindings:

    @pytest.mark.parametrize("action", ["rotate", "change_storage"])
    def test_rotating_one_vault_never_removes_the_key_of_another(self, memory_keyring, tmp_path, action):
        """Two LLM_FRAMEWORK_HOME folders of one user: rotating (or moving) one used to delete the keyring
        entry both shared, so the other vault could never be read again."""
        profile_a, profile_b = vault(tmp_path / "a"), vault(tmp_path / "b")
        assert profile_a.set_secret("hf_token", "token-of-a") and profile_b.set_secret("hf_token", "token-of-b")
        assert key_slot(profile_a) != key_slot(profile_b)

        assert profile_a.rotate_key() if action == "rotate" else profile_a.change_storage("insecure")

        other = vault(tmp_path / "b")
        assert not other._load_failed, other.load_error
        assert other.get_secret("hf_token") == "token-of-b"

    def test_a_passphrase_prompt_never_holds_the_vault_lock(self, memory_keyring, tmp_path):
        """A passphrase prompt left open (or a slow helper) must not make the writes of the GUI or the MCP
        server time out: a lost write of a rotated refresh token signs the user out."""
        passphrase = "a long enough passphrase"
        vault_key.set_passphrase_prompt(lambda new: passphrase)
        assert vault(tmp_path, storage="passphrase").set_secret("hf_token", HF)
        vault_key.clear_derived_keys()

        free_while_asked = []

        def prompt(new):
            free_while_asked.append((new, lock_is_free(sm)))
            return passphrase

        vault_key.set_passphrase_prompt(prompt)
        sm = SecretsManager(tmp_path / "state", storage="passphrase")
        assert sm.initialize()  # opening an existing vault
        assert sm.rotate_key()  # the new passphrase of a rotation
        vault_key.clear_derived_keys()  # as in another process after this rotation
        other = vault(tmp_path, storage="passphrase")
        assert sm.rotate_key()
        assert other.set_secret("github_token", "gh-placeholder-token")  # a write after a rotation elsewhere

        assert len(free_while_asked) >= 4
        assert all(free for _, free in free_while_asked), free_while_asked
        assert vault(tmp_path, storage="passphrase").get_secret("github_token") == "gh-placeholder-token"

    def test_secrets_work_without_a_user_name(self, memory_keyring, tmp_path, monkeypatch):
        """A container with an arbitrary uid has no USER variable and no passwd entry: getpass.getuser()
        raises, and that broke every read and write (the audit log was written outside its try)."""
        import getpass

        def no_user():
            raise OSError("No username set in the environment")

        monkeypatch.setattr(getpass, "getuser", no_user)
        sm = vault(tmp_path)
        assert sm.set_secret("hf_token", HF) and sm.get_secret("hf_token") == HF
        assert "ACTION=WRITE KEY=hf_token" in sm.audit_log_file.read_text()

    def test_names_and_user_names_never_forge_audit_lines(self, memory_keyring, tmp_path, monkeypatch):
        forged = "hf_token\n[2026-01-01T00:00:00] USER=root ACTION=DELETE KEY=github_token STATUS=SUCCESS"
        monkeypatch.setenv("USER", "alice\nUSER=root")
        monkeypatch.setenv("LOGNAME", "alice\nUSER=root")
        sm = vault(tmp_path)
        assert sm.set_secret(forged, "x") is False, "a name with a line break is refused"
        assert sm.set_secret("hf_token", HF)

        lines = sm.audit_log_file.read_text().splitlines()
        assert len(lines) == 1 and "USER=alice\\nUSER=root" in lines[0]
        assert not any(line.startswith("USER=") or "ACTION=DELETE" in line for line in lines)

    @pytest.mark.parametrize("url", ["http://evil.example\\@127.0.0.1:1234/v1", "http://user:" + "pw-123" + "@127.0.0.1:1234",
                                     "http://127.0.0.1:1234 /v1", "http://127.0.0.1:1234\n/v1", "http://[::1"])
    def test_origins_that_parsers_disagree_on_are_refused(self, url):
        """urllib reads http://evil\\@127.0.0.1 as 127.0.0.1; a client may send it to evil. The key of the
        local engine must never be looked up for it. The error never repeats the URL (it may hold a password)."""
        with pytest.raises(ValueError) as error:
            origin_hash(url)
        assert "pw-123" not in str(error.value) and "evil" not in str(error.value)

    def test_the_same_origin_written_differently_has_one_hash(self):
        assert origin_hash("http://bücher.example") == origin_hash("http://xn--bcher-kva.example:80")
        assert origin_hash("https://Example.COM./v1") == origin_hash("https://example.com:443")

    def test_a_keyring_error_during_rotation_returns_false_and_keeps_the_vault(self, use_backend, tmp_path):
        failing = {"on": False}

        def set_password(self, service, username, password):
            if failing["on"] and username == vault_key.KEY_ENTRY:
                raise RuntimeError("the keyring refused the write")
            self.store[(service, username)] = password

        use_backend(backend_class(set_=set_password)())
        sm = vault(tmp_path)
        assert sm.set_secret("hf_token", HF)
        before = sm.secrets_file.read_bytes()
        failing["on"] = True

        assert sm.rotate_key() is False

        failing["on"] = False
        assert sm.secrets_file.read_bytes() == before
        assert vault(tmp_path).get_secret("hf_token") == HF

    def test_replacing_the_vault_is_retried_while_windows_holds_it_open(self, memory_keyring, tmp_path,
                                                                          monkeypatch):
        """On Windows os.replace fails while a reader (another process, a virus scanner) has the file open."""
        sm = vault(tmp_path)
        assert sm.set_secret("hf_token", HF)
        real_replace, busy = os.replace, {"left": 2}

        def sharing_violation(src, dst):
            if busy["left"]:
                busy["left"] -= 1
                raise PermissionError(13, "The process cannot access the file")
            return real_replace(src, dst)

        from orchestrator.utils import atomic   # the retry lives there since chain c1-imports
        monkeypatch.setattr(atomic, "REPLACE_RETRIES", 3)
        monkeypatch.setattr(os, "replace", sharing_violation)
        assert sm.set_secret("github_token", "gh-placeholder-token")
        busy["left"] = 10
        before = sm.secrets_file.read_bytes()
        assert sm.set_secret("github_token", "another-placeholder") is False
        assert sm.secrets_file.read_bytes() == before
        assert list(sm.secrets_file.parent.glob(".*.tmp")) == []

    def test_a_hung_keyring_backend_lookup_times_out(self, tmp_path, monkeypatch):
        """Choosing the backend asks D-Bus (Secret Service) on Linux, which can hang outside the probe."""
        import keyring
        release = threading.Event()
        monkeypatch.setattr(keyring, "get_keyring", lambda: release.wait(30))
        try:
            start = time.monotonic()
            sm = SecretsManager(tmp_path / "state")
            assert sm.initialize() is False
            assert time.monotonic() - start <= vault_key.PROBE_TIMEOUT + 1.0
            assert failure(sm).code == "storage.keyring_unavailable"
            start = time.monotonic()
            assert vault_key.keyring_usable() is False and time.monotonic() - start < 1.0, "cached"
        finally:
            release.set()

    def test_a_plaintext_keyring_backend_is_never_used_silently(self, use_backend, tmp_path):
        """keyrings.alt (pulled in by some distributions) can become the default on a headless machine: the
        vault key would sit unencrypted in a file, i.e. secret_storage 'insecure' that nobody chose."""
        backend = use_backend(backend_class(name="PlaintextKeyring", module="keyrings.alt.file")())
        sm = SecretsManager(tmp_path / "state")
        assert sm.initialize() is False
        assert failure(sm).code == "storage.keyring_unavailable"
        assert "keyrings.alt.file.PlaintextKeyring" in failure(sm).message
        assert "without encryption" in failure(sm).message and "insecure" in failure(sm).message
        assert backend.store == {} and not (tmp_path / "state" / "secrets.store").exists()
        assert vault(tmp_path, storage="insecure").set_secret("hf_token", HF), "an explicit choice still works"

    def test_the_audit_key_stays_on_the_local_machine(self, use_backend):
        """The keyring probe sets persist on the backend that _audit_key then writes with."""
        from orchestrator.tools import framework_tools
        seen = []

        def record_set(self, service, username, password):
            seen.append((username, getattr(self, "persist", None)))
            self.store[(service, username)] = password

        cls = backend_class(set_=record_set, name="WinVaultKeyring", module="keyring.backends.Windows")
        cls.persist = "enterprise"
        use_backend(cls())
        assert framework_tools._audit_key(SimpleNamespace(secrets_manager=None))
        assert (framework_tools.AUDIT_KEY_ID, "local machine") in seen, seen

    def test_a_decomposed_passphrase_opens_the_vault(self, memory_keyring, tmp_path):
        import unicodedata
        typed = "Grüße aus Köln, Passphrase"
        vault_key.set_passphrase_prompt(lambda new: unicodedata.normalize("NFC", typed))
        assert vault(tmp_path, storage="passphrase").set_secret("hf_token", HF)
        vault_key.clear_derived_keys()
        vault_key.set_passphrase_prompt(lambda new: unicodedata.normalize("NFD", typed))
        assert vault(tmp_path, storage="passphrase").get_secret("hf_token") == HF

    def test_a_storage_change_that_cannot_be_saved_says_what_to_set(self, memory_keyring, tmp_path, caplog):
        config = SimpleNamespace(user_state_dir=tmp_path / "state", config_dir=tmp_path / "configs",
                                 set=lambda k, v: True, save_user_config=lambda: False)
        sm = SecretsManager(SimpleNamespace(config=config))
        assert sm.initialize() and sm.set_secret("hf_token", HF)
        assert sm.change_storage("insecure")
        assert "secret_storage: insecure" in caplog.text

    def test_a_folder_that_cannot_be_written_does_not_stop_the_start(self, memory_keyring, tmp_path, monkeypatch):
        """The first start records the new vault's key id; a read-only folder must not stop the commands that
        need no secret, and the key is kept for the first write that succeeds."""
        def read_only(path, data):
            raise PermissionError(13, "Read-only file system")

        with monkeypatch.context() as m:
            m.setattr(SecretsManager, "_write_atomic", staticmethod(read_only))
            sm = SecretsManager(tmp_path / "state")
            assert sm.initialize(), sm.storage_error
            assert sm.get_secret("hf_token") is None and sm.set_secret("hf_token", HF) is False
        assert sm.set_secret("hf_token", HF)
        assert vault(tmp_path).get_secret("hf_token") == HF
        assert len(memory_keyring.store) == 1

    @pytest.mark.skipif(os.name != "posix", reason="POSIX permissions")
    def test_folders_made_by_the_vault_are_private(self, memory_keyring, tmp_path):
        sm = vault(tmp_path / "new")
        assert sm.set_secret("hf_token", HF)
        with sm.credential_lock("cred/openai/siwc"):
            pass
        for folder in (sm.secrets_file.parent, sm.secrets_file.parent / "locks"):
            assert folder.stat().st_mode & 0o777 == 0o700, folder

    def test_a_deeply_nested_record_is_refused(self, memory_keyring, tmp_path):
        deep = {}
        for _ in range(50_000):  # json.dumps raises RecursionError, not ValueError
            deep = {"x": deep}
        sm = vault(tmp_path)
        assert sm.set_record("cred/openai/siwc", {"kind": "oauth", "extra": deep}) is False

    def test_the_gui_shows_why_the_start_failed(self, qapp, monkeypatch):
        from orchestrator.gui import main_window
        shown = []

        class FailingFramework:
            init_error = vault_key.keyring_unavailable("it did not answer within 3 s")

            def __init__(self, interface="cli"):
                assert interface == "gui"   # the vault in the store service records the GUI as the actor

            def initialize(self):
                return False

        monkeypatch.setattr(main_window, "FrameworkManager", FailingFramework)
        from orchestrator.gui import plain   # the fatal error is a plain-text box (design 5.2 R1, SEC-M2)
        monkeypatch.setattr(plain, "_exec", lambda box: shown.append(box.text()) or 0)
        with pytest.raises(SystemExit):
            main_window.MainOrchestrator(REPO_ROOT)
        assert shown and "secret_storage" in shown[0] and "passphrase" in shown[0]

    @pytest.mark.parametrize("how", [
        pytest.param("prompt", marks=pytest.mark.skipif(
            os.name == "nt", reason="the hidden prompt (getpass) reads the Windows console through msvcrt, never a "
                                    "piped stdin, so a piped value never arrives there; on Windows a value is piped "
                                    "with --with-token, tested by the with_token case")),
        "with_token"])
    def test_the_cli_never_says_an_ephemeral_secret_was_saved(self, tmp_path, how):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("LLM_", "FRAMEWORK_"))}
        env.update(PYTHONPATH=str(REPO_ROOT), PYTHON_KEYRING_BACKEND="keyring.backends.null.Keyring",
                   LLM_SECRET_STORAGE="ephemeral", LLM_FRAMEWORK_HOME=str(tmp_path / "state"),
                   LLM_FRAMEWORK_CONFIG_DIR=str(tmp_path / "cfg"), COLUMNS="300")
        extra, given = (["--with-token"], "placeholder-value\n") if how == "with_token" else \
            ([], "placeholder-value\nplaceholder-value\n")
        result = subprocess.run([sys.executable, "-m", "orchestrator.cli", "-q", "secrets", "set", "hf_token", *extra],
                                cwd=tmp_path, env=env, input=given, capture_output=True, text=True, timeout=120)
        assert result.returncode == 0, result.stderr
        assert "nothing was saved" in result.stdout and "Keyring" not in result.stdout
        assert "placeholder-value" not in result.stdout + result.stderr
        assert not (tmp_path / "state" / "secrets.store").exists()

    def test_the_cli_prints_paths_in_the_storage_error_literally(self, tmp_path):
        repo = tmp_path / "[bold]project"
        (repo / ".git").mkdir(parents=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("LLM_", "FRAMEWORK_"))}
        env.update(PYTHONPATH=str(REPO_ROOT), PYTHON_KEYRING_BACKEND="keyring.backends.null.Keyring",
                   LLM_FRAMEWORK_HOME=str(repo / "state"), LLM_FRAMEWORK_CONFIG_DIR=str(tmp_path / "cfg"))
        result = subprocess.run([sys.executable, "-m", "orchestrator.cli", "-q", "secrets", "list"], cwd=tmp_path,
                                env=env, capture_output=True, text=True, timeout=120)
        assert result.returncode == 5 and "Traceback" not in result.stderr  # storage unavailable
        shown = result.stderr.replace("\n", "").split("Failed to initialize framework:", 1)[1]
        assert "[bold]project" in shown, "rich markup ate part of the path"
