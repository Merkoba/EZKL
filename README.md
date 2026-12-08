# ezkl

A lightweight, bookmark-based `z.sh` alternative for jumping to directories in the terminal, with `rofi` selection for ambiguous matches and subdirectory chaining.

## Requirements

- **Python 3** (no external Python packages required)
- **`rofi`** (optional — used to pick a directory when multiple remembered paths match; without it, the top-ranked match is used)

## Installation

### Arch Linux (AUR)

There is an AUR package available for `ezkl`.

### Nix Flakes

Install into your profile:

```sh
nix profile install github:madprops/ezkl
```

Or run directly without installing:

```sh
nix run github:madprops/ezkl -- list
```

### From Source

```sh
git clone https://github.com/madprops/ezkl.git
chmod +x ezkl/ezkl.py
ln -s "$PWD/ezkl/ezkl.py" ~/.local/bin/ezkl
```

Make sure `~/.local/bin` is on your `PATH`.

## Shell Setup

Because a child process cannot change the parent shell's working directory, jumping uses command substitution:

```sh
cd "$(ezkl jump something)"
```

Wrap this in shell functions so it is fast to type. The suggested setup is:

| Function | Runs | Purpose |
| :--- | :--- | :--- |
| `z` | `ezkl jump` | Jump to a remembered directory (and forget it if it no longer exists). |
| `zz` | `ezkl remember` | Remember the current directory. |
| `zzz` | `ezkl forget` | Forget the current directory. |

### Fish

Add to `~/.config/fish/functions/z.fish` (or `~/.config/fish/config.fish`):

```fish
function z
    set -l p (ezkl jump $argv)

    if test -n "$p"
        cd "$p"

        if test $status -ne 0
            ezkl forget "$p"
        end
    end
end
```

Add `~/.config/fish/functions/zz.fish`:

```fish
function zz
    ezkl remember $argv
end
```

Add `~/.config/fish/functions/zzz.fish`:

```fish
function zzz
    ezkl forget $argv
end
```

### Bash / Zsh

Add to `~/.bashrc` or `~/.zshrc`:

```sh
z() {
    local p
    p="$(ezkl jump "$@")"

    if [ -n "$p" ]; then
        cd "$p" || ezkl forget "$p"
    fi
}

zz() {
    ezkl remember "$@"
}

zzz() {
    ezkl forget "$@"
}
```

## Commands

| Command | Description |
| :--- | :--- |
| `ezkl remember [path]` | Remember the current directory, or the given directory path (supports `~` and relative paths). |
| `ezkl jump <keyword> [subdirs...] [!]` | Print the best matching remembered path (or open `rofi` if multiple paths match). |
| `ezkl forget [path]` | Forget the current directory, or the given path (works even if the directory was already deleted). |
| `ezkl list` | Print all remembered paths. |
| `ezkl clear` | Forget all remembered paths (prompts for confirmation). |

Examples:

```sh
# Bookmark the current directory
cd ~/code/ezkl
zz              # same as: ezkl remember

# Bookmark another directory
zz ~/code/other # same as: ezkl remember ~/code/other

# Jump using your shell function
z ezk           # cd ~/code/ezkl

# Forget the current directory
cd ~/code/ezkl
zzz             # same as: ezkl forget

# Forget another directory (works even if it was already deleted)
zzz ~/code/other

# Inspect all bookmarks
ezkl list
```

## Multiple Matches (`rofi`)

Matches are case-insensitive and ranked by relevance: exact directory name matches rank highest, followed by prefix matches and substring matches, with segments closer to the end of the path weighted higher.

When more than one remembered path matches, `rofi` opens so you can pick the destination:

- **`Enter`** — Jump to the selected directory.
- **`Alt+1`** — Forget the highlighted directory.
- **`Esc`** — Cancel without changing directories.

If `rofi` is not installed, or there is no graphical display (for example over SSH or on a VPS), `ezkl` skips `rofi` and jumps to the top-ranked match, as if `!` had been given.

## Chains

You can chain multiple keywords to jump straight into nested subdirectories of a remembered path:

- The **first keyword** matches a remembered root path.
- Each **following keyword** walks into a matching subdirectory inside it (case-insensitive, preferring exact matches before prefix matches).

For example, if `~/code/ezkl` is remembered and contains `bin/trees`:

```sh
z ezk bi tre
```

This resolves to `~/code/ezkl/bin/trees`. If multiple subdirectories share a prefix, the first match alphabetically is picked.

## Shortcut (`!`)

Append `!` at the end of a jump command to skip `rofi` and automatically select the top-ranked match:

```sh
z ezk !
z ezk!
z ezk bi tre !
```

> **Bash / Zsh note:** If interactive history expansion is enabled in your shell, prefer a space before `!` (`z ezk !`) so the shell does not treat `ezk!` as a history reference.

## Storage

Remembered paths are stored one per line in:

```text
~/.config/ezkl/paths.txt
```

If `XDG_CONFIG_HOME` is set, `ezkl` stores the file at `$XDG_CONFIG_HOME/ezkl/paths.txt`.

## License

Boost Software License 1.0 — see [LICENSE](LICENSE).
