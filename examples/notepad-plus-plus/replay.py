"""Replay the four Notepad++ portable ZIPs with the published ZipRoster 0.1.1."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile


HERE = Path(__file__).resolve().parent
SETTINGS = ("config.xml", "contextMenu.xml", "shortcuts.xml")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    with tempfile.TemporaryDirectory(dir=path.parent) as directory:
        staged = Path(directory) / path.name
        staged.write_bytes((json.dumps(data, indent=2) + "\n").encode("utf-8"))
        staged.replace(path)


def download(url, path):
    for attempt in range(1, 4):
        try:
            with urlopen(url, timeout=45) as response, path.open("wb") as output:
                shutil.copyfileobj(response, output)
            return
        except (OSError, HTTPException) as error:
            if isinstance(error, HTTPError) and 400 <= error.code < 500 and error.code not in (408, 429):
                raise
            if attempt == 3:
                raise OSError(f"Could not download {path.name}. Try again or use --offline.") from error
            print(f"Download interrupted, retrying {path.name} (attempt {attempt + 1}/3)", flush=True)
            time.sleep(attempt)


def get_asset(asset, downloads, offline):
    url = asset["url"]
    destination = downloads / url.rsplit("/", 1)[1]
    with tempfile.TemporaryDirectory(dir=downloads) as directory:
        source = destination
        if not source.is_file():
            if offline:
                raise ValueError(f"Missing offline input: {destination}")
            print(f"Downloading {destination.name}", flush=True)
            source = Path(directory) / destination.name
            download(url, source)
        if hashlib.sha256(source.read_bytes()).hexdigest() != asset["sha256"]:
            raise ValueError(f"SHA-256 mismatch for {destination.name}. Source: {url}")
        if source != destination:
            source.replace(destination)
    return destination


def apply_edits(entries, changes):
    entries = set(entries)
    for change in changes:
        added = set(change.get("add", []))
        removed = set(change.get("remove", []))
        if not removed <= entries or added & entries:
            raise ValueError(f"Edit does not apply to the prior manifest: {change}")
        entries = (entries - removed) | added
    return sorted(entries)


def zip_entries(package):
    with ZipFile(package) as archive:
        names = set(archive.namelist())
    # Explicit directory entries only count when they are empty.
    files = {name for name in names if not name.endswith("/")}
    directories = names - files
    empty = {d for d in directories if not any(name != d and name.startswith(d) for name in names)}
    return files | empty


def overlay_settings(package):
    marker = b"<NotepadPlus><!-- local test settings --></NotepadPlus>"
    replaced = []
    preserved = []
    with tempfile.TemporaryDirectory() as directory, ZipFile(package) as archive:
        for name in SETTINGS:
            target = Path(directory) / name
            target.write_bytes(marker)
            if name in archive.namelist():
                target.write_bytes(archive.read(name))
            if target.read_bytes() == marker:
                preserved.append(name)
            else:
                replaced.append(name)
    return {"replaced": replaced, "preserved": preserved}


def check(command, package, manifest, actual):
    run = subprocess.run(command + ["check", str(package), str(manifest), "--json"],
                         capture_output=True, text=True, encoding="utf-8")
    if run.returncode not in (0, 1):
        raise ValueError(f"ZipRoster could not check {package.name}: {run.stdout} {run.stderr}")
    report = json.loads(run.stdout)
    expected = set(read_json(manifest))
    if (set(report["unexpected"]) != actual - expected
            or set(report["missing"]) != expected - actual
            or report["archive_count"] != len(actual)
            or report["expected_count"] != len(expected)
            or run.returncode != int(actual != expected)):
        raise ValueError(f"ZipRoster disagrees with the ZIP directory for {package.name}")
    return {"exit_code": run.returncode, **report}


def replay(command, packages, inputs, results):
    def manifest(name, entries):
        path = results / f"{name}.json"
        write_json(path, entries)
        return path

    def snapshot(version):
        output = subprocess.check_output(command + ["snapshot", str(packages[version])])
        return manifest(f"baseline-{version}", json.loads(output))

    march = snapshot("8.9.2")
    november = snapshot("8.9.9")
    expected = apply_edits(read_json(march), [inputs["march_plan"]])
    announced = manifest("expected-8.9.3", expected)
    entries = {v: zip_entries(package) for v, package in packages.items()}
    runs = {}

    def compare(name, version, baseline):
        report = check(command, packages[version], baseline, entries[version])
        runs[name] = {"manifest": baseline.name, "candidate": version, **report}
        print(f"{name}: exit {report['exit_code']}, "
              f"{len(report['unexpected'])} unexpected, {len(report['missing'])} missing")

    compare("march_unedited_baseline", "8.9.3", march)
    compare("march_policy_on_earlier_release", "8.9.2", announced)
    compare("march_policy_on_new_release", "8.9.3", announced)
    compare("november_patch", "8.9.9.1", november)

    # These edits were traced to separate upstream commits after the initial comparisons.
    reviewed = inputs["reviewed_edits"]
    compare("march_after_review", "8.9.3",
            manifest("reviewed-8.9.3", apply_edits(expected, reviewed["8.9.3"])))
    compare("november_after_review", "8.9.9.1",
            manifest("reviewed-8.9.9.1", apply_edits(read_json(november), reviewed["8.9.9.1"])))

    tracked = set(SETTINGS) | set(inputs["march_plan"]["add"])
    return {
        "runs": runs,
        "observed_config_entries": {v: sorted(tracked & names) for v, names in entries.items()},
        "disposable_xml_overlay": {v: overlay_settings(packages[v]) for v in ("8.9.2", "8.9.3")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work_dir", type=Path, help="directory for downloads and generated results")
    parser.add_argument("--offline", action="store_true", help="use only cached ZIPs")
    args = parser.parse_args()
    downloads = args.work_dir / "downloads"
    results = args.work_dir / "results"
    downloads.mkdir(parents=True, exist_ok=True)
    results.mkdir(parents=True, exist_ok=True)
    inputs = read_json(HERE / "inputs.json")
    verifier = get_asset(inputs["ziproster"], downloads, args.offline)
    packages = {v: get_asset(asset, downloads, args.offline) for v, asset in inputs["packages"].items()}
    with tempfile.TemporaryDirectory() as directory:
        script = Path(directory) / "ziproster.py"
        with ZipFile(verifier) as archive:
            script.write_bytes(archive.read("ziproster-0.1.1/ziproster.py"))
        command = [sys.executable, "-I", "-S", str(script)]
        observed = replay(command, packages, inputs, results)

    report = results / "comparisons.json"
    write_json(report, observed)
    if observed != read_json(HERE / "recorded-results.json"):
        raise ValueError(f"Results differ from the published record. See {report}")
    print(f"All six checks and the settings overwrite test match the record. See {report}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, BadZipFile, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
