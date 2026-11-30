"""Compare the names in a release ZIP with a reviewed file manifest."""

from __future__ import annotations

import argparse
import binascii
import codecs
import json
import os
import re
import stat
import struct
import sys
import zipfile
from pathlib import Path
from typing import Iterable, Iterator, Optional, Sequence

__version__ = "0.1.3"


def validate_name(name: str) -> None:
    """Require unambiguous relative paths without silently rewriting names."""
    if not isinstance(name, str):
        raise ValueError("each manifest entry must be a string")
    parts = name.removesuffix("/").split("/")
    if (
        any(part in ("", ".", "..") for part in parts)
        or "\\" in name
        or re.match(r"^[A-Za-z]:", name)
        or any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in name)
    ):
        raise ValueError(
            f"expected a relative path with '/' separators, got {ascii(name)}"
        )
    name.encode("utf-8")  # Reject unpaired surrogates before writing an inventory.


def leaves(names: Iterable[str], *, manifest: bool = False) -> set[str]:
    """Keep files and empty directories, inferring their parents from the paths."""
    files: set[str] = set()
    directories: set[str] = set()
    parents: set[str] = set()
    for name in names:
        validate_name(name)
        path = name.removesuffix("/")
        seen = directories if name.endswith("/") else files
        if path in seen:
            raise ValueError(f"duplicate entry {ascii(name)}")
        seen.add(path)
        while "/" in path:
            path = path.rsplit("/", 1)[0]
            if path in parents:
                break
            parents.add(path)

    conflicts = files & (directories | parents)
    if conflicts:
        raise ValueError(
            f"path is both a file and a directory: {ascii(min(conflicts))}"
        )
    if manifest and directories & parents:
        path = min(directories & parents) + "/"
        raise ValueError(
            f"{ascii(path)} denotes an empty directory but has listed children"
        )
    return files | {path + "/" for path in directories - parents}


def directory_names(root: Path) -> Iterator[str]:
    pending = [(root, "")]
    while pending:
        directory, prefix = pending.pop()
        with os.scandir(directory) as children:
            for child in children:
                name = prefix + child.name
                attributes = child.stat(follow_symlinks=False)
                if (
                    getattr(attributes, "st_file_attributes", 0)
                    & stat.FILE_ATTRIBUTE_REPARSE_POINT
                ):
                    raise ValueError(f"unsupported reparse point {ascii(name)}")
                if stat.S_ISDIR(attributes.st_mode):
                    yield name + "/"
                    pending.append((Path(child.path), name + "/"))
                elif stat.S_ISREG(attributes.st_mode):
                    yield name
                else:
                    raise ValueError(
                        f"expected a regular file or directory at {ascii(name)}"
                    )


def member_name(member: zipfile.ZipInfo) -> str:
    # orig_filename preserves the header spelling, including separators on Windows.
    original = member.orig_filename
    name = original
    offset = 0
    while offset + 4 <= len(member.extra):
        field_id, size = struct.unpack_from("<HH", member.extra, offset)
        start = offset + 4
        offset = start + size
        if offset > len(member.extra):
            raise zipfile.BadZipFile("truncated ZIP extra field")
        if field_id != 0x7075:
            continue
        # Info-ZIP Unicode Path (APPNOTE 4.6.9). Python 3.9 ignores this field.
        if size < 5:
            raise zipfile.BadZipFile("truncated Unicode Path field")
        version, checksum = struct.unpack_from("<BI", member.extra, start)
        encoding = "utf-8" if member.flag_bits & 0x0800 else "cp437"
        if version == 1 and checksum == binascii.crc32(original.encode(encoding)):
            label = member.extra[start + 5 : offset].decode("utf-8")
            if label:
                name = label
    if name != original:
        if original == "./" or name == "./":
            raise ValueError(f"conflicting ZIP root marker at {ascii(original)}")
        validate_name(original.removeprefix("./"))
        if original.endswith("/") != name.endswith("/"):
            raise ValueError(f"conflicting ZIP directory names at {ascii(original)}")
    return name


def zip_names(archive: zipfile.ZipFile) -> Iterator[str]:
    seen_root_marker = False
    for member in archive.infolist():
        name = member_name(member)
        mode = (
            stat.S_IFMT(member.external_attr >> 16) if member.create_system == 3 else 0
        )
        if mode not in (0, stat.S_IFREG, stat.S_IFDIR):
            raise ValueError(f"unsupported ZIP member type at {ascii(name)}")
        if (
            member.create_system == 0
            and member.external_attr & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError(f"unsupported ZIP reparse point at {ascii(name)}")
        marked_directory = mode == stat.S_IFDIR or bool(
            member.external_attr & stat.FILE_ATTRIBUTE_DIRECTORY
        )
        has_slash = name.endswith("/")
        if (marked_directory and not has_slash) or (mode == stat.S_IFREG and has_slash):
            raise ValueError(f"inconsistent ZIP directory metadata at {ascii(name)}")
        # A ZIP built with tar -C staging . can contain a root marker and ./ paths.
        if name == "./":
            if seen_root_marker:
                raise ValueError("duplicate entry './'")
            seen_root_marker = True
        else:
            yield name.removeprefix("./")


def read_zip(path: Path) -> set[str]:
    with zipfile.ZipFile(path) as archive:
        return leaves(zip_names(archive))


def read_manifest(path: Path) -> set[str]:
    data = path.read_bytes()
    # Windows PowerShell 5.1 writes UTF-16LE with a BOM when redirecting stdout.
    encoding = "utf-8-sig"
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        encoding = "utf-16"
    try:
        entries = json.loads(data.decode(encoding))
    except RecursionError as error:
        raise ValueError(
            "expected a flat JSON array of paths in the manifest"
        ) from error
    if not isinstance(entries, list):
        raise ValueError("expected a JSON array of relative paths in the manifest")
    return leaves(entries, manifest=True)


def wrapper_prefix(root: Optional[str]) -> str:
    if root is None:
        return ""
    validate_name(root)
    if "/" in root:
        raise ValueError("--root takes one top-level directory name without a slash")
    return root + "/"


def snapshot(source: Path, prefix: str) -> list[str]:
    entries = leaves(directory_names(source)) if source.is_dir() else read_zip(source)
    if not prefix:
        return sorted(entries)
    if not entries:
        raise ValueError(f"empty source has no root {ascii(prefix)}")
    relative = []
    for path in sorted(entries):
        if not path.startswith(prefix):
            raise ValueError(
                f"entry outside requested root {ascii(prefix)}: {ascii(path)}"
            )
        if path != prefix:
            name = path[len(prefix) :]
            validate_name(name)
            relative.append(name)
    return relative


def save_snapshot(path: Path, entries: list[str]) -> None:
    data = json.dumps(entries, ensure_ascii=False, indent=2) + "\n"
    stream = path.open("x", encoding="utf-8", newline="\n")
    try:
        with stream:
            stream.write(data)
    except OSError:
        path.unlink(missing_ok=True)
        raise


def check(archive: Path, manifest: Path, prefix: str) -> dict:
    expected = {prefix + path for path in read_manifest(manifest)}
    if prefix and not expected:
        expected.add(prefix)  # An empty wrapped release must still carry the wrapper.
    actual = read_zip(archive)
    return {
        "status": "match" if actual == expected else "different",
        "expected_count": len(expected),
        "archive_count": len(actual),
        "unexpected": sorted(actual - expected),
        "missing": sorted(expected - actual),
    }


def console_name(name: str) -> str:
    quoted = json.dumps(name, ensure_ascii=not name.isprintable())
    encoding = sys.stdout.encoding or "utf-8"
    return quoted.encode(encoding, "backslashreplace").decode(encoding)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="ziproster", description=__doc__)
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    inventory = commands.add_parser(
        "snapshot", help="list the contents of a staging directory or ZIP"
    )
    inventory.add_argument("source", type=Path)
    inventory.add_argument(
        "-o", "--output", type=Path, help="create a new UTF-8 manifest file"
    )
    compare = commands.add_parser(
        "check", help="compare a release ZIP with a reviewed manifest"
    )
    compare.add_argument("archive", type=Path)
    compare.add_argument("manifest", type=Path)
    compare.add_argument(
        "--json", action="store_true", help="print a machine-readable result"
    )
    for command in (inventory, compare):
        command.add_argument(
            "--root", metavar="DIR", help="the exact outer directory in this release"
        )
    args = parser.parse_args(argv)

    try:
        prefix = wrapper_prefix(args.root)
        if args.command == "snapshot":
            if args.output and args.output.resolve().is_relative_to(
                args.source.resolve()
            ):
                raise ValueError("write the manifest outside the snapshot source")
            entries = snapshot(args.source, prefix)
            if args.output is None:
                print(json.dumps(entries, indent=2))
            else:
                save_snapshot(args.output, entries)
            return 0

        report = check(args.archive, args.manifest, prefix)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(
                f"{report['status'].upper()}  {report['archive_count']} in ZIP, "
                f"{report['expected_count']} expected"
            )
            for key in ("unexpected", "missing"):
                for name in report[key]:
                    print(f"  {key}  {console_name(name)}")
        return 0 if report["status"] == "match" else 1
    except (OSError, ValueError, NotImplementedError, zipfile.BadZipFile) as error:
        if args.command == "check" and args.json:
            print(json.dumps({"status": "error", "message": str(error)}))
        else:
            print(f"ziproster: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
