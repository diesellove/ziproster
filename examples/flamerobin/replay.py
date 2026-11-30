"""Replay the FlameRobin Windows x64 portable ZIP case with ZipRoster 0.1.3."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from http.client import HTTPException
from pathlib import Path
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile


HERE = Path(__file__).resolve().parent


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    path.write_bytes((json.dumps(data, indent=2) + "\n").encode("utf-8"))


def get_asset(asset, downloads, offline):
    url = asset["url"]
    target = downloads / url.rsplit("/", 1)[1]
    if not target.is_file():
        if offline:
            raise ValueError(f"Missing offline input: {target}")
        print(f"Downloading {target.name}", flush=True)
        with tempfile.TemporaryDirectory(dir=downloads) as directory:
            staged = Path(directory) / target.name
            for attempt in range(1, 4):
                try:
                    with urlopen(url, timeout=45) as response, staged.open("wb") as output:
                        shutil.copyfileobj(response, output)
                    break
                except (OSError, HTTPException) as error:
                    if attempt == 3:
                        raise OSError(f"Could not download {target.name}. See {url}") from error
                    print(f"Retrying {target.name} (attempt {attempt + 1}/3)", flush=True)
                    time.sleep(attempt)
            if hashlib.sha256(staged.read_bytes()).hexdigest() != asset["sha256"]:
                raise ValueError(f"SHA-256 mismatch for {target.name}. See {url}")
            staged.replace(target)
    elif hashlib.sha256(target.read_bytes()).hexdigest() != asset["sha256"]:
        raise ValueError(f"SHA-256 mismatch for cached input: {target}")
    return target


def index(archive, root):
    prefix = root + "/"
    entries = {}
    for entry in archive.infolist():
        if not entry.filename.startswith(prefix):
            raise ValueError(f"Entry outside {prefix}: {entry.filename}")
        name = entry.filename[len(prefix):]
        if name:
            if name in entries:
                raise ValueError(f"Duplicate ZIP entry: {entry.filename}")
            entries[name] = entry
    # An explicit directory only counts as a manifest entry when it is empty.
    return {
        name: info for name, info in entries.items()
        if not info.is_dir() or not any(other != name and other.startswith(name) for other in entries)
    }


def check(command, package, manifest, root, actual):
    tested = subprocess.run(
        command + ["check", str(package), str(manifest), "--root", root, "--json"],
        capture_output=True, text=True, encoding="utf-8",
    )
    if tested.returncode not in (0, 1):
        raise ValueError(f"ZipRoster could not check {package.name}: {tested.stdout} {tested.stderr}")
    report = {"exit_code": tested.returncode, **json.loads(tested.stdout)}
    expected = set(read_json(manifest))
    prefix = root + "/"
    if (report["expected_count"] != len(expected)
            or report["archive_count"] != len(actual)
            or report["unexpected"] != sorted(prefix + n for n in actual - expected)
            or report["missing"] != sorted(prefix + n for n in expected - actual)
            or report["exit_code"] != int(actual != expected)):
        raise ValueError(f"ZipRoster disagrees with the ZIP inventory for {package.name}")
    return report


def replay(command, previous, candidate, omitted, work, results):
    baseline = results / "baseline-26.11.9.json"
    output = subprocess.check_output(command + ["snapshot", str(previous), "--root", previous.stem])
    write_json(baseline, json.loads(output))
    simulated = work / "simulated-without-engine13.zip"

    with ZipFile(previous) as first, ZipFile(candidate) as second:
        old = index(first, previous.stem)
        new = index(second, candidate.stem)
        if set(old) != set(read_json(baseline)):
            raise ValueError("Snapshot differs from the previous ZIP inventory")
        official = check(command, candidate, baseline, candidate.stem, set(new))
        common = sorted(name for name in old.keys() & new.keys() if not name.endswith("/"))
        changed = [name for name in common
                   if hashlib.sha256(first.read(old[name])).digest()
                   != hashlib.sha256(second.read(new[name])).digest()]
        if omitted not in new:
            raise ValueError(f"Official candidate does not contain {omitted}")
        with ZipFile(simulated, "x") as fixture:
            for entry in second.infolist():
                if entry.filename != f"{candidate.stem}/{omitted}":
                    fixture.writestr(copy(entry), second.read(entry))

    with ZipFile(simulated) as altered:
        missing_one = check(command, simulated, baseline, candidate.stem,
                            set(index(altered, candidate.stem)))
    if missing_one["missing"] != [f"{candidate.stem}/{omitted}"] or missing_one["unexpected"]:
        raise ValueError("The local fixture must differ by exactly the omitted path")
    return {
        "official_comparison": official,
        "independent_path_check": "matched ZipRoster output",
        "same_path_file_count": len(common),
        "same_path_changed_content_count": len(changed),
        "same_path_changed_contents": changed,
        "embedded_firebird_paths_found": sorted(
            name for name in new
            if name in {"firebird.msg", "plugins/chacha.dll", "plugins/default_profiler.dll", omitted}
            or name.startswith("tzdata/")
        ),
        "simulated_omission": {"note": "local ZIP copy with one entry deliberately removed", **missing_one},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work_dir", type=Path, help="directory for downloads and results")
    parser.add_argument("--offline", action="store_true", help="use only cached ZIPs")
    args = parser.parse_args()
    downloads = args.work_dir / "downloads"
    results = args.work_dir / "results"
    downloads.mkdir(parents=True, exist_ok=True)
    results.mkdir(parents=True, exist_ok=True)
    inputs = read_json(HERE / "inputs.json")
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(get_asset, inputs[key], downloads, args.offline)
                   for key in ("tool", "previous", "candidate")]
        release, previous, candidate = (future.result() for future in futures)
    with tempfile.TemporaryDirectory(dir=args.work_dir) as directory:
        work = Path(directory)
        script = work / "ziproster.py"
        with ZipFile(release) as bundle:
            script.write_bytes(bundle.read("ziproster-0.1.3/ziproster.py"))
        command = [sys.executable, "-I", "-S", str(script)]
        if subprocess.check_output(command + ["--version"], text=True).strip() != "ziproster 0.1.3":
            raise ValueError("Expected ZipRoster 0.1.3")
        observed = replay(command, previous, candidate, inputs["omit_in_local_copy"], work, results)
    report = results / "comparisons.json"
    write_json(report, observed)
    if observed != read_json(HERE / "recorded-results.json"):
        raise ValueError(f"Results differ from the published record. See {report}")
    print(f"Official ZIP, content hashes and simulated omission match the record. See {report}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, BadZipFile, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
