# claude-setup

My preferred Mac + Claude Code environment, packaged as two complementary skills.

## Skills

- **`dloffre-macos-setup`** — macOS system preferences and base apps (timezone, Caps Lock → Ctrl, scrolling, trackpad, keyboard repeat, Chrome, oh-my-zsh, Catppuccin Mocha theming).
- **`dloffre-claude-setup`** — Claude Code environment (CLI tools, shell aliases, statusline, plugins, CLAUDE.md, settings.json).

## Install

```bash
cp -r dloffre-macos-setup dloffre-claude-setup ~/.claude/skills/
```

Restart Claude Code, then run the skills.

## Recommended order on a fresh Mac

1. `/dloffre-macos-setup` first — oh-my-zsh's installer rewrites `~/.zshrc`, so run it before any aliases are appended.
2. `/dloffre-claude-setup` second — appends aliases to the oh-my-zsh-managed `.zshrc` and installs everything else.

Each skill audits the current state, shows a plan, and applies only what's missing. Never overwrites without showing the diff first.

## What `dloffre-macos-setup` does

- **System prefs** — timezone (America/Denver), Caps Lock → Ctrl (built-in keyboard only, via `defaults` scoped to vendor/product ID), natural scrolling off, three-finger drag, fast keyboard repeat
- **Apps** — Google Chrome, oh-my-zsh
- **Theme** — Catppuccin Mocha across Ghostty, zsh-syntax-highlighting, and optionally the OMZ prompt

## What `dloffre-claude-setup` does

- **CLI tools** — ghostty, jq, ripgrep, fd, ast-grep, shellcheck, shfmt, actionlint, zizmor, macos-trash, node, pnpm, uv, oxlint
- **Shell aliases** — `claude-yolo`, `claude-tele`, `less` → `bat`
- **Statusline** — custom status bar showing model, branch, context usage, session time
- **Settings.json** — merges preferred keys (statusLine, model, plugins, marketplaces) with existing config
- **CLAUDE.md** — global development standards (philosophy, code quality, workflow rules)
- **Plugins** — agent-browser, skill-creator, telegram, frontend-design, mattpocock-skills
