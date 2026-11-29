# Changelog

## v0.1.0 — 2026-11-29

第一个版本。

- `init` / `add` / `rm` / `list` / `status` / `sync` / `apply` / `diff`
- 内容哈希比较（文件与目录），不依赖 mtime
- `apply` 默认预演，`--apply` 写前自动备份到 `~/.dotfiler/backups/`
- 所有输出支持 `--json`
