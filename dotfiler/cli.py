"""命令行入口。"""

from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path
from typing import List

from . import __version__, files
from .config import Config, ConfigError, config_path, default_home, expand

STATUS_LABEL = {
    files.SAME: "一致",
    files.DIFF: "不同",
    files.ONLY_HOME: "只在 home",
    files.ONLY_REPO: "只在仓库",
    files.MISSING: "两边都缺",
}


class CliError(RuntimeError):
    pass


def _entry(config: Config, rel: str) -> tuple:
    if rel not in config.entries:
        raise CliError("没登记：%s（先 dotfiler add %s）" % (rel, rel))
    return config.entry_paths(rel)


def _status(config: Config) -> List[dict]:
    rows = []
    for rel in config.sorted_entries():
        home_path, repo_path = config.entry_paths(rel)
        state = files.compare(home_path, repo_path)
        rows.append({"path": rel, "state": state, "label": STATUS_LABEL[state]})
    return rows


def _print(payload, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(payload)


def cmd_init(args) -> int:
    cfg = Path(args.config) if args.config else config_path()
    repo = expand(args.repo) if args.repo else Path.home() / "dotfiles"
    config = Config.create(cfg, repo)
    repo.mkdir(parents=True, exist_ok=True)
    _print("初始化完成：配置 %s，仓库 %s" % (config.path, config.repo), args.json)
    return 0


def cmd_add(args) -> int:
    config = Config.load(Path(args.config) if args.config else None)
    added, skipped = [], []
    for raw in args.paths:
        rel = raw.strip()
        if rel.startswith("./"):
            rel = rel[2:]
        rel = rel.strip("/")
        home_path = default_home() / rel
        if not home_path.exists():
            raise CliError("home 里没有这个路径：%s" % home_path)
        (added if config.add(rel) else skipped).append(rel)
    config.save()
    _print({"added": added, "already": skipped}, args.json)
    return 0


def cmd_rm(args) -> int:
    config = Config.load(Path(args.config) if args.config else None)
    cleaned = []
    for raw in args.paths:
        rel = raw.strip()
        if rel.startswith("./"):
            rel = rel[2:]
        cleaned.append(rel.strip("/"))
    removed = [rel for rel in cleaned if config.remove(rel)]
    config.save()
    _print({"removed": removed}, args.json)
    return 0


def cmd_list(args) -> int:
    config = Config.load(Path(args.config) if args.config else None)
    rows = _status(config)
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        for row in rows:
            print("%-32s %s" % (row["path"], row["label"]))
    return 0


def cmd_status(args) -> int:
    config = Config.load(Path(args.config) if args.config else None)
    rows = _status(config)
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    if not rows:
        print("还没有登记任何路径：dotfiler add .zshrc")
        return 0
    dirty = [row for row in rows if row["state"] != files.SAME]
    for row in rows:
        print("%-32s %s" % (row["path"], row["label"]))
    print("\n%d 项，%d 项需要同步/恢复" % (len(rows), len(dirty)))
    return 0


def _select(config: Config, only: str) -> List[str]:
    if only:
        _entry(config, only)
        return [only]
    return config.sorted_entries()


def cmd_sync(args) -> int:
    """home → 仓库。"""

    config = Config.load(Path(args.config) if args.config else None)
    selected = _select(config, args.only)
    done = []
    for rel in selected:
        home_path, repo_path = config.entry_paths(rel)
        if not home_path.exists():
            print("跳过 %s（home 里没有）" % rel, file=sys.stderr)
            continue
        if files.compare(home_path, repo_path) == files.SAME:
            continue
        files.copy_entry(home_path, repo_path)
        done.append(rel)
    _print({"synced": done, "repo": str(config.repo)}, args.json)
    return 0


def cmd_apply(args) -> int:
    """仓库 → home；默认只预演，--apply 才真的写（写前备份）。"""

    config = Config.load(Path(args.config) if args.config else None)
    selected = _select(config, args.only)
    backup_dir = expand(args.backup_dir) if args.backup_dir else default_home() / ".dotfiler" / "backups"
    planned = []
    for rel in selected:
        home_path, repo_path = config.entry_paths(rel)
        state = files.compare(home_path, repo_path)
        if state == files.SAME:
            continue
        if state == files.ONLY_HOME:
            print("跳过 %s（仓库里没有）" % rel, file=sys.stderr)
            continue
        planned.append({"path": rel, "state": state, "from": str(repo_path), "to": str(home_path)})

    if args.json:
        print(json.dumps({"apply": bool(args.apply), "planned": planned}, ensure_ascii=False, indent=2))
    else:
        for item in planned:
            print("%s %s" % ("覆盖" if item["state"] == files.DIFF else "写入", item["path"]))
        if not planned:
            print("没有需要恢复的项")
        elif not args.apply:
            print("\n这是预演：确认后加 --apply 才会写，并先备份到 %s" % backup_dir)

    if args.apply:
        for item in planned:
            home_path = Path(item["to"])
            repo_path = Path(item["from"])
            if home_path.exists():
                files.backup(home_path, backup_dir, item["path"])
            files.copy_entry(repo_path, home_path)
    return 0


def cmd_diff(args) -> int:
    config = Config.load(Path(args.config) if args.config else None)
    rel = args.path
    home_path, repo_path = _entry(config, rel)
    if home_path.is_dir() or repo_path.is_dir():
        changes = files.changed_paths(home_path, repo_path)
        print(json.dumps(changes, ensure_ascii=False, indent=2) if args.json else "\n".join("%s %s" % (state, name) for name, state in changes))
        return 0
    if not home_path.exists() or not repo_path.exists():
        raise CliError("两边都要有文件才能 diff：%s" % rel)
    left = repo_path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    right = home_path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    diff = list(difflib.unified_diff(left, right, fromfile="repo/" + rel, tofile="home/" + rel))
    print("".join(diff) if diff else "内容一致")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dotfiler", description="dotfiles 管家")
    parser.add_argument("--version", action="version", version="dotfiler %s" % __version__)
    parser.add_argument("--config", default="", help="配置文件路径（默认 ~/.dotfiler.json）")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    output = argparse.ArgumentParser(add_help=False)
    output.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", parents=[output], help="创建配置和仓库目录")
    p.add_argument("--repo", default="", help="dotfiles 仓库位置（默认 ~/dotfiles）")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("add", parents=[output], help="登记 home 里的路径（相对于 home）")
    p.add_argument("paths", nargs="+")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("rm", parents=[output], help="取消登记")
    p.add_argument("paths", nargs="+")
    p.set_defaults(func=cmd_rm)

    p = sub.add_parser("list", parents=[output], help="列出登记项和状态")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("status", parents=[output], help="看哪些项和仓库不一致")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("sync", parents=[output], help="home → 仓库（保存配置）")
    p.add_argument("--only", default="", help="只同步这一项")
    p.set_defaults(func=cmd_sync)

    p = sub.add_parser("apply", parents=[output], help="仓库 → home（默认预演）")
    p.add_argument("--apply", action="store_true", help="真的写（会先备份）")
    p.add_argument("--only", default="", help="只恢复这一项")
    p.add_argument("--backup-dir", default="", help="备份目录（默认 ~/.dotfiler/backups）")
    p.set_defaults(func=cmd_apply)

    p = sub.add_parser("diff", parents=[output], help="看某个文件/目录的差异")
    p.add_argument("path")
    p.set_defaults(func=cmd_diff)
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (CliError, ConfigError, files.FileError, OSError) as exc:
        print("dotfiler: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
