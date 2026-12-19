---
name: dloffre-claude-setup
description: "Set up Daniel's preferred Claude Code environment: CLI tools, shell aliases, statusline, plugins, CLAUDE.md, and settings.json. Handles fresh installs, partial setups, and merging with existing config. Use this skill whenever the user asks to set up Claude Code, configure a new machine, sync their Claude config, bootstrap their dev environment, or check if their setup is current."
---

# dloffre-claude-setup

This skill provisions Daniel's preferred Claude Code environment. The target machine might have nothing installed, a completely different config, or a partial overlap — so the approach is always: detect what exists, show the user what would change, then apply.

## Workflow

### Phase 1: Audit the current state

Before changing anything, gather info. Run these checks and build a summary of what's present vs missing:

**CLI tools** — check which of these are installed:
```bash
for cmd in jq rg fd ast-grep shellcheck shfmt actionlint zizmor trash node pnpm uv oxlint; do
  printf "%-12s %s\n" "$cmd" "$(command -v $cmd >/dev/null 2>&1 && echo 'installed' || echo 'MISSING')"
done
```

Also check: `ghostty` (look for `/Applications/Ghostty.app` or `command -v ghostty`).

**Shell aliases** — check if these aliases exist in `~/.zshrc`:
- `claude-yolo` → `claude --dangerously-skip-permissions`
- `claude-tele` → `claude --dangerously-skip-permissions --channels plugin:telegram@claude-plugins-official`
- `less` → `bat`

**Claude Code config** — check:
- `~/.claude/settings.json` exists and its contents
- `~/.claude/CLAUDE.md` exists and its contents
- `~/.claude/statusline.sh` exists
- `~/.local/bin/serve` exists and is executable (`command -v serve`)

**Plugins** — check `~/.claude/plugins/installed_plugins.json` for what's currently installed.

### Phase 2: Present the plan

Show the user a clear summary organized by category:

```
## Setup Plan

### CLI tools
- [x] jq (already installed)
- [ ] ast-grep (will install via brew)
...

### Shell aliases
- [ ] claude-yolo (will add to ~/.zshrc)
- [x] less → bat (already configured)
...

### Claude Code config
- settings.json: will merge 3 new keys (statusLine, model, anthropic-agent-skills marketplace)
- CLAUDE.md: will install (no existing file)
- statusline.sh: will install
- serve: will install to ~/.local/bin

### Plugins
- [ ] agent-browser (will install)
- [x] skill-creator (already enabled)
...
```

**Wait for the user to confirm** before making changes. They might want to skip certain parts (e.g., "don't touch my zshrc" or "skip ghostty").

For install tools (brew, npm, etc.), if any are missing, offer the user an option to install them automatically as part of this setup. For example: "brew is not installed. Want me to install it?" Same for npm/node if missing and npm packages are needed.

### Phase 3: Apply changes

Work through each category. For anything that modifies existing files (zshrc, settings.json, CLAUDE.md), show the diff or change before applying.

#### CLI tools

Install missing tools via Homebrew. The full set:

```bash
# Cask (GUI app)
brew install --cask ghostty

# Formulae
brew install jq ripgrep fd ast-grep shellcheck shfmt \
  actionlint zizmor macos-trash node@22 pnpm uv

# npm globals (requires node)
npm install -g oxlint agent-browser
```

Only install what's missing. If brew itself isn't installed, offer to install it for the user. Same for npm/node — offer to install them if they're needed but missing.

#### Shell aliases

Append missing aliases to `~/.zshrc`. Don't duplicate existing ones. The target aliases:

```bash
alias claude-yolo="claude --dangerously-skip-permissions"
alias claude-tele="claude --dangerously-skip-permissions --channels plugin:telegram@claude-plugins-official"
alias less='bat'
```

If the user already has a `less` alias pointing to something else, ask before overwriting.

#### Statusline

Copy the statusline script into place:

```bash
cp <skill-dir>/references/statusline.sh ~/.claude/statusline.sh
chmod +x ~/.claude/statusline.sh
```

The statusline script is bundled at `references/statusline.sh` in this skill's directory. Read it from there.

#### serve

A replacement for `python3 -m http.server`. Install it onto PATH:

```bash
install -m 755 <skill-dir>/references/serve.py ~/.local/bin/serve
```

Confirm `~/.local/bin` is on PATH; add it to `~/.zshrc` if not.

Use `serve` instead of `python3 -m http.server` everywhere — sharing images or
pages over the LAN, previewing a build, serving video. The stdlib server sends
no cache headers, so a regenerated file keeps showing its old version in the
browser with nothing to show for it server-side. `serve` sends a strong ETag
with `Cache-Control: no-cache`, so the browser revalidates and gets a `304` when
nothing changed and the new bytes when something did. It also binds `0.0.0.0`,
prints the LAN URL, auto-serves `gallery.html`/`index.html`, and supports
`Range` requests so video seeking works.

```bash
serve                  # cwd on port 8000
serve 8777             # cwd on a given port
serve outputs 8777     # a directory on a given port
```

#### Settings.json

The desired settings are in `references/settings.json`. **Merge, don't replace.**

Read both files yourself — the existing `~/.claude/settings.json` and the desired `references/settings.json` — and produce the merged result directly. Do not use `jq` or any external tool for the merge; you have the JSON in front of you and can reason about it.

Merge rules:
1. For object-valued keys (`enabledPlugins`, `extraKnownMarketplaces`): add missing entries from the desired config, keep all existing entries intact
2. For scalar keys (`effortLevel`, `model`, `skipDangerousModePermissionPrompt`): set to desired value
3. For `statusLine`: set to desired value
4. Never remove keys that exist in the current settings but aren't in the desired config

Show the user a diff of what changed and confirm before writing.

If no `~/.claude/settings.json` exists, just write the reference file directly.

#### CLAUDE.md

The desired global CLAUDE.md is in `references/claude-md.md`. This goes to `~/.claude/CLAUDE.md`.

- If no `~/.claude/CLAUDE.md` exists: copy it in.
- If one exists: read both files, produce a merged version yourself, and present it as a candidate. Show the user a diff from the existing file so they can see exactly what would change. The desired content is opinionated (development standards, code quality rules, workflow guidelines), so there may be conflicts with existing content — use your judgment to merge intelligently (e.g., deduplicate equivalent rules, keep the more specific version when both cover the same topic, preserve any custom content the user already has). Apply only after the user approves.

#### Plugins

Install plugins using Claude Code's plugin system. The desired plugins:

**Marketplaces to add:**
- `vercel-labs/agent-browser`
- `anthropics/claude-plugins-official` (likely already present)
- `anthropics/skills`

**Plugins to install and enable:**
- `agent-browser` from agent-browser marketplace
- `skill-creator` from claude-plugins-official
- `telegram` from claude-plugins-official
- `frontend-design` from claude-plugins-official
- `superpowers` from claude-plugins-official
- `mattpocock-skills` from claude-plugins-official (Matt Pocock's skills)

Plugin installation happens via `/plugin` commands inside Claude Code. If running from within a Claude Code session, execute these directly. If not, tell the user which commands to run.

### Phase 4: Verify

After applying changes, re-run the audit from Phase 1 to confirm everything landed correctly. Report any failures.

## Important notes

- Never overwrite existing config without showing the user what will change
- If the user says to skip a section, skip it without complaint
- The statusline script reads JSON from stdin (Claude Code passes session data) — it needs `jq` and `git` to work, so make sure those are installed first
- On non-macOS systems, the brew commands won't work — flag this and suggest alternatives
- The `trash` command (`macos-trash`) is macOS-specific — it replaces `rm` for recoverable deletes
