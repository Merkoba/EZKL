# ezkl

A lightweight, bookmark-based `z.sh` alternative for jumping to directories in the terminal, with `rofi` selection for ambiguous matches and subdirectory chaining.

## Requirements

- **Python 3** (no external Python packages required)
- **`rofi`** (optional — used to pick a directory when multiple remembered paths match)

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

Wrap this in a shell function (for example, `z`) so it is fast to type and automatically forgets directories that no longer exist.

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
ezkl remember

# Bookmark another directory
ezkl remember ~/code/ezkl

# Jump using your shell function
z ezk

# Remove a bookmark
ezkl forget ~/code/ezkl

# Inspect all bookmarks
ezkl list
```

## Multiple Matches (`rofi`)

Matches are case-insensitive and ranked by relevance: exact directory name matches rank highest, followed by prefix matches and substring matches, with segments closer to the end of the path weighted higher.

When more than one remembered path matches, `rofi` opens so you can pick the destination:

- **`Enter`** — Jump to the selected directory.
- **`Alt+1`** — Forget the highlighted directory.
- **`Esc`** — Cancel without changing directories.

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
