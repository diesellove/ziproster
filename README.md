# ZipRoster

[中文说明](README.zh-CN.md)

ZipRoster checks a release ZIP against a list of filenames. Run it after packaging to catch a missing license or a debug report that slipped into the release.

With Python 3.9 or later, run `python ziproster.py --help` from the source directory. The script uses only the standard library. For a `ziproster` command you can use from any directory, run `python -m pip install .` in your Python environment.

## Try it

The example manifest lists `LICENSE` and `README.md`. This ZIP contains `pyproject.toml` in place of the license.

```sh
python -m zipfile -c demo.zip README.md pyproject.toml
python ziproster.py check demo.zip examples/docs-files.json
```

```text
DIFFERENT  2 in ZIP, 2 expected
  unexpected  "pyproject.toml"
  missing  "LICENSE"
```

Put the license back and rerun the check.

```sh
python -m zipfile -c demo.zip README.md LICENSE
python ziproster.py check demo.zip examples/docs-files.json
```

- We checked which files could overwrite settings during an upgrade. [Notepad++ case](examples/notepad-plus-plus/README.md)
- We compared adjacent releases and tested a missing Firebird DLL in a local copy. [FlameRobin case](examples/flamerobin/README.md)

If you ship a Windows ZIP, try ZipRoster on your next candidate and tell us whether the result helped you. [Trial guide and feedback](docs/trial.md)

## Check your own release

1. Collect the files you intend to ship in `staging`. Save the draft manifest outside that directory.

   ```sh
   python ziproster.py snapshot staging -o release-files.next.json
   ```

2. Check the paths, including any generated binaries, and commit the list as `release-files.json`. You can also draft the list from a known-good ZIP with `snapshot previous.zip`. Supply a new filename to `-o` each time.

3. After packaging, check the candidate against the manifest from your repository.

   ```sh
   python ziproster.py check dist/product-2.0.zip release-files.json --root product-2.0 --json
   ```

   Here the ZIP stores its files under `product-2.0/`. For the next release, change `--root` to the new directory name. A file alongside that directory will still be reported. Omit `--root` for a flat ZIP. The same option strips the outer directory when taking a snapshot.

### Manifest format

A manifest is a JSON array of case-sensitive paths. ZipRoster writes UTF-8 and also reads UTF-16 manifests with a BOM, such as files saved with `>` in Windows PowerShell 5.1. Use `/` between path components and include any dotfiles you ship. List empty directories with a trailing slash. For other directories, list their contents. Entry order and timestamps do not affect the result.

ZipRoster reads the ZIP's central directory. Changing a file's contents while keeping its name will still give a match.

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | The ZIP matches, or the snapshot was generated. |
| 1 | The ZIP has extra or missing entries. |
| 2 | An input could not be read or used. Examples include invalid JSON, duplicate names, links, and conflicting file and directory entries. |

`check --json` writes one object to standard output. When `status` is `match` or `different`, the result includes `expected_count`, `archive_count`, `unexpected`, and `missing`. Reported paths include the ZIP's outer directory. When `status` is `error`, see `message`.

## Development

Run `python -m unittest discover -s tests -v`. CI checks the ZIP produced by `git archive` against the [release manifest](release-files.json). Include manifest changes in the pull request that adds or removes files. To report a bug, include the command and a small ZIP that reproduces it. Made-up filenames are fine.

To prepare a release, push a tag that matches the CLI version and run [Release ZIP](https://github.com/diesellove/ziproster/actions/workflows/release.yml) from the default branch with that tag. The default run checks the tagged manifest and saves the ZIP and its SHA-256 checksum as workflow artifacts. Its summary links to the manifest and records the ZIP digest. Enable **publish** for a new release to upload the checked files from that run to GitHub Releases.

Released under the [MIT License](LICENSE).
