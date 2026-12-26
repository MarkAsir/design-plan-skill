"""Tests for design-plan-convergence/scripts/scan_contracts.py.

All sample data is built inside temporary directories created by these tests.
Nothing depends on BS, AIA, or any installed skill copy, and no test writes
into real business projects or user skill directories.

Expectations below are handwritten; none of them is produced by calling the
production scan functions.
"""

import builtins
import collections
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT_PATH = os.path.join(
    REPO_ROOT, "design-plan-convergence", "scripts", "scan_contracts.py"
)

if not os.path.exists(SCRIPT_PATH):
    raise ImportError(
        "design-plan-convergence/scripts/scan_contracts.py is not implemented "
        "yet; tests must fail until the script exists"
    )

_spec = importlib.util.spec_from_file_location("scan_contracts_under_test", SCRIPT_PATH)
scan_contracts = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(scan_contracts)


# --- handwritten sample and expectations (section 5.1 of the handoff) -------

SAMPLE_FILES = {
    os.path.join("主规格", "甲.md"): ["AUTH-7 登录 AUTH-7", "auth-7"],
    os.path.join("主规格", "子目录", "补充.txt"): ["登录", "a.b axb"],
    os.path.join("补充 规格", "甲.md"): ["无关", "AUTH-7"],
}
SAMPLE_STORE_ARGS = ["--store", "主规格", "--store", "补充 规格"]
SAMPLE_KEY_ARGS = ["--key", "AUTH-7", "--key", "登录", "--key", "AUTH-7", "--key", "缺失"]
DEDUPED_KEYS = ["AUTH-7", "登录", "缺失"]

EXPECTED_STORES = [
    {"id": 1, "path": "主规格", "file_count": 2},
    {"id": 2, "path": "补充 规格", "file_count": 1},
]
EXPECTED_HITS = [
    {"store_id": 1, "path": "子目录/补充.txt", "line": 1, "key": "登录"},
    {"store_id": 1, "path": "甲.md", "line": 1, "key": "AUTH-7"},
    {"store_id": 1, "path": "甲.md", "line": 1, "key": "登录"},
    {"store_id": 2, "path": "甲.md", "line": 2, "key": "AUTH-7"},
]
# Full source lines that must never appear in the JSON output. "登录" is a
# line that also equals a key, so it is checked through its file instead.
SAMPLE_BODY_LINES = ("AUTH-7 登录 AUTH-7", "a.b axb", "无关", "auth-7")


# --- helpers -----------------------------------------------------------------


def _write_tree(root, files_map, encoding="utf-8"):
    for rel, lines in files_map.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding=encoding, newline="") as fh:
            fh.write("".join(line + "\n" for line in lines))


def _make_sample(root):
    _write_tree(root, SAMPLE_FILES)


def _sample_abs_paths(root):
    """All regular files of the sample tree as normalized absolute paths."""
    found = set()
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            found.add(os.path.normcase(os.path.join(dirpath, name)))
    return found


@contextlib.contextmanager
def _chdir(path):
    previous = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(previous)


class _CountingOpen:
    """Delegates to the real open() and counts every open by target path."""

    def __init__(self, counter):
        self.counter = counter
        self._real_open = builtins.open

    def __call__(self, file, *args, **kwargs):
        self.counter[os.path.normcase(os.fspath(file))] += 1
        return self._real_open(file, *args, **kwargs)


class ScanContractsTestCase(unittest.TestCase):
    maxDiff = None
    # Measured CLI output sizes, filled by test_single_read_parity and printed
    # for the delivery report. Never asserted against hardcoded numbers.
    MEASURED = {}

    # --- CLI and in-process runners -----------------------------------------

    def _run_cli(self, args, cwd):
        return subprocess.run(
            [sys.executable, SCRIPT_PATH] + list(args),
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

    def _run_cli_json(self, args, cwd):
        proc = self._run_cli(args, cwd)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, b"")
        stdout_text = proc.stdout.decode("utf-8")
        self.assertTrue(stdout_text.endswith("\n"))
        return json.loads(stdout_text), proc, stdout_text

    def _run_main(self, argv, cwd):
        out, err = io.StringIO(), io.StringIO()
        with _chdir(cwd), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = scan_contracts.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def _assert_incomplete(self, code, out, err):
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertNotEqual(err.strip(), "")

    def _create_link(self, target, link):
        if sys.platform == "win32":
            import _winapi

            _winapi.CreateJunction(target, link)
        else:
            os.symlink(target, link)

    # --- section 5.1 ---------------------------------------------------------

    def test_batch_exact_hits(self):
        with tempfile.TemporaryDirectory() as root:
            _make_sample(root)
            payload, proc, stdout_text = self._run_cli_json(
                SAMPLE_STORE_ARGS + SAMPLE_KEY_ARGS, root
            )
            self.assertEqual(payload["stores"], EXPECTED_STORES)
            self.assertEqual(payload["file_count"], 3)
            self.assertEqual(payload["key_count"], 3)
            self.assertEqual(payload["hits"], EXPECTED_HITS)
            self.assertEqual(payload["unmatched_keys"], ["缺失"])
            self.assertEqual(proc.stderr, b"")
            self.assertTrue(stdout_text.endswith("\n"))
            for body_line in SAMPLE_BODY_LINES:
                self.assertNotIn(body_line, stdout_text)
            # Same input and content must reproduce byte-identical output.
            repeat = self._run_cli(SAMPLE_STORE_ARGS + SAMPLE_KEY_ARGS, root)
            self.assertEqual(repeat.returncode, 0)
            self.assertEqual(repeat.stdout, proc.stdout)

    def test_literal_keys_and_encoding(self):
        files = {
            "bom.txt": "登录\r\nauth-7\r\n",  # written with a UTF-8 BOM below
            "dash.md": ["-x ok"],
            "contain.txt": ["a.b axb", "axb"],
            "space.txt": ["a b  ab"],
        }
        with tempfile.TemporaryDirectory() as root:
            for rel, lines in files.items():
                path = os.path.join(root, rel)
                if rel == "bom.txt":
                    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
                        fh.write("登录\r\nauth-7\r\n")
                else:
                    _write_tree(root, {rel: lines})
            args = [
                "--store",
                ".",
                "--key",
                "AUTH-7",
                "--key",
                "登录",
                "--key=-x",
                "--key",
                "a.b",
                "--key",
                "axb",
                "--key",
                "a.",
                "--key",
                "a b",
            ]
            payload, _proc, _text = self._run_cli_json(args, root)
            self.assertEqual(payload["file_count"], 4)
            self.assertEqual(payload["key_count"], 7)
            self.assertEqual(payload["unmatched_keys"], ["AUTH-7"])
            self.assertEqual(
                payload["hits"],
                [
                    {"store_id": 1, "path": "bom.txt", "line": 1, "key": "登录"},
                    {"store_id": 1, "path": "contain.txt", "line": 1, "key": "a."},
                    {"store_id": 1, "path": "contain.txt", "line": 1, "key": "a.b"},
                    {"store_id": 1, "path": "contain.txt", "line": 1, "key": "axb"},
                    {"store_id": 1, "path": "contain.txt", "line": 2, "key": "axb"},
                    {"store_id": 1, "path": "dash.md", "line": 1, "key": "-x"},
                    {"store_id": 1, "path": "space.txt", "line": 1, "key": "a b"},
                ],
            )

    def test_store_coverage(self):
        with tempfile.TemporaryDirectory() as root:
            _make_sample(root)
            hidden = os.path.join(root, "主规格", ".hidden.md")
            with open(hidden, "w", encoding="utf-8") as fh:
                fh.write("AUTH-7 hidden\n")
            # Equivalent spellings of the same directory deduplicate to one
            # store; the recorded path is the first spelling passed.
            args = [
                "--store",
                "主规格",
                "--store",
                "主规格/",
                "--store",
                os.path.join(".", "主规格"),
                "--store",
                "补充 规格",
                "--key",
                "AUTH-7",
            ]
            payload, _proc, _text = self._run_cli_json(args, root)
            self.assertEqual(
                payload["stores"],
                [
                    {"id": 1, "path": "主规格", "file_count": 3},
                    {"id": 2, "path": "补充 规格", "file_count": 1},
                ],
            )
            self.assertEqual(
                payload["hits"],
                [
                    {"store_id": 1, "path": ".hidden.md", "line": 1, "key": "AUTH-7"},
                    {"store_id": 1, "path": "甲.md", "line": 1, "key": "AUTH-7"},
                    {"store_id": 2, "path": "甲.md", "line": 2, "key": "AUTH-7"},
                ],
            )
            # Unknown keys only: success, empty hits, every key unmatched.
            # The tree now holds 4 files (3 sample files plus the hidden one).
            payload, _proc, _text = self._run_cli_json(
                SAMPLE_STORE_ARGS + ["--key", "不存在"], root
            )
            self.assertEqual(payload["hits"], [])
            self.assertEqual(payload["unmatched_keys"], ["不存在"])
            self.assertEqual(payload["file_count"], 4)
            self.assertEqual(payload["key_count"], 1)

    def test_invalid_arguments(self):
        with tempfile.TemporaryDirectory() as root:
            _make_sample(root)
            cases = [
                ["--key", "AUTH-7"],
                ["--store", "主规格"],
                ["--store", "主规格", "--key", ""],
                ["--store", "主规格", "--key", "   "],
                ["--store", "主规格", "--key", "A\nB"],
                ["--store", "主规格", "--store", "主规格/子目录", "--key", "AUTH-7"],
            ]
            for args in cases:
                with self.subTest(args=args):
                    proc = self._run_cli(args, root)
                    self.assertEqual(proc.returncode, 2)
                    self.assertEqual(proc.stdout, b"")
                    self.assertNotEqual(proc.stderr.strip(), b"")

    def test_incomplete_scan(self):
        # Real-filesystem failure cases through the CLI.
        with tempfile.TemporaryDirectory() as root:
            _make_sample(root)
            proc = self._run_cli(["--store", "不存在", "--key", "AUTH-7"], root)
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(proc.stdout, b"")
            self.assertNotEqual(proc.stderr.strip(), b"")

        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "empty"))
            proc = self._run_cli(["--store", "empty", "--key", "AUTH-7"], root)
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(proc.stdout, b"")

        with tempfile.TemporaryDirectory() as root:
            _make_sample(root)
            proc = self._run_cli(
                ["--store", os.path.join("主规格", "甲.md"), "--key", "AUTH-7"], root
            )
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(proc.stdout, b"")

        with tempfile.TemporaryDirectory() as root:
            _make_sample(root)
            with open(
                os.path.join(root, "主规格", "bad_bin.txt"), "wb"
            ) as fh:
                fh.write(b"\xff\xfe\xff\n")
            # 甲.md already produced hits, but no partial result may ship.
            proc = self._run_cli(SAMPLE_STORE_ARGS + ["--key", "AUTH-7"], root)
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(proc.stdout, b"")
            self.assertNotEqual(proc.stderr.strip(), b"")

        with tempfile.TemporaryDirectory() as root:
            _make_sample(root)
            # NOTE: on Windows "nul.txt" is a reserved device alias, so the
            # content-bearing file must not be named after a device.
            with open(os.path.join(root, "主规格", "embedded_nul.txt"), "wb") as fh:
                fh.write(b"A\x00B\n")
            proc = self._run_cli(SAMPLE_STORE_ARGS + ["--key", "AUTH-7"], root)
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(proc.stdout, b"")

        with tempfile.TemporaryDirectory() as root:
            _make_sample(root)
            linked = os.path.join(root, "linked")
            os.makedirs(linked)
            with open(os.path.join(linked, "inner.txt"), "w", encoding="utf-8") as fh:
                fh.write("AUTH-7\n")
            self._create_link(linked, os.path.join(root, "主规格", "jn"))
            proc = self._run_cli(SAMPLE_STORE_ARGS + ["--key", "AUTH-7"], root)
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(proc.stdout, b"")

        # Injected traversal, read, and special-file failures, in-process.
        with tempfile.TemporaryDirectory() as root:
            _make_sample(root)
            with mock.patch.object(
                scan_contracts.os, "walk", side_effect=OSError("injected traversal error")
            ):
                code, out, err = self._run_main(
                    SAMPLE_STORE_ARGS + ["--key", "AUTH-7"], root
                )
            self._assert_incomplete(code, out, err)

        with tempfile.TemporaryDirectory() as root:
            _write_tree(root, {"one.md": ["AUTH-7"], "two.md": ["AUTH-7"]})
            real_open = builtins.open

            def failing_open(file, *args, **kwargs):
                if os.fspath(file).endswith("two.md"):
                    raise PermissionError(13, "injected read failure", os.fspath(file))
                return real_open(file, *args, **kwargs)

            with mock.patch("builtins.open", failing_open):
                code, out, err = self._run_main(["--store", ".", "--key", "AUTH-7"], root)
            self._assert_incomplete(code, out, err)

        with tempfile.TemporaryDirectory() as root:
            _write_tree(root, {"one.md": ["AUTH-7"], "two.md": ["AUTH-7"]})
            real_isfile = os.path.isfile

            def fake_isfile(path):
                if os.fspath(path).endswith("two.md"):
                    return False
                return real_isfile(path)

            with mock.patch.object(os.path, "isfile", fake_isfile):
                code, out, err = self._run_main(["--store", ".", "--key", "AUTH-7"], root)
            self._assert_incomplete(code, out, err)

    def test_store_root_link_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            _make_sample(root)
            linked = os.path.join(root, "linked_root")
            os.makedirs(linked)
            with open(os.path.join(linked, "inner.txt"), "w", encoding="utf-8") as fh:
                fh.write("AUTH-7\n")
            self._create_link(linked, os.path.join(root, "linked_root_jn"))
            # The link/junction itself is passed directly as the second store.
            # The first store already produced hits, so no partial result may
            # ship when the link root is refused.
            proc = self._run_cli(
                SAMPLE_STORE_ARGS + ["--store", "linked_root_jn", "--key", "AUTH-7"],
                root,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(proc.stdout, b"")
            self.assertNotEqual(proc.stderr.strip(), b"")

    def test_filesystem_root_overlap_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            _make_sample(root)
            drive, _rest = os.path.splitdrive(root)
            fs_root = drive + os.sep if drive else os.sep
            walk_calls = []

            def counting_walk(*args, **kwargs):
                walk_calls.append(args)
                return iter(())

            # The filesystem root contains every other store. Both argument
            # orders must fail argument validation before any traversal; the
            # walk guard proves the root itself is never enumerated.
            for stores in ([fs_root, "主规格"], ["主规格", fs_root]):
                args = ["--store", stores[0], "--store", stores[1], "--key", "AUTH-7"]
                with self.subTest(stores=stores):
                    with mock.patch.object(
                        scan_contracts.os, "walk", side_effect=counting_walk
                    ):
                        code, out, err = self._run_main(args, root)
                    self.assertEqual(code, 2)
                    self.assertEqual(out, "")
                    self.assertNotEqual(err.strip(), "")
                    self.assertEqual(walk_calls, [])
                    walk_calls.clear()

    def test_sibling_prefix_stores_do_not_overlap(self):
        with tempfile.TemporaryDirectory() as root:
            _make_sample(root)
            _write_tree(root, {os.path.join("主规格2", "乙.txt"): ["AUTH-7"]})
            payload, _proc, _text = self._run_cli_json(
                ["--store", "主规格", "--store", "主规格2", "--key", "AUTH-7"], root
            )
            self.assertEqual(len(payload["stores"]), 2)
            self.assertEqual(payload["file_count"], 3)

    # --- section 5.2 ---------------------------------------------------------

    def _independent_per_key_scan(self, root, stores, keys, counter):
        """Test-owned comparator: each key reads every known file once."""
        files = []
        for store_id, store in enumerate(stores, 1):
            store_dir = os.path.join(root, store)
            for dirpath, _dirnames, filenames in os.walk(store_dir):
                for name in sorted(filenames):
                    abs_path = os.path.join(dirpath, name)
                    rel = os.path.relpath(abs_path, store_dir).replace(os.sep, "/")
                    files.append((store_id, rel, abs_path))
        real_open = builtins.open
        hits = []
        for key in keys:
            for store_id, rel, abs_path in files:
                counter[os.path.normcase(abs_path)] += 1
                with real_open(abs_path, "r", encoding="utf-8-sig") as fh:
                    text = fh.read()
                for line_number, line in enumerate(text.split("\n"), 1):
                    if key in line:
                        hits.append(
                            {
                                "store_id": store_id,
                                "path": rel,
                                "line": line_number,
                                "key": key,
                            }
                        )
        return hits

    @staticmethod
    def _sorted_hits(hits):
        return sorted(hits, key=lambda h: (h["store_id"], h["path"], h["line"], h["key"]))

    def test_single_read_parity(self):
        with tempfile.TemporaryDirectory() as root:
            _make_sample(root)

            # Comparator side: 3 deduped keys x 3 files = 9 reads.
            comparator_counter = collections.Counter()
            comparator_hits = self._independent_per_key_scan(
                root, ["主规格", "补充 规格"], DEDUPED_KEYS, comparator_counter
            )
            self.assertEqual(self._sorted_hits(comparator_hits), EXPECTED_HITS)
            self.assertEqual(sum(comparator_counter.values()), 9)
            for path, count in comparator_counter.items():
                self.assertEqual(count, 3, path)

            # Batch side: one production pass, 3 reads, every file exactly once.
            batch_counter = collections.Counter()
            with _chdir(root), mock.patch(
                "builtins.open", _CountingOpen(batch_counter)
            ):
                code, out, err = self._run_main(
                    SAMPLE_STORE_ARGS + SAMPLE_KEY_ARGS, root
                )
            self.assertEqual(code, 0, err)
            self.assertEqual(err, "")
            payload = json.loads(out)
            self.assertEqual(payload["hits"], EXPECTED_HITS)
            self.assertEqual(set(batch_counter), _sample_abs_paths(root))
            self.assertEqual(sum(batch_counter.values()), 3)
            for path, count in batch_counter.items():
                self.assertEqual(count, 1, path)

            # Command-overhead comparison on the fixed sample only. Measured
            # values are reported, never asserted against hardcoded numbers,
            # and never extrapolated to loop time or token savings.
            per_key_bytes = 0
            for key in DEDUPED_KEYS:
                proc = self._run_cli(
                    ["--store", "主规格", "--store", "补充 规格", "--key", key], root
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                per_key_bytes += len(proc.stdout)
            batch_proc = self._run_cli(SAMPLE_STORE_ARGS + SAMPLE_KEY_ARGS, root)
            batch_bytes = len(batch_proc.stdout)
            self.assertGreater(per_key_bytes, 0)
            self.assertGreater(batch_bytes, 0)
            batch_text = batch_proc.stdout.decode("utf-8")
            for body_line in SAMPLE_BODY_LINES:
                self.assertNotIn(body_line, batch_text)
            type(self).MEASURED = {
                "per_key_cli_bytes": per_key_bytes,
                "batch_cli_bytes": batch_bytes,
            }
            print(
                "scan-parity: 3 per-key CLI runs stdout total = %d bytes; "
                "1 batch CLI run stdout = %d bytes"
                % (per_key_bytes, batch_bytes)
            )


if __name__ == "__main__":
    unittest.main()
