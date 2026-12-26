"""One-pass literal scan over authoritative contract stores.

Read-only helper for the design-plan-convergence audit skill. It searches the
store directories named by the caller for the exact key literals given by the
caller and reports every hit position as one JSON document. It never decides
scope, semantics, or severity, never writes anything, and never executes
anything from the scanned files. The caller owns scope correctness; the script
owns finding every literal hit inside the given range in one pass per file.

Exit codes:
  0  success - one UTF-8 JSON document on stdout, nothing on stderr;
  2  invalid arguments - the caller must fix the input;
  1  incomplete coverage - a store could not be enumerated or read; no
     partial result is published.
"""

import argparse
import json
import os
import stat
import sys

PROG = "scan_contracts.py"


class UsageError(Exception):
    """Invalid arguments; the caller must fix the input."""


class CoverageError(Exception):
    """A store could not be enumerated or read completely."""

    def __init__(self, location, reason):
        super().__init__("%s: %s" % (location, reason))
        self.location = location
        self.reason = reason


def _build_parser():
    parser = argparse.ArgumentParser(
        prog=PROG,
        allow_abbrev=False,
        description=(
            "One-pass literal scan of the authoritative contract stores named "
            "by the caller. Prints one JSON document with per-store file "
            "counts, literal hit positions, and unmatched keys."
        ),
    )
    parser.add_argument(
        "--store",
        action="append",
        default=[],
        metavar="DIR",
        help="authoritative contract store directory; repeatable, at least one required",
    )
    parser.add_argument(
        "--key",
        action="append",
        default=[],
        metavar="TEXT",
        help="exact literal to search for, case-sensitive; repeatable, at least one required",
    )
    return parser


def _dedup_keys(raw_keys):
    """Exact-string dedup; reject empty, whitespace-only, and cross-line keys."""
    keys = []
    for key in raw_keys:
        if key == "":
            raise UsageError("empty --key value is not allowed")
        if key.strip() == "":
            raise UsageError("whitespace-only --key value is not allowed")
        if "\n" in key or "\r" in key:
            raise UsageError("multi-line --key value is not allowed")
        if key not in keys:
            keys.append(key)
    return keys


def _canonical_stores(raw_paths):
    """Deduplicate equivalent spellings of one directory; reject overlaps.

    Stores are numbered by first occurrence. Equivalent spellings (absolute
    path, trailing separators, case on Windows) collapse onto the first one.
    """
    canonical = []
    seen = set()
    for raw in raw_paths:
        resolved = os.path.normcase(os.path.abspath(raw))
        if resolved in seen:
            continue
        seen.add(resolved)
        canonical.append((raw, resolved))
    for index, (_, outer) in enumerate(canonical):
        # A filesystem root (e.g. "C:\", "/") already ends with a separator,
        # so only append one when it is missing; otherwise the prefix can
        # never match and the overlap check silently fails for roots.
        prefix = outer if outer.endswith(os.sep) else outer + os.sep
        for inner_index, (_, inner) in enumerate(canonical):
            if inner_index != index and inner.startswith(prefix):
                raise UsageError(
                    "store directories must not overlap: %r is inside %r"
                    % (inner, outer)
                )
    return canonical


def _parse_args(argv):
    parser = _build_parser()
    namespace = parser.parse_args(argv)
    raw_stores = namespace.store
    if not raw_stores:
        raise UsageError("at least one --store directory is required")
    if any(raw == "" for raw in raw_stores):
        raise UsageError("empty --store path is not allowed")
    if not namespace.key:
        raise UsageError("at least one --key literal is required")
    return _canonical_stores(raw_stores), _dedup_keys(namespace.key)


def _is_unsafe_link(path):
    """True for symlinks and, on Windows, directory junctions.

    os.walk(followlinks=False) still descends into junctions because they are
    not symlinks, so junction detection is required before traversal.
    """
    if os.path.islink(path):
        return True
    isjunction = getattr(os.path, "isjunction", None)
    if isjunction is not None:
        return isjunction(path)
    try:
        reparse_tag = os.lstat(path).st_reparse_tag
    except (OSError, AttributeError):
        return False
    return reparse_tag == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", None)


def _classify_entry(path):
    """Classify a traversed entry: 'file', 'dir', 'link', or 'special'."""
    if _is_unsafe_link(path):
        return "link"
    if os.path.isdir(path):
        return "dir"
    if os.path.isfile(path):
        return "file"
    return "special"


def _read_text(path):
    """Open once, decode strictly as UTF-8 with an optional BOM, and read all.

    Universal newlines translate CRLF and CR to LF before line splitting.
    """
    try:
        with open(path, "r", encoding="utf-8-sig", errors="strict") as handle:
            text = handle.read()
    except UnicodeDecodeError:
        raise CoverageError(path, "file is not valid UTF-8 text")
    except OSError as exc:
        raise CoverageError(path, "file cannot be read: %s" % (exc.strerror or str(exc)))
    if "\x00" in text:
        raise CoverageError(path, "file contains a NUL byte")
    return text


def _split_lines(text):
    if text == "":
        return []
    if text.endswith("\n"):
        text = text[:-1]
    return text.split("\n")


def _walk_error(error):
    location = getattr(error, "filename", None) or "store directory"
    reason = getattr(error, "strerror", None) or str(error)
    raise CoverageError(location, "directory cannot be enumerated: %s" % reason)


def _scan_store(store_id, display_path, canonical_path, keys):
    """Scan one store; return (file_count, hits). Raises CoverageError."""
    # The store root itself gets the same link-safety check as every nested
    # entry, judged from the given path (lstat-based) without resolving the
    # link target first.
    if _is_unsafe_link(canonical_path):
        raise CoverageError(
            display_path, "store root is a link or junction and cannot be traversed safely"
        )
    if not os.path.exists(canonical_path):
        raise CoverageError(display_path, "store directory does not exist")
    if not os.path.isdir(canonical_path):
        raise CoverageError(display_path, "store path is not a directory")
    hits = []
    file_count = 0
    try:
        for root, dirnames, filenames in os.walk(
            canonical_path, onerror=_walk_error, followlinks=False
        ):
            dirnames.sort()
            for dirname in dirnames:
                joined = os.path.join(root, dirname)
                if _is_unsafe_link(joined):
                    raise CoverageError(
                        joined, "directory link or junction cannot be traversed safely"
                    )
            for filename in sorted(filenames):
                path = os.path.join(root, filename)
                kind = _classify_entry(path)
                if kind == "link":
                    raise CoverageError(path, "file link cannot be traversed safely")
                if kind != "file":
                    raise CoverageError(path, "not a regular file")
                rel_path = os.path.relpath(path, canonical_path).replace(os.sep, "/")
                text = _read_text(path)
                file_count += 1
                for line_number, line in enumerate(_split_lines(text), 1):
                    for key in sorted({key for key in keys if key in line}):
                        hits.append(
                            {
                                "store_id": store_id,
                                "path": rel_path,
                                "line": line_number,
                                "key": key,
                            }
                        )
    except OSError as exc:
        location = getattr(exc, "filename", None) or display_path
        reason = getattr(exc, "strerror", None) or str(exc)
        raise CoverageError(location, "directory cannot be enumerated: %s" % reason)
    if file_count == 0:
        raise CoverageError(display_path, "store contains no files")
    return file_count, hits


def _run(stores, keys):
    """Scan every store before publishing; a failure anywhere publishes none."""
    stores_report = []
    all_hits = []
    total_files = 0
    for store_id, (display_path, canonical_path) in enumerate(stores, 1):
        file_count, hits = _scan_store(store_id, display_path, canonical_path, keys)
        stores_report.append(
            {"id": store_id, "path": display_path, "file_count": file_count}
        )
        all_hits.extend(hits)
        total_files += file_count
    all_hits.sort(
        key=lambda hit: (hit["store_id"], hit["path"], hit["line"], hit["key"])
    )
    matched = {hit["key"] for hit in all_hits}
    unmatched = sorted(key for key in keys if key not in matched)
    return {
        "stores": stores_report,
        "file_count": total_files,
        "key_count": len(keys),
        "hits": all_hits,
        "unmatched_keys": unmatched,
    }


def _write_stdout(text):
    stream = sys.stdout
    buffer = getattr(stream, "buffer", None)
    if buffer is None:
        stream.write(text)
    else:
        buffer.write(text.encode("utf-8"))
        buffer.flush()


def _write_stderr(text):
    stream = sys.stderr
    data = text.encode("utf-8", errors="backslashreplace")
    buffer = getattr(stream, "buffer", None)
    if buffer is None:
        stream.write(data.decode("utf-8", errors="backslashreplace"))
    else:
        buffer.write(data)
        buffer.flush()


def main(argv: list[str]) -> int:
    try:
        stores, keys = _parse_args(argv)
        report = _run(stores, keys)
    except UsageError as exc:
        _write_stderr("%s: error: %s\n" % (PROG, exc))
        return 2
    except CoverageError as exc:
        _write_stderr("%s: error: %s\n" % (PROG, exc))
        return 1
    _write_stdout(json.dumps(report, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
