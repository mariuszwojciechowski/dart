"""T02 — pliki wdrożenia. Testy akceptacyjne z karty T02: nie zmieniaj ich,
żeby przeszły (CLAUDE.md).

VM jest wspólna z fit.krasnal.cc, krasnal.cc i strava.krasnal.cc, więc testy
pilnują przede wszystkim, żeby dart niczego z nich nie nadpisał."""
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEPLOY = ROOT / "deploy"
WORKFLOW = ROOT / ".github" / "workflows" / "deploy.yml"
HELPER = DEPLOY / "caddy-add-site.sh"

EXISTING = (
    "krasnal.cc {\n\troot * /opt/landing\n\tfile_server\n}\n\n"
    "fit.krasnal.cc {\n\treverse_proxy 127.0.0.1:8321\n}\n\n"
    "strava.krasnal.cc {\n\treverse_proxy 127.0.0.1:8322\n}\n"
)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def run_helper(caddyfile: Path, *, skip_validate=True, path_prefix=None):
    env = dict(os.environ)
    env.pop("SKIP_CADDY_VALIDATE", None)
    if skip_validate:
        env["SKIP_CADDY_VALIDATE"] = "1"
    if path_prefix:
        env["PATH"] = f"{path_prefix}{os.pathsep}{env['PATH']}"
    return subprocess.run(
        ["bash", str(HELPER), "dart.krasnal.cc", "8323", str(caddyfile)],
        env=env, capture_output=True, text=True,
    )


# ── pliki i składnia ─────────────────────────────────────────────────────────

def test_expected_files_exist():
    for name in ("dart.service", "deploy.sh", "setup-vm.sh", "caddy-add-site.sh",
                 "fetch-metadata-env.sh", "load-oauth-secret.sh", "README.md"):
        assert (DEPLOY / name).is_file(), name
    assert WORKFLOW.is_file()


def test_scripts_are_executable_and_parse():
    for script in sorted(DEPLOY.glob("*.sh")):
        assert os.access(script, os.X_OK), f"{script.name}: brak chmod +x"
        r = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True)
        assert r.returncode == 0, f"{script.name}: {r.stderr}"


def test_nothing_points_at_fit():
    # Nawet w komentarzach: skopiowany i niepoprawiony wiersz to najczęstszy
    # sposób, żeby dart zrestartował albo nadpisał coś z fit.
    for f in [*sorted(DEPLOY.glob("*.sh")), DEPLOY / "dart.service", WORKFLOW]:
        text = read(f)
        for bad in ("fit-krasnal", "fitkrasnal", "FIT_", "8321"):
            assert bad not in text, f"{f.name}: {bad}"


# ── usługa, deploy, CI ───────────────────────────────────────────────────────

def test_service_unit():
    t = read(DEPLOY / "dart.service")
    for needed in (
        "User=dart", "Group=dart", "WorkingDirectory=/opt/dart",
        "EnvironmentFile=/etc/dart/env", "RuntimeDirectory=dart",
        "ExecStartPre=/opt/dart/deploy/fetch-metadata-env.sh /run/dart/env",
        "EnvironmentFile=-/run/dart/env",
        "--host 127.0.0.1 --port 8323", "--timeout-graceful-shutdown 10",
        "TimeoutStopSec=20", "ReadWritePaths=/var/lib/dart",
        "ProtectSystem=strict", "ProtectHome=true", "NoNewPrivileges=true",
    ):
        assert needed in t, needed
    assert "--workers" not in t   # jeden worker: throttle logowania w pamięci procesu


def test_deploy_script():
    t = read(DEPLOY / "deploy.sh")
    assert 'APP_DIR="/opt/dart"' in t
    assert "git reset --hard" in t and "origin/main" in t
    assert "systemctl restart dart" in t
    assert "http://127.0.0.1:8323/" in t


def test_workflow():
    t = read(WORKFLOW)
    assert "needs: test" in t
    assert "github.repository == 'mariuszwojciechowski/dart'" in t
    assert "bash /opt/dart/deploy/deploy.sh" in t
    assert 'python-version: "3.13"' in t
    assert "python -m pytest" in t
    assert "cancel-in-progress: false" in t


def test_workflow_runs_offline_x01_node_cases():
    assert "node tests/js/x01_offline.test.mjs" in read(WORKFLOW)


# ── setup-vm.sh na wspólnej VM ───────────────────────────────────────────────

def test_setup_vm_is_safe_on_shared_vm():
    t = read(DEPLOY / "setup-vm.sh")
    assert "> /etc/caddy/Caddyfile" not in t   # ani `>`, ani `>>`: tylko przez helper
    assert "caddy-add-site.sh" in t
    assert "dart-access.log" in t
    assert 'UV_PY_DIR="/opt/uv-python-dart"' in t
    assert 'APP_USER="dart"' in t and "APP_PORT=8323" in t
    assert "DART_DOMAIN" in t
    assert "visudo -cf" in t                  # zły plik sudoers psuje sudo całej VM
    assert "/etc/sudoers.d/dart-deploy" in t
    assert "/etc/systemd/journald.conf.d/dart.conf" in t
    for gone in ("ENC_KEY", "VERTEX", "GARMINTOKENS", "queue", "LLM"):
        assert gone not in t, gone


def test_setup_vm_env_keys():
    t = read(DEPLOY / "setup-vm.sh")
    for key in ("DART_SECRET_KEY", "DART_USAGE_SALT", "DART_INVITE_CODE", "DART_DATA",
                "DART_PUBLIC_URL", "DART_ALLOWED_HOSTS", "DART_AUTH",
                "DART_ALLOWED_EMAILS", "DART_GOOGLE_CLIENT_ID",
                "DART_GOOGLE_CLIENT_SECRET", "DART_MAX_USERS"):
        assert key in t, key


def test_metadata_and_oauth_scripts_use_dart_names():
    meta = read(DEPLOY / "fetch-metadata-env.sh")
    assert "[dart-allowed-emails]=DART_ALLOWED_EMAILS" in meta
    assert "/run/dart/env" in meta
    oauth = read(DEPLOY / "load-oauth-secret.sh")
    for needed in ('SECRET_NAME="${1:-dart-oauth}"', 'ENV_FILE="${ENV_FILE:-/etc/dart/env}"',
                   'SERVICE="${SERVICE:-dart}"', 'KEY_ID="DART_GOOGLE_CLIENT_ID"',
                   'KEY_SECRET="DART_GOOGLE_CLIENT_SECRET"',
                   "/usr/local/sbin/load-oauth-secret-dart"):
        assert needed in oauth, needed


# ── caddy-add-site.sh ────────────────────────────────────────────────────────

def test_caddy_appends_block_and_keeps_other_sites(tmp_path):
    f = tmp_path / "Caddyfile"
    f.write_text(EXISTING)
    r = run_helper(f)
    assert r.returncode == 0, r.stderr
    new = read(f)
    assert new.startswith(EXISTING)           # stare bloki bajt w bajt
    added = new[len(EXISTING):]
    assert len(re.findall(r"^dart\.krasnal\.cc \{$", added, re.M)) == 1
    assert "reverse_proxy 127.0.0.1:8323" in added
    assert "-Server" in added
    assert "/var/log/caddy/dart-access.log" in added
    assert "roll_keep_for 720h" in added      # log z IP: 30 dni, jak w nocie prywatności
    assert read(tmp_path / "Caddyfile.bak-dart") == EXISTING


def test_caddy_second_run_changes_nothing(tmp_path):
    f = tmp_path / "Caddyfile"
    f.write_text(EXISTING)
    assert run_helper(f).returncode == 0
    first = read(f)
    r = run_helper(f)
    assert r.returncode == 0, r.stderr
    assert read(f) == first


def test_caddy_file_without_trailing_newline(tmp_path):
    f = tmp_path / "Caddyfile"
    f.write_text(EXISTING.rstrip("\n"))
    assert run_helper(f).returncode == 0
    new = read(f)
    assert new.startswith(EXISTING.rstrip("\n") + "\n")
    assert re.search(r"^dart\.krasnal\.cc \{$", new, re.M)


def test_caddy_missing_file_gets_only_dart_block(tmp_path):
    f = tmp_path / "Caddyfile"
    assert run_helper(f).returncode == 0
    t = read(f)
    assert t.lstrip().startswith("dart.krasnal.cc {")
    assert "fit.krasnal.cc" not in t


def _fake_caddy(tmp_path, exit_code):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "caddy-args.txt"
    fake = bin_dir / "caddy"
    fake.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\nexit {exit_code}\n')
    fake.chmod(0o755)
    return bin_dir, log


def test_caddy_validates_before_replacing(tmp_path):
    bin_dir, log = _fake_caddy(tmp_path, 0)
    f = tmp_path / "Caddyfile"
    f.write_text(EXISTING)
    r = run_helper(f, skip_validate=False, path_prefix=bin_dir)
    assert r.returncode == 0, r.stderr
    args = read(log)
    assert "validate" in args and "--adapter caddyfile" in args
    assert "dart.krasnal.cc {" in read(f)


def test_caddy_failed_validation_leaves_file_untouched(tmp_path):
    bin_dir, _ = _fake_caddy(tmp_path, 1)
    f = tmp_path / "Caddyfile"
    f.write_text(EXISTING)
    r = run_helper(f, skip_validate=False, path_prefix=bin_dir)
    assert r.returncode != 0
    assert read(f) == EXISTING
    leftovers = [p.name for p in tmp_path.iterdir() if p.name.startswith("Caddyfile.")]
    assert leftovers in ([], ["Caddyfile.bak-dart"]), leftovers
