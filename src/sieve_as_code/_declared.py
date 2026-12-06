"""Declared filter files: load, validate and render (FR-DECL.1-5, FR-DECL.7)."""

import re
import unicodedata
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from sieve_as_code._model import Filter, FilterOrder, ValidationError
from sieve_as_code._settings import AccountPaths

_FILTER_KEYS = frozenset({"name", "raw_sieve", "enabled"})

# BR-17: extension-gated commands and tags; both match case-insensitively.
_COMMAND_EXTENSIONS = {
    "fileinto": "fileinto",
    "reject": "reject",
    "ereject": "ereject",
    "vacation": "vacation",
    "include": "include",
    "set": "variables",
    "addflag": "imap4flags",
    "setflag": "imap4flags",
    "removeflag": "imap4flags",
}
_TAG_EXTENSIONS = {"copy": "copy", "regex": "regex"}
_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


@dataclass(frozen=True)
class CheckReport:
    """Issue lines (`<file>: <field>: <problem>`) of the declared files. FR-CHK.1."""

    issues: tuple[str, ...]

    @property
    def clean(self) -> bool:
        """True when there is no issue."""
        return not self.issues


@dataclass(frozen=True)
class Mailbox:
    """A `fileinto` target; `name` is None when it is not a plain quoted string."""

    line: int
    name: str | None


@dataclass(frozen=True)
class ScriptFacts:
    """What `plan` needs from a script: `require` extensions and `fileinto` targets."""

    required: frozenset[str]
    mailboxes: tuple[Mailbox, ...]


class _Scanner:
    """One pass over a Sieve script for BR-16, BR-17, BR-22, BR-23 and facts."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.pos = 0
        self.line = 1
        self.open: list[tuple[str, int]] = []
        self.required: set[str] = set()
        self.uses: list[tuple[str, int, str]] = []
        self.command_position = True
        self.in_require = False
        self.mailbox_line: int | None = None
        self.mailbox: str | None = None
        self.mailboxes: list[Mailbox] = []
        self.found: list[tuple[int, str]] = []

    def problems(self) -> list[str]:
        """Every certain error as `line N: ...`, by line. Unit 3 BR-22.

        After an unterminated string, comment or `text:` block nothing later is
        reliable, so the end-of-script checks are skipped.
        """
        stopped = False
        while self.pos < len(self.text) and not stopped:
            stopped = self._step()
        if not stopped:
            self._end_fileinto()
            for char, line in self.open:
                self.found.append((line, f"unbalanced {char!r}"))
            for name, line, extension in self.uses:
                if extension not in self.required:
                    self.found.append((line, f'{name!r} needs require "{extension}"'))
        for mailbox in self.mailboxes:
            if mailbox.name is None:  # BR-23
                self.found.append(
                    (mailbox.line, "fileinto target is not a plain quoted string")
                )
        return [f"line {line}: {text}" for line, text in sorted(self.found)]

    def _stop(self, line: int, text: str) -> bool:
        self.found.append((line, text))
        return True

    def _step(self) -> bool:
        """Advance one token; True when the scan cannot go on."""
        text, pos = self.text, self.pos
        char = text[pos]
        if char == "\n":
            self.line += 1
        elif char == "#":
            self.pos = text.find("\n", pos) if "\n" in text[pos:] else len(text)
            return False
        elif text.startswith("/*", pos):
            return self._skip_block_comment()
        elif char == '"':
            return self._read_string()
        elif char in "{[":
            self.open.append((char, self.line))
            self.command_position = char == "{"
        elif char in "}]":
            self._close(char)
            return False
        elif char == ";":
            self._end_fileinto()
            self.command_position = True
            self.in_require = False
        elif char == ":" and (tag := _WORD.match(text, pos + 1)):
            self._use_tag(tag.group().lower())
            self.pos = tag.end()
            return False
        elif word := _WORD.match(text, pos):
            return self._read_word(word)
        self.pos += 1
        return False

    def _skip_block_comment(self) -> bool:
        end = self.text.find("*/", self.pos + 2)
        if end == -1:
            return self._stop(self.line, "unterminated comment")
        self.line += self.text.count("\n", self.pos, end)
        self.pos = end + 2
        return False

    def _read_string(self) -> bool:
        text, start = self.text, self.line
        pos = self.pos + 1
        while pos < len(text) and text[pos] != '"':
            if text[pos] == "\\":
                pos += 1
            self.line += text[pos : pos + 1] == "\n"
            pos += 1
        if pos >= len(text):
            return self._stop(start, "unterminated string")
        if self.in_require:
            self.required.add(text[self.pos + 1 : pos].lower())
        if self.mailbox_line is not None:
            value = text[self.pos + 1 : pos]
            self.mailbox = None if "${" in value else re.sub(r"\\(.)", r"\1", value)
        self.pos = pos + 1
        self.command_position = False
        return False

    def _close(self, char: str) -> None:
        if char == "]":
            self.mailbox = None
        else:
            self._end_fileinto()
        wanted = "{" if char == "}" else "["
        if self.open and self.open[-1][0] == wanted:
            self.open.pop()
        else:
            self.found.append((self.line, f"unbalanced {char!r}"))
        self.command_position = char == "}"
        self.pos += 1

    def _use_tag(self, tag: str) -> None:
        if tag in _TAG_EXTENSIONS:
            self.uses.append((f":{tag}", self.line, _TAG_EXTENSIONS[tag]))
        self.command_position = False

    def _read_word(self, word: re.Match[str]) -> bool:
        name = word.group().lower()
        self.pos = word.end()
        rest = self.text[self.pos :].split("\n", 1)[0]
        if name == "text" and re.fullmatch(r":[ \t\r]*(#.*)?", rest):
            return self._skip_text_block(len(rest))
        if self.command_position:
            if name in _COMMAND_EXTENSIONS:
                self.uses.append((name, self.line, _COMMAND_EXTENSIONS[name]))
            self.in_require = name == "require"
            if name == "fileinto":
                self.mailbox_line, self.mailbox = self.line, None
                self.command_position = False
                return False
        self.mailbox = None
        self.command_position = False
        return False

    def _end_fileinto(self) -> None:
        """Unit 4 BR-17: the last argument before `;` or `}` is the mailbox."""
        if self.mailbox_line is not None:
            self.mailboxes.append(Mailbox(self.mailbox_line, self.mailbox))
            self.mailbox_line = None

    def _skip_text_block(self, rest_length: int) -> bool:
        start = self.line
        lines = self.text[self.pos + rest_length :].split("\n")
        for count, body_line in enumerate(lines[1:], start=1):
            if body_line.rstrip("\r") == ".":
                self.line += count
                self.pos += rest_length + sum(len(item) + 1 for item in lines[:count])
                self.pos += len(body_line)
                self.mailbox = None
                self.command_position = False
                return False
        return self._stop(start, "unterminated text: block")


Issue = tuple[str, str]  # (file label, `<file>: <field>: <problem>`)


def _issue(file: str, field: str, problem: str) -> Issue:
    """FR-CHK.1: one issue line; it holds names and fixed wording only (BR-4)."""
    return file, f"{file}: {field}: {problem}"


def script_facts(script: str) -> ScriptFacts:
    """`require` extensions and `fileinto` targets of `script` (Unit 4 BR-17)."""
    scanner = _Scanner(script)
    scanner.problems()
    return ScriptFacts(frozenset(scanner.required), tuple(scanner.mailboxes))


def normalize_whitespace(script: str) -> str:
    """Tabs to 4 spaces, no trailing whitespace per line or at the end. BR-12."""
    return "\n".join(line.expandtabs(4).rstrip() for line in script.split("\n")).rstrip(
        "\n"
    )


_PLAIN_KEY = re.compile(r"[A-Za-z0-9._-]{1,64}")
_UNNAMED_NOTE = "not checked against filters — a filter file has no usable name"


class _RepeatLoader(yaml.SafeLoader):
    """Safe YAML loader that records the line of each repeated mapping key. BR-8."""

    def __init__(self, stream: str) -> None:
        super().__init__(stream)
        self.repeats: list[int] = []

    def construct_mapping(
        self, node: yaml.MappingNode, deep: bool = False
    ) -> dict[Any, Any]:
        seen: set[str] = set()
        for key_node, _ in node.value:
            if not isinstance(key_node, yaml.ScalarNode):
                continue
            if key_node.value in seen:
                self.repeats.append(key_node.start_mark.line + 1)
            seen.add(key_node.value)
        return super().construct_mapping(node, deep)


def _key_text(key: object) -> str:
    """BR-10: a plain key as written, anything else as `<key>`."""
    text = str(key)
    return text if _PLAIN_KEY.fullmatch(text) else "<key>"


def _check_filter(label: str, entry: Mapping[str, Any]) -> list[Issue]:
    """BR-4, BR-16, BR-17, Unit 3 BR-22, BR-23 for one filter's fields."""
    issues: list[Issue] = []
    for field in ("name", "raw_sieve"):
        if field not in entry:
            issues.append(_issue(label, field, "missing field"))
        elif not isinstance(entry[field], str) or not entry[field].strip():
            issues.append(_issue(label, field, "must be a non-blank string"))
    if not isinstance(entry.get("enabled", True), bool):
        issues.append(_issue(label, "enabled", "must be true or false"))
    script = entry.get("raw_sieve")
    if isinstance(script, str) and script.strip():
        found = _Scanner(script).problems()
        issues += [_issue(label, "raw_sieve", problem) for problem in found]
    return issues


def _filter_of(entry: Mapping[str, Any]) -> Filter | None:
    """The filter behind `entry` when it has a usable name, so order checks can run."""
    name, script = entry.get("name"), entry.get("raw_sieve")
    if not isinstance(name, str) or not name.strip():
        return None
    enabled = entry.get("enabled", True)
    return Filter(
        name=name,
        raw_sieve=script if isinstance(script, str) else "",
        enabled=enabled if isinstance(enabled, bool) else True,
    )


def _check_duplicates(filters: Sequence[Filter], labels: Sequence[str]) -> list[Issue]:
    """BR-6, Unit 3 BR-23: one issue on each later holder of a name."""
    first: dict[str, int] = {}
    issues: list[Issue] = []
    for index, item in enumerate(filters):
        if item.name not in first:
            first[item.name] = index
        elif labels[first[item.name]] == labels[index]:
            issues.append(_issue(labels[index], "name", "listed more than once"))
        else:
            earlier = labels[first[item.name]]
            issues.append(_issue(labels[index], "name", f"duplicate of {earlier!r}"))
    return issues


def _check_order(
    filters: Sequence[Filter], order: FilterOrder, label: str, complete: bool = True
) -> list[Issue]:
    """BR-8: the sequence lists every declared filter exactly once.

    `complete` is False when a filter file has no usable name; the checks that name
    filters are then skipped, with one note (Unit 10 BR-9).
    """
    declared = {item.name for item in filters}
    listed: set[str] = set()
    issues: list[Issue] = []
    for name in order.sequence:
        if name in listed:
            issues.append(_issue(label, "sequence", f"lists {name!r} twice"))
        elif complete and name not in declared:
            issues.append(_issue(label, "sequence", f"lists unknown filter {name!r}"))
        listed.add(name)
    if not complete:
        return issues + [_issue(label, "sequence", _UNNAMED_NOTE)]
    for name in sorted(declared - listed):
        issues.append(_issue(label, "sequence", f"is missing filter {name!r}"))
    return issues


def _raise_issues(issues: Sequence[Issue]) -> None:
    """FR-CHK.2: raise every issue together, by file then position."""
    if issues:
        lines = _lines(issues)
        raise ValidationError("\n".join(lines), lines)


def _lines(issues: Sequence[Issue]) -> tuple[str, ...]:
    """Issue lines ordered by file label; the sort is stable, so by position within."""
    return tuple(line for _, line in sorted(issues, key=lambda issue: issue[0]))


def validate_declared(filters: Sequence[Filter], order: FilterOrder) -> None:
    """Raise one `ValidationError` with every FR-DECL.5, 7, 8 issue. Unit 3 BR-21."""
    issues: list[Issue] = []
    labels = [f"filter {item.name!r}" for item in filters]
    for label, item in zip(labels, filters, strict=True):
        entry = {
            "name": item.name,
            "raw_sieve": item.raw_sieve,
            "enabled": item.enabled,
        }
        issues += _check_filter(label, entry)
    issues += _check_duplicates(filters, labels)
    issues += _check_order(filters, order, "order")
    _raise_issues(issues)


def _read_mapping(path: Path) -> tuple[dict[str, Any] | None, list[Issue]]:
    """The YAML mapping in `path`, or an issue. BR-4: never the parser's own text."""
    loader: _RepeatLoader | None = None
    try:
        loader = _RepeatLoader(path.read_text(encoding="utf-8"))
        parsed = loader.get_single_data()
    except OSError as error:
        return None, [_issue(path.name, "-", f"cannot be read ({error.strerror})")]
    except UnicodeDecodeError:
        return None, [_issue(path.name, "-", "is not valid UTF-8")]
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        where = f" (line {mark.line + 1})" if mark is not None else ""
        return None, [_issue(path.name, "-", f"cannot read as YAML{where}")]
    finally:
        if loader is not None:
            loader.dispose()
    if not isinstance(parsed, dict):
        return None, [_issue(path.name, "-", "must be a YAML mapping")]
    return parsed, [
        _issue(path.name, "-", f"duplicate key (line {line})")
        for line in loader.repeats
    ]


def _read_filter(path: Path) -> tuple[Filter | None, list[Issue]]:
    """BR-1: BR-3, BR-4, BR-5, BR-16, BR-17 for one file."""
    entry, issues = _read_mapping(path)
    if entry is None:
        return None, issues
    issues += [
        _issue(path.name, _key_text(key), "unknown key")
        for key in entry
        if key not in _FILTER_KEYS
    ]
    return _filter_of(entry), issues + _check_filter(path.name, entry)


def _read_order(path: Path) -> tuple[FilterOrder | None, list[Issue]]:
    """BR-2: BR-7 for the order file."""
    entry, issues = _read_mapping(path)
    if entry is None:
        return None, issues
    if set(entry) != {"sequence"}:
        shape = _issue(path.name, "-", "must hold exactly the key 'sequence'")
        return None, issues + [shape]
    names = entry["sequence"]
    if not isinstance(names, list) or not all(
        isinstance(name, str) and name.strip() for name in names
    ):
        return None, issues + [
            _issue(path.name, "sequence", "must be a list of filter names")
        ]
    return FilterOrder(sequence=tuple(names)), issues


def _filter_files(paths: AccountPaths) -> list[Path]:
    """BR-2: `*.yaml` files directly inside the filters directory, sorted."""
    if not paths.filters_dir.is_dir():
        return []
    return sorted(path for path in paths.filters_dir.glob("*.yaml") if path.is_file())


def _collect(
    paths: AccountPaths, require_files: bool
) -> tuple[list[Issue], list[Filter], FilterOrder | None]:
    """Unit 10 BR-1 to BR-3: every issue of the declared files, read-only."""
    issues: list[Issue] = []
    if require_files:
        for target, exists in (
            (paths.filters_dir, paths.filters_dir.is_dir()),
            (paths.order_file, paths.order_file.is_file()),
        ):
            if not exists:
                issues.append(
                    _issue(target.name, "-", "not found; run `import` or create it")
                )
    filters: list[Filter] = []
    labels: list[str] = []
    complete = True
    for path in _filter_files(paths):
        item, found = _read_filter(path)
        issues += found
        if item is None:
            complete = False
        else:
            filters.append(item)
            labels.append(path.name)
    issues += _check_duplicates(filters, labels)
    order = None
    if paths.order_file.is_file():
        order, found = _read_order(paths.order_file)
        issues += found
        if order is not None:
            issues += _check_order(filters, order, paths.order_file.name, complete)
    return issues, filters, order


def check_declared(
    paths: AccountPaths, *, require_files: bool = True
) -> tuple[str, ...]:
    """Every issue of an account's declared files, empty when clean. FR-CHK.1, BR-6.

    Reads files only: no `proton-cli` call, no audit line. `require_files=False`
    skips an absent filters directory or order file (`import`, Unit 10 BR-3).
    """
    return _lines(_collect(paths, require_files)[0])


def load_declared(paths: AccountPaths) -> tuple[list[Filter], FilterOrder]:
    """Parse and validate an account's filter files and order file. BR-1 to BR-9."""
    issues, filters, order = _collect(paths, True)
    _raise_issues(issues)
    assert order is not None  # no issues means the order file loaded
    return filters, order


def _filter_filename(name: str) -> str:
    """BR-10: `<name>.yaml` that cannot leave or hide inside the directory."""
    safe = re.sub(r"[/\\\x00]", "_", name)
    if safe.startswith("."):
        safe = "_" + safe[1:]
    return f"{safe}.yaml"


class _BlockDumper(yaml.SafeDumper):
    """Writes multi-line strings as `|` literal blocks. BR-13."""


_BlockDumper.add_representer(
    str,
    lambda dumper, value: dumper.represent_scalar(
        "tag:yaml.org,2002:str", value, style="|" if "\n" in value else None
    ),
)


def _dump(data: dict[str, Any]) -> str:
    return yaml.dump(
        data, Dumper=_BlockDumper, sort_keys=False, allow_unicode=True, width=1000
    )


def _file_key(filename: str) -> str:
    return unicodedata.normalize("NFC", filename).casefold()


def free_filename(name: str, taken: Collection[str]) -> str:
    """BR-10 file name, or `<base> (n).yaml` with the lowest free `n`. BR-20."""
    base = _filter_filename(name)
    used = {_file_key(filename) for filename in taken}
    candidate, count = base, 0
    while _file_key(candidate) in used:
        count += 1
        candidate = f"{base.removesuffix('.yaml')} ({count}).yaml"
    return candidate


def render(
    filters: Sequence[Filter], order: FilterOrder, paths: AccountPaths
) -> dict[Path, str]:
    """File text per path for the declared files; writes nothing. BR-10 to BR-20."""
    rendered: dict[Path, str] = {paths.order_file: _dump({"sequence": order.sequence})}
    taken: list[str] = []
    for item in filters:
        filename = free_filename(item.name, taken)
        taken.append(filename)
        entry: dict[str, Any] = {
            "name": item.name,
            "raw_sieve": normalize_whitespace(item.raw_sieve),
        }
        if not item.enabled:
            entry["enabled"] = False
        rendered[paths.filters_dir / filename] = _dump(entry)
    return rendered


def load_local(
    paths: AccountPaths,
) -> tuple[dict[Path, Filter], tuple[str, ...] | None]:
    """Filter files by path and the order sequence (None if absent). BR-19."""
    issues: list[Issue] = []
    loaded: dict[Path, Filter] = {}
    for path in _filter_files(paths):
        item, found = _read_filter(path)
        issues += found
        if item is not None:
            loaded[path] = item
    issues += _check_duplicates(list(loaded.values()), [path.name for path in loaded])
    order = None
    if paths.order_file.is_file():
        order, found = _read_order(paths.order_file)
        issues += found
    _raise_issues(issues)
    return loaded, None if order is None else order.sequence
