# dotfiler

把散落在 home 里的配置收进一个仓库，随时 diff、备份、一键恢复。

[![test](https://github.com/AAAAyano206/dotfiler/actions/workflows/test.yml/badge.svg)](https://github.com/AAAAyano206/dotfiler/actions/workflows/test.yml)
[![release](https://github.com/AAAAyano206/dotfiler/actions/workflows/release.yml/badge.svg)](https://github.com/AAAAyano206/dotfiler/actions/workflows/release.yml)

dotfiles 方案很多，dotfiler 只做三件小事：

1. 记住「哪些路径归我管」（`~/.zshrc`、`~/.config/nvim`、`~/.gitconfig`……）
2. `sync` 把 home 的当前状态存回仓库，`apply` 把仓库里的版本铺回 home
3. 覆盖前先备份，默认只预演——手滑不会毁配置

## 安装

```bash
pipx install git+https://github.com/AAAAyano206/dotfiler
# 或者
uv tool install git+https://github.com/AAAAyano206/dotfiler
```

## 快速开始

```bash
dotfiler init --repo ~/work/dotfiles   # 建配置 + 仓库目录
dotfiler add .zshrc .gitconfig .config/nvim
dotfiler status                        # 看哪些和仓库不一致
dotfiler sync                          # home → 仓库（保存）
dotfiler apply                         # 仓库 → home（预演）
dotfiler apply --apply                 # 确认无误后真的写，写前备份
```

备份在 `~/.dotfiler/backups/<时间戳>/<相对路径>`，出问题直接拷回去。

## 命令

| 命令 | 作用 |
| --- | --- |
| `dotfiler init [--repo PATH]` | 创建配置（默认 `~/.dotfiler.json`）和仓库目录（默认 `~/dotfiles`） |
| `dotfiler add PATH...` | 登记 home 下的路径（相对 home，可文件可目录） |
| `dotfiler rm PATH...` | 取消登记（不会动文件） |
| `dotfiler list` | 列出登记项和状态 |
| `dotfiler status [--json]` | 哪些一致 / 不同 / 只在一边 |
| `dotfiler sync [--only PATH]` | home → 仓库 |
| `dotfiler apply [--apply] [--only PATH]` | 仓库 → home，默认预演，`--apply` 才写并备份 |
| `dotfiler diff PATH` | 文件看 unified diff，目录列出差异文件 |

全局参数：`--config`、`--json`。

## 状态说明

| 状态 | 含义 |
| --- | --- |
| 一致 | home 和仓库内容相同 |
| 不同 | 两边都有，但内容不一样 |
| 只在 home | 还没同步进仓库（`sync` 会存进去） |
| 只在仓库 | home 里没有（`apply` 会写回来） |
| 两边都缺 | 登记过但路径没了 |

## 设计

- 配置就是一个 JSON 文件，条目记录「相对 home 的路径」，仓库里用同样的相对路径镜像。
- 比较是内容哈希（目录会合并子树哈希），不靠 mtime，换机器也准。
- `apply` 永远是「先预演、再备份、最后覆盖」，不会静默改文件。
- 不执行任何脚本、不碰 sudo，纯文件操作。

## 数据与隐私

- 配置：`~/.dotfiler.json`（可用 `DOTFILER_CONFIG` 覆盖）
- 备份：`~/.dotfiler/backups/`
- 仓库位置自己决定；有敏感文件时记得把仓库设成私有，或者只登记非敏感项。

## 开发

```bash
uv venv .venv && uv pip install -e ".[dev]"
.venv/bin/python -m pytest
```

## 发版

```bash
# 1. 改 pyproject.toml 的 version，补 CHANGELOG
# 2. 提交、推 main、打 tag
git tag -a v0.2.0 -m "v0.2.0"
git push origin main v0.2.0
```

tag 触发 release 工作流：跑测试 → 构建 wheel/sdist → 从 CHANGELOG 抽 notes → 发 GitHub Release。

## License

MIT © 2026 ayano
