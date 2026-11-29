"""文件比较、复制、备份。"""

from __future__ import annotations

import hashlib
import shutil
import time
from pathlib import Path
from typing import List, Tuple


class FileError(RuntimeError):
    """文件操作出错。"""


SAME = "same"
DIFF = "diff"
ONLY_HOME = "only-home"
ONLY_REPO = "only-repo"
MISSING = "missing"


def _digest_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 64), b""):
            hasher.update(block)
    return hasher.hexdigest()


def digest(path: Path) -> str:
    """文件返回内容哈希；目录返回「相对路径 + 内容」的合并哈希。"""

    path = Path(path)
    if path.is_file() or path.is_symlink():
        return _digest_file(path) if path.is_file() else "link:" + str(path.readlink())
    if not path.is_dir():
        raise FileError("不存在：%s" % path)
    hasher = hashlib.sha256()
    for item in sorted(path.rglob("*")):
        if item.is_dir():
            continue
        rel = item.relative_to(path).as_posix()
        hasher.update(rel.encode("utf-8") + b"\0")
        hasher.update(_digest_file(item).encode("utf-8") + b"\0")
    return hasher.hexdigest()


def compare(home_path: Path, repo_path: Path) -> str:
    if not home_path.exists() and not repo_path.exists():
        return MISSING
    if not repo_path.exists():
        return ONLY_HOME
    if not home_path.exists():
        return ONLY_REPO
    return SAME if digest(home_path) == digest(repo_path) else DIFF


def copy_entry(src: Path, dst: Path) -> None:
    """把 src 原样复制到 dst（文件保留权限；目录合并）。"""

    src, dst = Path(src), Path(dst)
    if not src.exists():
        raise FileError("源不存在：%s" % src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        if dst.exists() and not dst.is_dir():
            dst.unlink()
        shutil.copytree(src, dst, dirs_exist_ok=True, symlinks=True)
    else:
        shutil.copy2(src, dst, follow_symlinks=False)


def backup(target: Path, backup_dir: Path, rel: str) -> Path:
    """把要被覆盖的 target 备份到 backup_dir/<时间戳>/<rel>。"""

    target = Path(target)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dest = Path(backup_dir) / stamp / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    if target.is_dir():
        shutil.copytree(target, dest, dirs_exist_ok=True, symlinks=True)
    else:
        shutil.copy2(target, dest, follow_symlinks=False)
    return dest


def changed_paths(a: Path, b: Path) -> List[Tuple[str, str]]:
    """列出两个目录树里内容不同的相对路径。"""

    a, b = Path(a), Path(b)
    names = set()
    for root in (a, b):
        if root.is_dir():
            for item in root.rglob("*"):
                if item.is_file():
                    names.add(item.relative_to(root).as_posix())
    result = []
    for rel in sorted(names):
        left, right = a / rel, b / rel
        if not left.exists():
            result.append((rel, ONLY_REPO))
        elif not right.exists():
            result.append((rel, ONLY_HOME))
        elif _digest_file(left) != _digest_file(right):
            result.append((rel, DIFF))
    return result
