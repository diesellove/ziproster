# ZipRoster

[中文说明](README.zh-CN.md)

Check which files you are about to ship in a ZIP. A release script can pick up a local report that Git ignores, or drop a license when copying files into a staging directory. ZipRoster compares the finished ZIP with an exact list of paths you reviewed. It reports every extra and missing entry and gives CI a failing exit code when the lists differ.

Run `python ziproster.py --help` from the source directory with Python 3.9 or later. The script uses only the standard library. To install the `ziproster` command in an active Python environment, run `python -m pip install .`.

## Try it

The example manifest contains two names, `LICENSE` and `README.md`. From the source directory, build a disposable ZIP with one file swapped.

```sh
python -m zipfile -c demo.zip README.md pyproject.toml
python ziproster.py check demo.zip examples/docs-files.json
```

```text
DIFFERENT  2 in ZIP, 2 expected
  unexpected  "pyproject.toml"
  missing  "LICENSE"
```

Rebuild the same ZIP with the intended files. The check now exits successfully.

```sh
python -m zipfile -c demo.zip README.md LICENSE
python ziproster.py check demo.zip examples/docs-files.json
```

## Check your own release

1. Prepare a directory containing the files you intend to ship. Generate a draft manifest outside that directory.

   ```sh
   python ziproster.py snapshot staging -o release-files.next.json
   ```

2. Read the list, remove unintended paths, and commit the reviewed list as `release-files.json` in your source repository. Include generated binaries if you ship them. You can also start from a previously reviewed ZIP with `snapshot previous.zip`. The `-o` option creates a new file and preserves an existing one.

3. After packaging, check the candidate against the manifest from your repository.

   ```sh
   python ziproster.py check dist/product-2.0.zip release-files.json --root product-2.0 --json
   ```

   Use `--root` when the ZIP has one wrapper directory. The manifest stays the same across wrapper version changes. Entries alongside the wrapper still appear in the report. For a ZIP with files directly at its top level, omit the option. When taking a snapshot of a wrapped ZIP, use the same option with that archive's wrapper name.

### Manifest format

A manifest is a UTF-8 JSON array of exact, case-sensitive paths, separated with `/`. Dotfiles count. A trailing slash records an intentionally empty directory. Nonempty parent directories are inferred, so ZIP writers can omit their directory records. File order and timestamps do not affect the comparison.

ZipRoster reads the ZIP's central directory. A match establishes file membership. Reviewing the contents of those files, verifying checksums, and testing whether an installer works are separate checks.

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | The ZIP matches, or the snapshot was generated. |
| 1 | The ZIP has extra or missing entries. |
| 2 | An input could not be read or used. Examples include invalid JSON, duplicate names, links, and conflicting file and directory entries. |

With `check --json`, the `status` field is `match`, `different`, or `error`. A completed comparison includes `expected_count`, `archive_count`, `unexpected`, and `missing`. Paths in the report use the names in the ZIP, including its wrapper. Input errors include a `message`. JSON goes to standard output.

## Development

Run `python -m unittest discover -s tests -v`. The CI workflow also creates a ZIP with `git archive` and checks it against this project's [release manifest](release-files.json). When changing the public file list, review that manifest in the same pull request. For a bug report, a small sample ZIP with made-up filenames and the command that produced the result will help reproduce it.

Released under the [MIT License](LICENSE).
