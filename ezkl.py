#!/usr/bin/env python3
from os import getcwd, getenv, replace, unlink
from os.path import abspath, expanduser, isabs, join, normpath, samefile
from pathlib import Path
from shutil import which
from subprocess import PIPE, Popen
from sys import argv, stderr
from tempfile import NamedTemporaryFile
from typing import List, Optional


class Match:
    """A candidate remembered path and its relevance score."""

    def __init__(self, path: str) -> None:
        self.path = path
        self.level = 0.0


class MatchList:
    """Collection of matching paths with relevance-based sorting."""

    items: List[Match]

    def __init__(self) -> None:
        self.items = []

    def add(self, match: Match) -> None:
        self.items.append(match)

    def first(self) -> Match:
        return self.items[0]

    def empty(self) -> bool:
        return len(self.items) == 0

    def sort(self, keyword: str) -> None:
        """Score matches by closeness to the basename and match strength."""
        kw = keyword.lower()

        for item in self.items:
            lowpath = item.path.lower()
            level = 0.0

            if "/" in kw:
                # Multi-segment keyword: favor matches at the end of the path.
                clean_kw = kw.strip("/")

                if lowpath == kw or lowpath.endswith("/" + clean_kw):
                    level = 100.0
                elif clean_kw and clean_kw in lowpath:
                    level = 40.0
            else:
                parts = [p for p in item.path.split("/") if p]
                parts.reverse()

                # Higher score for segments closer to the basename (i == 0).
                for i, part in enumerate(parts):
                    pl = part.lower()
                    weight = 1.0 / (i + 1)

                    if pl == kw:
                        score = 100.0 * weight
                    elif pl.startswith(kw):
                        score = 60.0 * weight
                    elif kw in pl:
                        score = 30.0 * weight
                    else:
                        continue

                    if score > level:
                        level = score

            item.level = level

        self.items.sort(key=lambda x: (-x.level, x.path))

    def paths(self) -> List[str]:
        return [x.path for x in self.items]


class Args:
    """Parsed CLI arguments for the current invocation."""

    mode = ""
    keyword = ""
    extra: List[str] = []
    auto_first = False

    @staticmethod
    def print_help() -> None:
        """Print command usage to stderr."""
        info("remember [path] = remember current dir or given path")
        info("jump <keyword> [subdirs...] [!] = jump to a remembered path")
        info("forget [path] = forget current dir or given path")
        info("list = list remembered paths")
        info("clear = forget all remembered paths")
        info("----")
        info("Create a shell function around 'cd \"$(ezkl jump ...)\"'")

    @staticmethod
    def get_args() -> None:
        """Parse command-line arguments and validate the command mode."""
        args = argv[1:]
        Args.mode = args[0] if args else ""
        Args.keyword = ""
        Args.extra = []
        Args.auto_first = False

        if Args.mode in ("", "-h", "--help", "help"):
            Args.print_help()
            exit(0)

        if Args.mode not in ("remember", "forget", "jump", "list", "clear"):
            info(f"Unknown command: {Args.mode}")
            Args.print_help()
            exit(1)

        raw = " ".join(args[1:]) if len(args) > 1 else ""

        if Args.mode == "jump":
            tokens = raw.split()

            # Detect trailing '!' shortcut (either standalone or attached to last token).
            if tokens:
                if tokens[-1] == "!":
                    Args.auto_first = True
                    tokens.pop()
                elif tokens[-1].endswith("!"):
                    Args.auto_first = True
                    tokens[-1] = tokens[-1][:-1]

                    if not tokens[-1]:
                        tokens.pop()

            if not tokens:
                exit(0)

            Args.keyword = tokens[0]
            Args.extra = tokens[1:]
        else:
            Args.keyword = raw


class Paths:
    """Storage and operations for remembered directory paths."""

    pwd = ""
    filepath = Path("")
    paths: List[str] = []

    @staticmethod
    def get_pwd() -> None:
        """Resolve the current working directory, preserving symlinks when $PWD matches."""
        env_pwd = getenv("PWD")

        try:
            cwd = getcwd()
        except OSError:
            # The current directory was deleted; fall back to $PWD so that
            # commands like 'forget' still work from inside it.
            Paths.pwd = Paths.clean_path(env_pwd) if env_pwd else ""
            return

        if env_pwd:
            try:
                if samefile(env_pwd, cwd):
                    Paths.pwd = Paths.clean_path(env_pwd)
                    return
            except OSError:
                pass

        Paths.pwd = Paths.clean_path(cwd)

    @staticmethod
    def resolve_path(raw: str) -> str:
        """Expand ~, resolve relative paths against PWD, and normalize trailing slashes."""
        expanded = expanduser(raw)

        if not isabs(expanded):
            expanded = normpath(join(Paths.pwd, expanded))
        else:
            expanded = normpath(abspath(expanded))

        return Paths.clean_path(expanded)

    @staticmethod
    def get_paths() -> None:
        """Load remembered paths from the XDG config directory."""
        config_root = Path(getenv("XDG_CONFIG_HOME") or "~/.config").expanduser()
        configdir = config_root / "ezkl"
        configdir.mkdir(parents=True, exist_ok=True)
        Paths.filepath = configdir / "paths.txt"
        Paths.filepath.touch(exist_ok=True)

        with open(Paths.filepath, "r", encoding="utf-8") as file:
            raw_lines = file.read().splitlines()

        loaded: List[str] = []
        seen = set()

        for line in raw_lines:
            if not line.strip():
                continue

            cleaned = Paths.clean_path(line)

            if cleaned not in seen:
                seen.add(cleaned)
                loaded.append(cleaned)

        Paths.paths = loaded

    @staticmethod
    def filter_path(path: str) -> None:
        """Prepend path to the remembered list, removing any duplicates."""
        Paths.paths = [path] + [p for p in Paths.paths if p != path]

    @staticmethod
    def remember_path(raw_path: str) -> None:
        """Validate and add a directory path to the remembered list."""
        path = Paths.resolve_path(raw_path)

        if not Path(path).is_dir():
            info(f"Not a valid directory: {path}")
            exit(1)

        if path in Paths.paths:
            info("Path already remembered")
        else:
            Paths.filter_path(path)
            update_file()
            info("Path remembered")

    @staticmethod
    def forget_path(raw_path: str) -> None:
        """Remove a path from the remembered list (even if it no longer exists on disk)."""
        cleaned = Paths.clean_path(raw_path)
        target: Optional[str] = None

        if cleaned in Paths.paths:
            target = cleaned
        else:
            resolved = Paths.resolve_path(raw_path)

            if resolved in Paths.paths:
                target = resolved

        if target is None:
            info("Path is not remembered")
            return

        Paths.paths = [p for p in Paths.paths if p != target]
        update_file()
        info("Path forgotten")

    @staticmethod
    def clean_path(path: str) -> str:
        """Strip trailing slashes while preserving the root directory '/'."""
        stripped = path.rstrip("/")
        return stripped if stripped else ("/" if path.startswith("/") else "")

    @staticmethod
    def list_paths() -> None:
        """Print all remembered paths to stdout."""
        for path in Paths.paths:
            print(path)

    @staticmethod
    def clear_paths() -> None:
        """Prompt for confirmation and clear all remembered paths."""
        if not Paths.paths:
            info("No paths remembered yet")
            return

        try:
            ans = input("Forget all paths? (y/N): ").strip().lower()

            if ans in ("y", "yes"):
                Paths.paths = []
                update_file()
                info("Paths cleared")
        except (KeyboardInterrupt, EOFError):
            print(file=stderr)


def get_matches(keyword: str) -> MatchList:
    """Return all remembered paths matching keyword, sorted by relevance."""
    matches = MatchList()
    lowkeyword = keyword.lower()

    for path in Paths.paths:
        if lowkeyword in path.lower():
            matches.add(Match(path))

    matches.sort(keyword)
    return matches


def update_file() -> None:
    """Atomically write the remembered paths list to disk."""
    content = ("\n".join(Paths.paths) + "\n") if Paths.paths else ""
    tmp_path = ""

    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=Paths.filepath.parent,
            prefix=".paths.",
            delete=False,
        ) as tmp:
            tmp_path = tmp.name
            tmp.write(content)

        replace(tmp_path, Paths.filepath)
    except Exception:
        if tmp_path:
            try:
                unlink(tmp_path)
            except OSError:
                pass

        raise


def rofi_available() -> bool:
    """Return True if rofi is on PATH and a graphical display is available."""
    if not which("rofi"):
        return False

    return bool(getenv("DISPLAY") or getenv("WAYLAND_DISPLAY"))


def select_match(matches: MatchList) -> None:
    """Launch rofi to pick a match or forget an entry with Alt+1."""
    cmd = ["rofi", "-dmenu", "-p", "Select Match (Alt+1 Forget)"]

    try:
        proc = Popen(cmd, stdout=PIPE, stdin=PIPE, text=True)
    except FileNotFoundError:
        info("rofi not found; install rofi or append '!' to auto-select the first match")
        exit(1)

    ans = proc.communicate("\n".join(matches.paths()))[0].rstrip("\r\n")

    if ans == "":
        return

    code = proc.returncode

    if code == 10:
        Paths.forget_path(ans)
    elif code == 0:
        output(ans)


def jump() -> None:
    """Find matching remembered paths and print the resolved destination."""
    if not Paths.paths:
        info("No paths remembered yet")
        exit(1)

    matches = get_matches(Args.keyword)

    if matches.empty():
        info("No path found")
        exit(1)

    if len(matches.items) > 1 and not Args.auto_first and rofi_available():
        select_match(matches)
    else:
        output(matches.first().path)


def output(path: str) -> None:
    """Resolve any chained subdirectories and print the final path."""
    path = resolve_extra(path)
    print(path)


def find_subdir(parent: Path, query: str) -> Optional[Path]:
    """Find the best matching subdirectory inside parent for a chain segment."""
    try:
        entries = sorted(parent.iterdir(), key=lambda p: p.name.lower())
    except OSError:
        return None

    dirs: List[Path] = []

    for entry in entries:
        try:
            if entry.is_dir():
                dirs.append(entry)
        except OSError:
            continue

    qlow = query.lower()

    # Prefer exact match, then case-insensitive exact, then case-sensitive prefix, then case-insensitive prefix.
    for candidate in dirs:
        if candidate.name == query:
            return candidate

    for candidate in dirs:
        if candidate.name.lower() == qlow:
            return candidate

    for candidate in dirs:
        if candidate.name.startswith(query):
            return candidate

    for candidate in dirs:
        if candidate.name.lower().startswith(qlow):
            return candidate

    return None


def resolve_extra(path: str) -> str:
    """Walk chained subdirectory keywords starting from path."""
    if not Args.extra:
        return path

    current = Path(path)

    for segment in Args.extra:
        matched = find_subdir(current, segment)

        if matched is None:
            break

        current = matched

    return str(current)


def info(msg: str, title: str = "ezkl") -> None:
    """Write a status or error message to stderr."""
    print(f"{title}: {msg}", file=stderr)


def main() -> None:
    """Entry point for the ezkl CLI."""
    Paths.get_pwd()
    Args.get_args()
    Paths.get_paths()

    if Args.mode == "remember":
        Paths.remember_path(Args.keyword or Paths.pwd)
    elif Args.mode == "forget":
        Paths.forget_path(Args.keyword or Paths.pwd)
    elif Args.mode == "list":
        Paths.list_paths()
    elif Args.mode == "clear":
        Paths.clear_paths()
    elif Args.mode == "jump":
        jump()


if __name__ == "__main__":
    main()
