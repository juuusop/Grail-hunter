"""Two jobs add a find at the same time; the real `git pull --rebase -X theirs` must keep both."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def git(cwd, *args):
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=cwd, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_parallel_jobs_keep_each_others_finds(tmp_path):
    hub, a, b = tmp_path / "hub.git", tmp_path / "a", tmp_path / "b"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(hub))
    git(tmp_path, "clone", "-q", str(hub), str(a))
    git(a, "checkout", "-q", "-b", "main")
    (a / "ops").mkdir()
    (a / "data").mkdir()
    shutil.copy(ROOT / "ops/merge_finds.py", a / "ops/merge_finds.py")
    shutil.copy(ROOT / ".gitattributes", a / ".gitattributes")

    def add(repo, oid, ts):
        p = repo / "data/finds.json"
        old = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
        p.write_text(json.dumps([{"id": oid, "ts": ts}] + old, indent=1), encoding="utf-8")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", oid)
    add(a, "old", 1)
    git(a, "push", "-q", "-u", "origin", "main")
    git(tmp_path, "clone", "-q", "-b", "main", str(hub), str(b))
    for repo in (a, b):
        git(repo, "config", "merge.finds.driver", f'"{Path(sys.executable).as_posix()}" ops/merge_finds.py %O %A %B')
    add(a, "sniper", 3)
    git(a, "push", "-q")
    add(b, "markets", 2)
    git(b, "pull", "-q", "--rebase", "-X", "theirs", "origin", "main")
    assert [f["id"] for f in json.loads((b / "data/finds.json").read_text(encoding="utf-8"))] == ["sniper", "markets", "old"]
