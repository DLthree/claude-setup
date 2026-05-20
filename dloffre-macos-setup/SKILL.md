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
| Google Chrome | `brew install --cask google-chrome` |
| oh-my-zsh | Official curl installer |
| Catppuccin Mocha — Ghostty | `theme = catppuccin-mocha` in `~/.config/ghostty/config` |
| Catppuccin Mocha — zsh-syntax-highlighting | Overlay from `catppuccin/zsh-syntax-highlighting` |
| Catppuccin Mocha — oh-my-zsh prompt | Decided at apply time (see below) |

## Workflow

### Phase 1: Audit the current state

Detect what's already configured. Build a summary of what's present vs missing.

**Timezone:**
```bash
sudo systemsetup -gettimezone
```
Look for `America/Denver`.

**Caps Lock remap (built-in keyboard):**
1. Find the built-in keyboard's vendor and product IDs:
   ```bash
   ioreg -p IOUSB -c IOHIDDevice -r -l | grep -B 5 "Apple Internal Keyboard" | grep -E '"(idVendor|idProduct)"'
   ```
   Or, more reliably across Apple Silicon Macs (where the keyboard is on the SPI bus, not USB):
   ```bash
   ioreg -p IOHID -l | grep -E "Apple Internal Keyboard|VendorID|ProductID" | head -40
   ```
   Apple Silicon built-in keyboards are typically vendor `1452` (0x05ac). Product IDs vary by model.
2. Check the current remap:
   ```bash
   defaults -currentHost read NSGlobalDomain com.apple.keyboard.modifiermapping.<vendor>-<product>-0 2>/dev/null
   ```
   A correctly-configured remap will show an array where `HIDKeyboardModifierMappingSrc = 30064771129` (0x700000039, Caps Lock) maps to `HIDKeyboardModifierMappingDst = 30064771296` (0x7000000E0, Left Control).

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

**Chrome:**
```bash
test -d "/Applications/Google Chrome.app" && echo installed || echo MISSING
```

**oh-my-zsh:**
```bash
test -d "$HOME/.oh-my-zsh" && echo installed || echo MISSING
```

**Catppuccin Mocha — Ghostty:**
```bash
grep -E "^theme\s*=" ~/.config/ghostty/config 2>/dev/null
```
Should contain `theme = catppuccin-mocha`.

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
1. **Identify the built-in keyboard.** On Apple Silicon, query the HID registry:
   ```bash
   ioreg -p IOHID -l -w 0 | awk '
     /Apple Internal Keyboard|Apple Inc. Internal Keyboard/ {found=1}
     found && /"VendorID" =/ {gsub(/[^0-9]/, "", $3); v=$3}
     found && /"ProductID" =/ {gsub(/[^0-9]/, "", $3); p=$3; print v" "p; exit}
   '
   ```
   If that doesn't return values, fall back to inspecting the full output:
   ```bash
   ioreg -p IOHID -l -w 0 | less
   ```
   and locate the "Apple Internal Keyboard" entry by hand. Confirm the vendor/product with the user before writing.

2. **Write the remap.** With vendor and product captured into shell variables:
   ```bash
   defaults -currentHost write -g "com.apple.keyboard.modifiermapping.${VENDOR}-${PRODUCT}-0" -array '
     {
       HIDKeyboardModifierMappingSrc = 30064771129;
       HIDKeyboardModifierMappingDst = 30064771296;
     }
   '
   ```
   - `30064771129` = `0x700000039` = HID usage for Caps Lock
   - `30064771296` = `0x7000000E0` = HID usage for Left Control

3. **Tell the user to log out and back in** (or reboot) for the remap to apply. macOS reads this setting at login.

This change is scoped to the specific built-in keyboard by vendor+product ID, so external keyboards keep their default Caps Lock behavior.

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

#### Google Chrome

```bash
brew install --cask google-chrome
```

If brew isn't installed, offer to install it first (same as the companion skill).

#### oh-my-zsh

```bash
sh -c "$(curl -fsSL https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/HEAD/tools/install.sh)"
```

The installer is interactive — it asks whether to change the default shell to zsh. On modern macOS the default is already zsh, so it's a no-op confirmation. The installer also backs up the existing `~/.zshrc` to `~/.zshrc.pre-oh-my-zsh` and writes a new one.

**Important:** if the companion skill ([[dloffre-claude-setup]]) has already added aliases to `~/.zshrc`, the oh-my-zsh installer will move them into the backup file. After install, re-append the aliases (or merge them back from the backup). To avoid this, install oh-my-zsh *before* running the companion skill on a fresh machine.

If the user is running both skills together, recommend this order:
1. `dloffre-macos-setup` first (oh-my-zsh writes a fresh `.zshrc`)
2. `dloffre-claude-setup` second (appends aliases to the oh-my-zsh-managed file)

#### Catppuccin Mocha — Ghostty

Set Ghostty's theme to the bundled Catppuccin Mocha. Ghostty ships all four Catppuccin flavors built in, so no download needed.

```bash
mkdir -p ~/.config/ghostty
# Append theme = catppuccin-mocha if not already present
if ! grep -q "^theme\s*=" ~/.config/ghostty/config 2>/dev/null; then
  echo "theme = catppuccin-mocha" >> ~/.config/ghostty/config
else
  # Existing theme line — show diff and ask before overwriting
  echo "Existing theme line found in ~/.config/ghostty/config — confirm before changing."
fi
```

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
