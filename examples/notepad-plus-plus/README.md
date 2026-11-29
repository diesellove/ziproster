# Checking the contents of Notepad++ portable ZIPs

[中文](README.zh-CN.md)

On November 29, 2026, the ZipRoster project independently tested four official Notepad++ Windows x64 portable ZIPs with ZipRoster 0.1.1. We wanted to know whether a file list could flag an old packaging problem before users unpacked an update over their settings.

## The settings overwrite

A Notepad++ user reported that replacing files during a portable upgrade reset their settings. On March 16, before 8.9.3 shipped, a contributor listed three files to remove from the ZIP, `config.xml`, `contextMenu.xml` and `shortcuts.xml`, and one to add, `disableNppAutoUpdate.xml`. We took the file list from 8.9.2 and applied those four edits to it. [User report](https://github.com/notepad-plus-plus/notepad-plus-plus/issues/9755) · [Contributor's note](https://github.com/notepad-plus-plus/notepad-plus-plus/issues/9755#issuecomment-4067401080) · [8.9.3 release](https://github.com/notepad-plus-plus/notepad-plus-plus/releases/tag/v8.9.3)

Checking the older ZIP against this list flagged all three settings files as unexpected and the new file as missing. Checking 8.9.3 confirmed all four planned changes. To see what this meant for an upgrade, we put three marked XML files in a temporary directory and copied just the matching entries from each ZIP over them. With 8.9.2 all three markers were replaced. With 8.9.3 all three survived. This was a file-copy test. It did not launch Notepad++ or use a real settings directory.

## What else changed

The 8.9.3 check still reported three differences. Two new paths, `autoCompletion/d.xml` and `functionList/d.xml`, added support for the D language. The release also dropped `nppLogNulContentCorruptionIssue.xml`. We traced each change to a source commit, then applied those edits to a separate copy of the manifest. All 220 paths matched. [D language support](https://github.com/notepad-plus-plus/notepad-plus-plus/commit/1c1de4dc9e1880c7681940f4679295e4dddf3911) · [Removal of the logging marker](https://github.com/notepad-plus-plus/notepad-plus-plus/commit/71560758e2616ff7f47ddee79edb10803afbd050)

For a later patch, we used the full 8.9.9 list as the starting point. The 8.9.9.1 ZIP had exactly one additional path, `localization/lao.xml`. Its source commit confirmed a new Lao translation. Adding that one entry to the manifest brought all 222 paths into agreement. This comparison covers paths only. A binary or translation can change contents at the same path. [Lao translation](https://github.com/notepad-plus-plus/notepad-plus-plus/commit/7fcd5b5a93c79de7bf1045c877e2ab2c4c2c4b69)

| ZIP checked | Manifest | Unexpected | Missing | ZipRoster exit |
| --- | --- | ---: | ---: | ---: |
| 8.9.3 | 8.9.2 as published | 3 | 4 | 1 |
| 8.9.2 | 8.9.2 with the March 16 edits | 3 | 1 | 1 |
| 8.9.3 | Same March 16 list | 2 | 1 | 1 |
| 8.9.9.1 | 8.9.9 as published | 1 | 0 | 1 |
| 8.9.3 | March list after commit review | 0 | 0 | 0 |
| 8.9.9.1 | November list after commit review | 0 | 0 | 0 |

## Reproduce it

From the root of this repository, run the following with Python 3.9 or newer. The first run downloads the four official Notepad++ ZIPs and the ZipRoster 0.1.1 ZIP (about 33 MB total). It verifies all five SHA-256 digests before running the copy of ZipRoster from its release. [Download URLs, checksums and manifest edits](inputs.json)

```sh
python examples/notepad-plus-plus/replay.py .local/notepadpp-replay
```

The replay checks the reported differences against the ZIP directories and compares the six reports and the settings test with the checked-in record. Exit code 0 from the **replay script** means it reproduced the record, including the four expected differences in the table. Inspect the generated manifests and `comparisons.json` in `.local/notepadpp-replay/results/`. [Recorded paths and results](recorded-results.json)

To repeat the test offline, use the same working directory and add `--offline`. You can also put the five ZIPs listed in `inputs.json` in its `downloads/` directory yourself.

```sh
python examples/notepad-plus-plus/replay.py .local/notepadpp-replay --offline
```
