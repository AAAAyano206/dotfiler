"""配置：一个 JSON 文件记「哪些 home 路径归 dotfiler 管」。"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, List, Optional


class ConfigError(RuntimeError):
    """配置有问题。"""


CONFIG_NAME = ".dotfiler.json"


def expand(path: str) -> Path:
    return Path(os.path.expandvars(os.path.expanduser(path)))


def default_home() -> Path:
    return Path(os.environ.get("DOTFILER_HOME", str(Path.home())))


def config_path(home: Optional[Path] = None) -> Path:
    home = Path(home) if home else default_home()
    override = os.environ.get("DOTFILER_CONFIG")
    if override:
        return expand(override)
    return home / CONFIG_NAME


class Config:
    def __init__(self, path: Path, repo: Path, entries: Dict[str, str]):
        self.path = Path(path)
        self.repo = Path(repo)
        self.entries = dict(entries)

    @property
    def home(self) -> Path:
        # 配置文件默认放在 home 下；--config 指定时按条目解析，仍然以用户 home 为基准
        return default_home()

    def entry_paths(self, rel: str) -> tuple:
        """返回 (home 侧路径, repo 侧路径)。"""

        home_path = self.home / rel
        repo_path = self.repo / rel
        return home_path, repo_path

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": 1, "repo": str(self.repo), "entries": self.entries}
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, self.path)

    @classmethod
    def load(cls, path: Optional[Path] = None) -> "Config":
        target = Path(path) if path else config_path()
        if not target.exists():
            raise ConfigError("还没初始化：先跑 dotfiler init")
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise ConfigError("配置不是合法 JSON：%s" % exc)
        entries = data.get("entries") or {}
        repo = data.get("repo")
        if not repo:
            raise ConfigError("配置里缺 repo")
        return cls(target, expand(repo), entries)

    @classmethod
    def create(cls, path: Path, repo: Path) -> "Config":
        target = Path(path)
        if target.exists():
            raise ConfigError("配置已存在：%s" % target)
        config = cls(target, Path(repo), {})
        config.save()
        return config

    def add(self, rel: str) -> bool:
        rel = rel.strip().strip("/")
        if not rel:
            raise ConfigError("路径不能为空")
        if rel in self.entries:
            return False
        self.entries[rel] = rel
        return True

    def remove(self, rel: str) -> bool:
        rel = rel.strip().strip("/")
        if rel not in self.entries:
            return False
        del self.entries[rel]
        return True

    def sorted_entries(self) -> List[str]:
        return sorted(self.entries)
