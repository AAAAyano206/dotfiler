"""CLI 端到端测试：用 DOTFILER_HOME 把 home 指到临时目录。"""

import json
from pathlib import Path

import pytest

from dotfiler import cli, files


@pytest.fixture()
def env(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("DOTFILER_HOME", str(home))
    monkeypatch.setenv("DOTFILER_CONFIG", str(home / ".dotfiler.json"))
    return home


def run(capsys, *argv):
    code = cli.main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


def test_init_creates_config_and_repo(env, capsys):
    code, out, _err = run(capsys, "init", "--repo", str(env.parent / "dotrepo"))
    assert code == 0
    assert (env / ".dotfiler.json").exists()
    assert (env.parent / "dotrepo").is_dir()
    code, _out, err = run(capsys, "init", "--repo", str(env.parent / "dotrepo"))
    assert code == 2
    assert "已存在" in err


def test_add_list_sync_apply_roundtrip(env, capsys):
    repo = env.parent / "dotrepo"
    assert run(capsys, "init", "--repo", str(repo))[0] == 0
    (env / ".zshrc").write_text("export A=1\n", encoding="utf-8")
    code, out, _err = run(capsys, "add", ".zshrc", "--json")
    assert code == 0
    assert json.loads(out)["added"] == [".zshrc"]
    # 还没同步
    code, out, _err = run(capsys, "status", "--json")
    assert json.loads(out)[0]["state"] == files.ONLY_HOME
    assert run(capsys, "sync")[0] == 0
    assert (repo / ".zshrc").read_text(encoding="utf-8") == "export A=1\n"
    # 改仓库，预演不改 home
    (repo / ".zshrc").write_text("export A=2\n", encoding="utf-8")
    code, out, _err = run(capsys, "apply")
    assert code == 0
    assert "预演" in out
    assert (env / ".zshrc").read_text(encoding="utf-8") == "export A=1\n"
    # 真应用，写前备份
    code, _out, _err = run(capsys, "apply", "--apply")
    assert code == 0
    assert (env / ".zshrc").read_text(encoding="utf-8") == "export A=2\n"
    backups = list((env / ".dotfiler" / "backups").rglob(".zshrc"))
    assert backups, "应该留了备份"
    assert backups[0].read_text(encoding="utf-8") == "export A=1\n"


def test_add_unknown_path_fails(env, capsys):
    run(capsys, "init", "--repo", str(env.parent / "r"))
    code, _out, err = run(capsys, "add", "nope.txt")
    assert code == 2
    assert "没有这个路径" in err


def test_directory_entry(env, capsys):
    repo = env.parent / "dotrepo"
    run(capsys, "init", "--repo", str(repo))
    cfg_dir = env / ".config" / "demo"
    cfg_dir.mkdir(parents=True)
    (cfg_dir / "a.conf").write_text("a=1\n", encoding="utf-8")
    assert run(capsys, "add", ".config/demo")[0] == 0
    assert run(capsys, "sync")[0] == 0
    assert (repo / ".config" / "demo" / "a.conf").exists()
    (env / ".config" / "demo" / "a.conf").write_text("a=2\n", encoding="utf-8")
    code, out, _err = run(capsys, "diff", ".config/demo")
    assert code == 0
    assert "a.conf" in out


def test_diff_file_and_status_json(env, capsys):
    repo = env.parent / "dotrepo"
    run(capsys, "init", "--repo", str(repo))
    (env / ".tmux.conf").write_text("set -g mouse on\n", encoding="utf-8")
    run(capsys, "add", ".tmux.conf")
    run(capsys, "sync")
    (env / ".tmux.conf").write_text("set -g mouse off\n", encoding="utf-8")
    code, out, _err = run(capsys, "diff", ".tmux.conf")
    assert code == 0
    assert "-set -g mouse on" in out
    assert "+set -g mouse off" in out
    code, out, _err = run(capsys, "status", "--json")
    assert json.loads(out)[0]["state"] == files.DIFF
