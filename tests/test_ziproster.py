import binascii
import codecs
import json
import os
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch

import ziproster


SCRIPT = Path(ziproster.__file__).resolve()


class ZipRosterTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)

    def cli(self, *args, encoding="utf-8"):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *map(str, args)],
            cwd=self.work,
            capture_output=True,
            encoding=encoding,
            env={**os.environ, "PYTHONIOENCODING": encoding},
        )

    def archive(self, *names):
        path = self.work / "candidate.zip"
        with zipfile.ZipFile(path, "w") as archive:
            for name in names:
                archive.writestr(name, b"")
        return path

    def manifest(self, entries):
        path = self.work / "files.json"
        path.write_text(json.dumps(entries), encoding="utf-8")
        return path

    def test_staging_tree_and_versioned_zip_match(self):
        stage = self.work / "staging"
        (stage / "docs").mkdir(parents=True)
        (stage / "cache").mkdir()
        (stage / "LICENSE").write_bytes(b"text")
        (stage / "docs" / "说明.md").write_bytes(b"text")
        manifest = self.work / "files.json"
        saved = self.cli("snapshot", stage, "-o", manifest)
        self.assertEqual(saved.returncode, 0, saved.stderr)
        self.assertEqual(
            json.loads(manifest.read_text(encoding="utf-8")),
            ["LICENSE", "cache/", "docs/说明.md"],
        )

        archive = self.archive(
            "v2/docs/说明.md", "v2/", "v2/cache/", "v2/LICENSE", "v2/docs/"
        )
        result = self.cli("check", archive, manifest, "--root", "v2", "--json")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            json.loads(result.stdout),
            {
                "status": "match",
                "expected_count": 3,
                "archive_count": 3,
                "unexpected": [],
                "missing": [],
            },
        )

    def test_full_paths_report_siblings_outside_wrapper_and_missing_files(self):
        archive = self.archive("app-2/README", "debug/session.json", "app-2/log.txt")
        result = self.cli(
            "check",
            archive,
            self.manifest(["README", "LICENSE"]),
            "--root",
            "app-2",
            "--json",
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(
            json.loads(result.stdout),
            {
                "status": "different",
                "archive_count": 3,
                "expected_count": 2,
                "unexpected": ["app-2/log.txt", "debug/session.json"],
                "missing": ["app-2/LICENSE"],
            },
        )

    def test_snapshot_strips_only_an_explicit_wrapper(self):
        archive = self.archive("v1/docs/intro", "v1/LICENSE")
        self.assertEqual(
            ziproster.snapshot(archive, ""), ["v1/LICENSE", "v1/docs/intro"]
        )
        self.assertEqual(ziproster.snapshot(archive, "v1/"), ["LICENSE", "docs/intro"])
        result = self.cli(
            "snapshot", self.archive("v1/README", "sibling.txt"), "--root", "v1"
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("sibling.txt", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_dot_prefixed_zip_checks_against_staging_paths(self):
        archive = self.archive("./", "./LICENSE", "./docs/", "./docs/intro", "./cache/")
        manifest = self.manifest(["LICENSE", "cache/", "docs/intro"])
        self.assertEqual(
            ziproster.snapshot(archive, ""), ["LICENSE", "cache/", "docs/intro"]
        )
        result = self.cli("check", archive, manifest, "--json")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        wrapped = self.archive("./", "./v2/", "./v2/LICENSE", "./v2/cache/")
        self.assertEqual(ziproster.snapshot(wrapped, "v2/"), ["LICENSE", "cache/"])
        incomplete = self.archive("./", "./LICENSE", "./cache/")
        result = self.cli("check", incomplete, manifest, "--json")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["missing"], ["docs/intro"])

    def test_dot_prefix_keeps_path_and_duplicate_checks(self):
        for names, message in (
            (("./docs/./intro",), "relative path"),
            (("././LICENSE",), "relative path"),
            (("LICENSE", "./LICENSE"), "duplicate entry"),
            (("docs", "./docs/"), "file and a directory"),
        ):
            with self.subTest(names=names), self.assertRaisesRegex(ValueError, message):
                ziproster.read_zip(self.archive(*names))

    def test_dot_root_marker_is_not_an_empty_release_directory(self):
        archive = self.archive("./")
        self.assertEqual(ziproster.snapshot(archive, ""), [])
        self.assertEqual(
            ziproster.check(archive, self.manifest([]), "v1/")["missing"], ["v1/"]
        )

        marker = zipfile.ZipInfo("./")
        marker.create_system = 3
        marker.external_attr = (stat.S_IFREG | 0o644) << 16
        with self.assertRaisesRegex(ValueError, "directory metadata"):
            ziproster.read_zip(self.archive(marker))
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="Duplicate name")
            duplicate = self.archive("./", "./")
        with self.assertRaisesRegex(ValueError, "duplicate entry"):
            ziproster.read_zip(duplicate)

    def test_repeated_snapshot_preserves_reviewed_file(self):
        archive = self.archive("extra.log")
        manifest = self.manifest(["README"])
        before = manifest.read_bytes()
        result = self.cli("snapshot", archive, "-o", manifest)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(manifest.read_bytes(), before)

    def test_snapshot_output_must_be_outside_source(self):
        stage = self.work / "staging"
        (stage / "docs").mkdir(parents=True)
        output = stage / "docs" / "manifest.json"
        result = self.cli("snapshot", stage, "-o", output)
        self.assertEqual(result.returncode, 2)
        self.assertIn("outside", result.stderr)
        self.assertFalse(output.exists())

    def test_unwrapping_must_produce_a_readable_manifest(self):
        archive = self.archive("bundle/A:notes")
        output = self.work / "manifest.json"
        result = self.cli("snapshot", archive, "--root", "bundle", "-o", output)
        self.assertEqual(result.returncode, 2)
        self.assertIn("A:notes", result.stderr)
        self.assertFalse(output.exists())

    def test_infozip_unicode_name_uses_the_header_checksum(self):
        for header, checksum_name, label, expected in (
            ("resume.txt", b"resume.txt", "résumé.txt", "résumé.txt"),
            ("resume.txt", b"old.txt", "résumé.txt", "resume.txt"),
            ("./resume.txt", b"./resume.txt", "./résumé.txt", "résumé.txt"),
        ):
            with self.subTest(header=header, checksum_name=checksum_name):
                member = zipfile.ZipInfo(header)
                data = (
                    struct.pack("<BI", 1, binascii.crc32(checksum_name))
                    + label.encode()
                )
                member.extra = struct.pack("<HH", 0x7075, len(data)) + data
                archive = self.archive(member)
                self.assertEqual(ziproster.snapshot(archive, ""), [expected])
                report = ziproster.check(archive, self.manifest([expected]), "")
                self.assertEqual(report["status"], "match")

    def test_unicode_path_cannot_change_a_root_marker_into_an_entry(self):
        for header, label in (("./", "directory/"), ("directory/", "./")):
            with self.subTest(header=header, label=label):
                member = zipfile.ZipInfo(header)
                checksum = binascii.crc32(header.encode())
                data = struct.pack("<BI", 1, checksum) + label.encode()
                member.extra = struct.pack("<HH", 0x7075, len(data)) + data
                with self.assertRaisesRegex(ValueError, "root marker"):
                    ziproster.read_zip(self.archive(member))

    def test_duplicate_members_are_input_errors(self):
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="Duplicate name")
            archive = self.archive("LICENSE", "LICENSE")
        result = self.cli("check", archive, self.manifest(["LICENSE"]), "--json")
        self.assertEqual(result.returncode, 2)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "error")
        self.assertIn("duplicate", report["message"])

    def test_invalid_manifests_are_rejected(self):
        for entries in (
            {"files": []},
            [4],
            ["a", "a"],
            ["dir/", "dir/file"],
            ["file", "file/sub"],
            ["a//b"],
            ["./a"],
            ["/"],
            ["C:/folder"],
            ["a\\b"],
            ["line\nfeed"],
        ):
            with self.subTest(entries=entries):
                with self.assertRaises(ValueError):
                    ziproster.read_manifest(self.manifest(entries))

    def test_case_changes_and_empty_directories_are_visible(self):
        result = ziproster.check(
            self.archive("readme", "cache/data", "other/"),
            self.manifest(["README", "cache/"]),
            "",
        )
        self.assertEqual(result["unexpected"], ["cache/data", "other/", "readme"])
        self.assertEqual(result["missing"], ["README", "cache/"])

    def test_empty_release_requires_wrapper_when_requested(self):
        manifest = self.manifest([])
        self.assertEqual(
            ziproster.check(self.archive(), manifest, "")["status"], "match"
        )
        self.assertEqual(
            ziproster.check(self.archive(), manifest, "v1/")["missing"], ["v1/"]
        )
        archive = self.archive("v1/")
        self.assertEqual(ziproster.check(archive, manifest, "v1/")["status"], "match")
        self.assertEqual(ziproster.snapshot(archive, "v1/"), [])

    def test_zip_type_conflicts_report_errors(self):
        for names in (("file", "file/"), ("file", "file/child")):
            with (
                self.subTest(names=names),
                self.assertRaisesRegex(ValueError, "file and a directory"),
            ):
                ziproster.read_zip(self.archive(*names))
        member = zipfile.ZipInfo("link")
        member.create_system = 3
        member.external_attr = (stat.S_IFLNK | 0o777) << 16
        with self.assertRaisesRegex(ValueError, "member type"):
            ziproster.read_zip(self.archive(member))

    def test_zip_directory_marker_must_agree_with_metadata(self):
        member = zipfile.ZipInfo("docs")
        member.create_system = 0
        member.external_attr = 0x10
        with self.assertRaisesRegex(ValueError, "directory metadata"):
            ziproster.read_zip(self.archive(member))

    def test_directory_snapshot_does_not_follow_links(self):
        stage = self.work / "staging"
        stage.mkdir()
        target = self.work / "shared"
        target.mkdir()
        link = stage / "link"
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError as error:
            if os.name != "nt" or getattr(error, "winerror", None) != 1314:
                raise
            # A junction exercises the same check without symlink privileges.
            import _winapi

            _winapi.CreateJunction(str(target), str(link))
        with self.assertRaises(ValueError):
            ziproster.snapshot(stage, "")

    def test_json_reports_unreadable_inputs(self):
        archive = self.archive("说明.txt")
        missing = self.work / "missing.json"
        result = self.cli("check", archive, missing, "--json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["status"], "error")
        damaged = self.work / "invalid.zip"
        damaged.write_bytes(b"not a zip")
        result = self.cli("check", damaged, self.manifest([]), "--json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["status"], "error")

    def test_text_diff_on_an_ascii_terminal(self):
        archive = self.archive("说明.txt")
        result = self.cli("check", archive, self.manifest([]), encoding="ascii")
        self.assertEqual(result.returncode, 1)
        self.assertIn("unexpected", result.stdout)

    def test_one_report_line_per_name(self):
        archive = self.archive("line\u2028break.txt")
        result = self.cli("check", archive, self.manifest([]))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(result.stdout.splitlines()), 2)
        self.assertIn(r"\u2028", result.stdout)

    def test_snapshot_stdout_is_valid_json_and_manifest_accepts_utf8_bom(self):
        result = self.cli("snapshot", self.archive("b", "a"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), ["a", "b"])
        path = self.work / "bom.json"
        path.write_text(result.stdout, encoding="utf-8-sig")
        self.assertEqual(ziproster.read_manifest(path), {"a", "b"})

    def test_check_reads_snapshot_redirected_to_utf16_with_a_bom(self):
        archive = self.archive("说明.txt", "docs/")
        snapshot = self.cli("snapshot", archive)
        self.assertEqual(snapshot.returncode, 0, snapshot.stderr)
        manifest = self.work / "redirected.json"
        text = snapshot.stdout.replace("\n", "\r\n")
        for encoding, bom in (
            ("utf-16-le", codecs.BOM_UTF16_LE),
            ("utf-16-be", codecs.BOM_UTF16_BE),
        ):
            with self.subTest(encoding=encoding):
                manifest.write_bytes(bom + text.encode(encoding))
                checked = self.cli("check", archive, manifest, "--json")
                self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
                self.assertEqual(json.loads(checked.stdout)["archive_count"], 2)

    def test_checks_read_only_the_table_of_contents(self):
        archive = self.archive("program.bin")
        with patch.object(
            zipfile.ZipFile, "open", side_effect=AssertionError("read payload")
        ):
            result = ziproster.check(archive, self.manifest(["program.bin"]), "")
        self.assertEqual(result["status"], "match")


if __name__ == "__main__":
    unittest.main()
