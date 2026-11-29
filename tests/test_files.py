"""文件层测试。"""

from pathlib import Path

from dotfiler import files


def test_digest_same_content(tmp_path):
    a = tmp_path / "a.txt"
    b = tmp_path / "b.txt"
    a.write_text("hello", encoding="utf-8")
    b.write_text("hello", encoding="utf-8")
    assert files.digest(a) == files.digest(b)


def test_digest_dir_changes_with_nested_file(tmp_path):
    root = tmp_path / "dir"
    root.mkdir()
    (root / "one.txt").write_text("1", encoding="utf-8")
    first = files.digest(root)
    (root / "two.txt").write_text("2", encoding="utf-8")
    assert files.digest(root) != first


def test_compare_states(tmp_path):
    home = tmp_path / "home"
    repo = tmp_path / "repo"
    home.mkdir()
    repo.mkdir()
    (home / "x").write_text("1", encoding="utf-8")
    assert files.compare(home / "x", repo / "x") == files.ONLY_HOME
    files.copy_entry(home / "x", repo / "x")
    assert files.compare(home / "x", repo / "x") == files.SAME
    (home / "x").write_text("2", encoding="utf-8")
    assert files.compare(home / "x", repo / "x") == files.DIFF


def test_copy_dir_merges(tmp_path):
    src = tmp_path / "src"
    dst = tmp_path / "dst"
    src.mkdir()
    dst.mkdir()
    (src / "a.txt").write_text("a", encoding="utf-8")
    (dst / "b.txt").write_text("b", encoding="utf-8")
    files.copy_entry(src, dst)
    assert (dst / "a.txt").read_text(encoding="utf-8") == "a"
    assert (dst / "b.txt").read_text(encoding="utf-8") == "b"


def test_backup_keeps_original(tmp_path):
    target = tmp_path / "home" / ".zshrc"
    target.parent.mkdir()
    target.write_text("old", encoding="utf-8")
    saved = files.backup(target, tmp_path / "backups", ".zshrc")
    assert saved.exists()
    assert saved.read_text(encoding="utf-8") == "old"


def test_changed_paths_lists_differences(tmp_path):
    left = tmp_path / "left"
    right = tmp_path / "right"
    left.mkdir()
    right.mkdir()
    (left / "same").write_text("x", encoding="utf-8")
    (right / "same").write_text("x", encoding="utf-8")
    (left / "diff").write_text("a", encoding="utf-8")
    (right / "diff").write_text("b", encoding="utf-8")
    (right / "only-repo").write_text("c", encoding="utf-8")
    changes = dict(files.changed_paths(left, right))
    assert changes["diff"] == files.DIFF
    assert changes["only-repo"] == files.ONLY_REPO
    assert "same" not in changes
