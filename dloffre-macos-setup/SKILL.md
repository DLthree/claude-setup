---
name: dloffre-macos-setup
description: "Apply Daniel's preferred macOS system settings on a fresh or partially-configured Mac: timezone, Caps Lock → Ctrl remap (built-in keyboard), natural scrolling off, three-finger drag, fast keyboard repeat, Chrome, oh-my-zsh, and Catppuccin Mocha theming across Ghostty + zsh. Companion to dloffre-claude-setup. Use this skill whenever the user asks to set up a new Mac, configure macOS preferences, bootstrap a fresh laptop, or sync system settings across machines."
---

# dloffre-macos-setup

This skill applies Daniel's preferred macOS system-level settings. It's a companion to [[dloffre-claude-setup]] — that skill handles Claude Code / shell / CLI tooling, this one handles the OS itself (System Settings preferences and a couple of app installs).

The target machine might be brand new, partially configured, or fully set up. Same approach as the companion skill: detect what's already in place, show the user the plan, apply only what's missing, then verify.

## What gets configured

| Item | Mechanism |
|------|-----------|
| Timezone → America/Denver (Albuquerque) | `sudo systemsetup -settimezone` |
| Caps Lock → Left Control (built-in keyboard only) | `defaults` write to NSGlobalDomain, scoped to built-in vendor/product ID |
| Natural scrolling off | `defaults write NSGlobalDomain com.apple.swipescrolldirection` |
| Three-finger drag | `defaults write` to trackpad domains |
| Keyboard repeat: minimal delay, max speed | `defaults write NSGlobalDomain KeyRepeat / InitialKeyRepeat` |
| `git st` alias for `git status` | `git config --global alias.st status` |
| Google Chrome | `brew install --cask google-chrome` |
| oh-my-zsh | Official curl installer |
| Catppuccin Mocha — Ghostty | `theme = Catppuccin Mocha` in `~/.config/ghostty/config` |
| Catppuccin Mocha — zsh-syntax-highlighting | Overlay from `catppuccin/zsh-syntax-highlighting` |
| Catppuccin Mocha — oh-my-zsh prompt | Decided at apply time (see below) |

## Workflow

### Phase 1: Audit the current state

Detect what's already configured. Build a summary of what's present vs missing.

**Timezone:**
```bash
readlink /etc/localtime | sed 's|.*/zoneinfo/||'
```
Look for `America/Denver`. (Don't use `systemsetup -gettimezone` for the audit — it requires sudo and will silently fail in non-interactive contexts. Reading the symlink is sudo-free.)

**Caps Lock remap (built-in keyboard):**

On Apple Silicon, the built-in keyboard sits on the SPI bus and reports `VendorID=0`, `ProductID=0` via IOKit. The corresponding defaults key is `com.apple.keyboard.modifiermapping.0-0-0`. Intel Macs are different (real USB IDs) but this skill is currently only verified on Apple Silicon — flag it for the user if `uname -m` returns `x86_64` so they know the path below may need adjustment.

1. Sanity-check that the built-in keyboard is present:
   ```bash
   hidutil list 2>/dev/null | grep -E "Apple Internal Keyboard"
   ```
   You should see at least one row. If you don't, abort and ask the user — something is unusual about this machine's HID setup.

2. Check the current remap:
   ```bash
   defaults -currentHost read -g com.apple.keyboard.modifiermapping.0-0-0 2>/dev/null
   ```
   A correctly-configured remap will show an array where `HIDKeyboardModifierMappingSrc = 30064771129` (0x700000039, Caps Lock) maps to `HIDKeyboardModifierMappingDst = 30064771300` (0x7000000E4, Right Control — what macOS's own GUI writes when you pick "Control"). No output means no remap is set.

   Older versions of this skill wrote `30064771296` (0x7000000E0, Left Control). If you see that value, it was set by an earlier run of this skill — overwrite it with the Right Control value to match the GUI.

**Natural scrolling:**
```bash
defaults read NSGlobalDomain com.apple.swipescrolldirection
```
Should be `0` (off). Default is `1` (on).

**Three-finger drag:**
```bash
defaults read com.apple.AppleMultitouchTrackpad TrackpadThreeFingerDrag
defaults read com.apple.driver.AppleBluetoothMultitouch.trackpad TrackpadThreeFingerDrag
```
Both should be `1`.

**Keyboard repeat:**
```bash
defaults read NSGlobalDomain KeyRepeat        # target: 1 (or 2)
defaults read NSGlobalDomain InitialKeyRepeat # target: 15 (or 10)
```
Lower values = faster. The System Settings GUI minimums are 2 and 15 respectively; `defaults` accepts lower.

**Git `st` alias:**
```bash
git config --global --get alias.st
```
Should print `status`. Empty output means it's not configured.

**Chrome:**
```bash
test -d "/Applications/Google Chrome.app" && echo installed || echo MISSING
```

**oh-my-zsh:**
```bash
test -d "$HOME/.oh-my-zsh" && echo installed || echo MISSING
```

**Pre-existing `~/.zshrc` content (important — see OMZ install step below):**
```bash
test -f ~/.zshrc && echo "--- current .zshrc: ---" && cat ~/.zshrc
```
If a non-empty `~/.zshrc` already exists AND oh-my-zsh is missing, **capture its contents now** — the OMZ installer will move it to `~/.zshrc.pre-oh-my-zsh` and write a fresh template. You'll need to merge user content back afterward. Show the user what will be preserved.

**Catppuccin Mocha — Ghostty:**
```bash
grep -E "^theme\s*=" ~/.config/ghostty/config 2>/dev/null
```
Should contain `theme = Catppuccin Mocha` (note the capitalization and space — Ghostty's bundled theme name, not a kebab-case slug).

**Catppuccin Mocha — zsh-syntax-highlighting overlay:**
```bash
test -f "$HOME/.zsh/catppuccin-mocha-zsh-syntax-highlighting.zsh" && echo installed || echo MISSING
```
And check whether `~/.zshrc` sources it.

**Catppuccin Mocha — oh-my-zsh prompt:** read `ZSH_THEME` from `~/.zshrc` and check what's set. There's no canonical Catppuccin OMZ theme, so we'll decide at apply time (see Phase 3).

### Phase 2: Present the plan

Show the user a categorized summary. Example:

```
## macOS Setup Plan

### System preferences
- [x] Timezone: America/Denver (already set)
- [ ] Caps Lock → Ctrl: not configured for built-in keyboard (vendor 1452, product 834)
- [ ] Natural scrolling: currently ON (will turn off)
- [ ] Three-finger drag: not enabled (will enable)
- [x] Keyboard repeat: KeyRepeat=1, InitialKeyRepeat=15 (already configured)

### Apps
- [ ] Google Chrome (will install via brew --cask)
- [x] oh-my-zsh (already installed at ~/.oh-my-zsh)
```

**Wait for the user to confirm.** They may want to skip items (e.g., "leave the trackpad alone").

If Homebrew isn't installed and we need it for Chrome, offer to install it. If the user already has the companion skill installed, brew is probably already there.

### Phase 3: Apply changes

Work through each category. Several settings require a logout/reboot or app restart to take effect — call those out at the end.

#### Timezone

```bash
sudo systemsetup -settimezone America/Denver
```

This will prompt for sudo. Tell the user to expect a password prompt.

#### Caps Lock → Left Control (built-in keyboard)

The macOS Keyboard → Modifier Keys setting writes a per-keyboard remap to `NSGlobalDomain` under a key derived from the keyboard's USB-style vendor and product IDs. We replicate that exact write so it's a real persistent setting, not a runtime tool.

Steps:

1. **Write the remap** using the `0-0-0` key (Apple Silicon built-in keyboard):
   ```bash
   defaults -currentHost write -g "com.apple.keyboard.modifiermapping.0-0-0" -array '
     {
       HIDKeyboardModifierMappingSrc = 30064771129;
       HIDKeyboardModifierMappingDst = 30064771300;
     }
   '
   ```
   - `30064771129` = `0x700000039` = HID usage for Caps Lock
   - `30064771300` = `0x7000000E4` = HID usage for Right Control

   We write **Right Control** (0xE4) rather than Left Control (0xE0) because that's what macOS's own System Settings → Modifier Keys GUI writes when you pick "Control" on macOS Tahoe (26.x). For any common shortcut (Ctrl-C, Ctrl-A, etc.) the distinction is invisible, but matching the GUI keeps the value stable if the user later inspects or edits it through System Settings.

2. **Apply the remap at runtime** so it takes effect in the current session — on macOS 26+, the `defaults` write alone is NOT picked up by `loginwindow` until logout/login, so without this step the user has to reboot to see Caps Lock behave as Control:
   ```bash
   hidutil property --set '{"UserKeyMapping":[{"HIDKeyboardModifierMappingSrc":0x700000039,"HIDKeyboardModifierMappingDst":0x7000000E4}]}'
   ```
   This is a runtime-only mapping (resets on reboot), but combined with the persistent `defaults` write above it gives both immediate effect and persistence.

3. **Verify the readback:**
   ```bash
   defaults -currentHost read -g com.apple.keyboard.modifiermapping.0-0-0
   ```
   Should show the Src/Dst pair above.

4. **Tell the user the remap is active now** (thanks to step 2) and that the `defaults` write means it will persist after reboot too.

The `0-0-0` key is scoped to devices reporting VendorID=0/ProductID=0, which on Apple Silicon means the built-in keyboard only — external USB/Bluetooth keyboards report real IDs and keep their default Caps Lock behavior.

**When `0-0-0` isn't right.** The right defaults key depends on what IDs macOS sees for the keyboard the user is targeting. Try these in order:

1. **Intel Mac** (`uname -m` = `x86_64`): the built-in keyboard reports real USB IDs. Query them:
   ```bash
   ioreg -p IOUSB -c IOHIDDevice -r -l | grep -B 5 "Apple Internal Keyboard" | grep -E '"(idVendor|idProduct)"'
   ```
   Then write to `com.apple.keyboard.modifiermapping.<vendor>-<product>-0`.

2. **External keyboard the user wants to remap too.** Find its IDs via `hidutil list` (look at the `VendorID` and `ProductID` columns for the keyboard's row), then write a second `modifiermapping.<vendor>-<product>-0` key for it.

3. **Apple Silicon but `0-0-0` didn't take effect after logout/login.** Some Apple Silicon models surface non-zero IDs for the SPI keyboard. Confirm by setting the remap once via System Settings (System Settings → Keyboard → Keyboard Shortcuts → Modifier Keys), then ask the user to read back *all* existing modifier mapping keys:
   ```bash
   defaults -currentHost read -g | grep -A 5 modifiermapping
   ```
   The key macOS just wrote is the one to use programmatically.

4. **Test before persisting.** `hidutil property --set` applies a remap at runtime without touching defaults (it resets on reboot). Useful for confirming the *intent* works before figuring out the right persistence key:
   ```bash
   hidutil property --set '{"UserKeyMapping":[{"HIDKeyboardModifierMappingSrc":0x700000039,"HIDKeyboardModifierMappingDst":0x7000000E4}]}'
   ```
   If that makes Caps Lock behave as Control immediately, you know the mapping itself is correct — only the persistence key is in question.

#### Natural scrolling off

```bash
defaults write NSGlobalDomain com.apple.swipescrolldirection -bool false
```

Takes effect after logout/login, or after killing the WindowServer (don't do that — just let it apply on next login).

#### Three-finger drag

Three-finger drag lives in System Settings → Accessibility → Pointer Control → Trackpad Options, not the main Trackpad pane. The defaults keys:

```bash
defaults write com.apple.AppleMultitouchTrackpad TrackpadThreeFingerDrag -bool true
defaults write com.apple.driver.AppleBluetoothMultitouch.trackpad TrackpadThreeFingerDrag -bool true
```

Write both domains: the first covers the built-in trackpad, the second covers Magic Trackpads. Setting both is harmless even if only one device is attached.

Takes effect after logout/login.

#### Keyboard repeat

```bash
defaults write NSGlobalDomain KeyRepeat -int 1
defaults write NSGlobalDomain InitialKeyRepeat -int 15
```

- `KeyRepeat = 1` is faster than the GUI minimum of 2. If the user prefers to stay within GUI-reachable values, use 2.
- `InitialKeyRepeat = 15` is the GUI minimum. Lower values (e.g., 10) work but feel jumpy.

Takes effect per-app on next launch.

#### Git `st` alias

```bash
git config --global alias.st status
```

Writes `[alias] st = status` to `~/.gitconfig`. Takes effect immediately. If the user already has a different `alias.st` (e.g. `status -sb`), show them the existing value and ask before overwriting.

#### Google Chrome

```bash
brew install --cask google-chrome
```

If brew isn't installed, offer to install it first (same as the companion skill).

#### oh-my-zsh

Use the `--unattended` flag so the installer doesn't try to `exec zsh` (which hangs in non-TTY contexts) or prompt for a shell change:

```bash
sh -c "$(curl -fsSL https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/HEAD/tools/install.sh)" "" --unattended
```

The installer backs up any existing `~/.zshrc` to `~/.zshrc.pre-oh-my-zsh` and writes a fresh OMZ template in its place.

**Merge back user content after install.** Whether the prior `.zshrc` came from a manual edit or from the companion skill ([[dloffre-claude-setup]]), the OMZ installer wipes it. After install:

1. Diff the backup against the new template to identify user-added content (PATH exports, aliases, sourced files, etc.):
   ```bash
   diff ~/.zshrc.pre-oh-my-zsh ~/.zshrc
   ```
2. Append the user lines back to the new `~/.zshrc`, near the bottom (after `source $ZSH/oh-my-zsh.sh`). Use a comment header like `# Restored from ~/.zshrc.pre-oh-my-zsh` so it's obvious what came from where.
3. Smoke-test with `zsh -i -c 'echo ok'` before declaring success.

If the user is running both skills together, the recommended order is:
1. `dloffre-macos-setup` first (installs OMZ, writes fresh `.zshrc`)
2. `dloffre-claude-setup` second (appends its aliases to the OMZ-managed file, so nothing gets clobbered)

But the merge step above means either order will work on a partially-configured machine — it's just slightly less hassle to do macos-setup first.

#### Catppuccin Mocha — Ghostty

Set Ghostty's theme to the bundled Catppuccin Mocha. Ghostty ships all four Catppuccin flavors built in, so no download needed.

```bash
mkdir -p ~/.config/ghostty
# Append theme = Catppuccin Mocha if not already present
if ! grep -q "^theme\s*=" ~/.config/ghostty/config 2>/dev/null; then
  echo "theme = Catppuccin Mocha" >> ~/.config/ghostty/config
else
  # Existing theme line — show diff and ask before overwriting
  echo "Existing theme line found in ~/.config/ghostty/config — confirm before changing."
fi
```

The theme name is `Catppuccin Mocha` exactly — Ghostty's bundled themes use display names (capital letters, spaces), not kebab-case. Listing `/Applications/Ghostty.app/Contents/Resources/ghostty/themes/` confirms the exact filenames if in doubt.

Restart Ghostty (or open a new window) for the theme to apply.

#### Catppuccin Mocha — zsh-syntax-highlighting

Two steps: install the base plugin (if not present), then overlay Catppuccin colors.

1. **Install zsh-syntax-highlighting** as an oh-my-zsh custom plugin:
   ```bash
   git clone https://github.com/zsh-users/zsh-syntax-highlighting.git \
     ${ZSH_CUSTOM:-~/.oh-my-zsh/custom}/plugins/zsh-syntax-highlighting
   ```
   Then add `zsh-syntax-highlighting` to the `plugins=(...)` array in `~/.zshrc` (it should be the *last* plugin in the list — order matters for this one).

2. **Install the Catppuccin Mocha overlay**:
   ```bash
   mkdir -p ~/.zsh
   curl -fsSL -o ~/.zsh/catppuccin-mocha-zsh-syntax-highlighting.zsh \
     https://raw.githubusercontent.com/catppuccin/zsh-syntax-highlighting/main/themes/catppuccin_mocha-zsh-syntax-highlighting.zsh
   ```

3. **Source the overlay** in `~/.zshrc`, *after* oh-my-zsh has loaded the plugin:
   ```bash
   source ~/.zsh/catppuccin-mocha-zsh-syntax-highlighting.zsh
   ```

Reload the shell (`exec zsh`) to see highlighted command-line input.

#### Catppuccin Mocha — oh-my-zsh prompt

There is no canonical Catppuccin theme bundled with oh-my-zsh, and the various community theme repos are inconsistent in quality. Present the user with the options at apply time:

- **Option A: Powerlevel10k + Catppuccin config.** Most full-featured. Install via:
  ```bash
  git clone --depth=1 https://github.com/romkatv/powerlevel10k.git \
    ${ZSH_CUSTOM:-$HOME/.oh-my-zsh/custom}/themes/powerlevel10k
  ```
  Set `ZSH_THEME="powerlevel10k/powerlevel10k"` in `~/.zshrc`, then point its `POWERLEVEL9K_*` color variables at the Catppuccin Mocha palette (community `p10k-catppuccin.zsh` snippets exist — pick one and source it after the theme loads).
- **Option B: Keep the default `robbyrussell` prompt.** With Ghostty already Catppuccin-themed, the prompt inherits the palette. Simplest, lowest maintenance. **Recommend this unless the user specifically wants a fancier prompt.**
- **Option C: A community OMZ Catppuccin theme.** Several exist on GitHub but maintenance varies. Only pursue if the user has a specific repo in mind.

Default recommendation: Option B (do nothing — let Ghostty's palette do the work). Ask the user before going further.

### Phase 4: Verify

Re-run the Phase 1 audit. Report what landed and what didn't. Remind the user that several settings — Caps Lock remap, natural scrolling, three-finger drag — require a logout/login to take effect, so the audit may still show "old" behavior in the running session even though the defaults are written correctly.

## Important notes

- This skill is macOS-only. On other platforms, every step needs an alternative — flag this immediately rather than trying to translate.
- Never overwrite a user's existing setting without showing what changes.
- If the user already has a non-default value for something (e.g., `KeyRepeat = 3`), ask before changing it — they may have set it deliberately.
- The Caps Lock remap is the trickiest item because the vendor/product IDs vary by machine. Always confirm the detected IDs with the user before writing.
- Trackpad click sound is *not* a user-configurable setting on Force Touch trackpads — it's the haptic feedback. The closest workaround is enabling "Tap to click" (System Settings → Trackpad), which registers clicks via taps and is silent. This skill does not configure tap-to-click by default; add it as an option if the user asks.
- Companion skill: [[dloffre-claude-setup]] handles CLI tools, shell aliases, statusline, plugins, and Claude Code config. Run both for a fully-configured fresh Mac.
