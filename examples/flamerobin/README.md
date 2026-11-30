# Checking FlameRobin's Windows portable ZIPs

[中文](README.zh-CN.md)

On November 30, 2026, the ZipRoster project independently checked two official FlameRobin Windows x64 portable ZIPs with ZipRoster 0.1.3. We took the expected path list from 26.11.9 and used `--root` to account for the versioned outer directory in each ZIP. The changes between the tags concerned code, preferences, docs and version information. [26.11.9 release](https://github.com/mariuz/flamerobin/releases/tag/v26.11.9) · [26.11.10 release](https://github.com/mariuz/flamerobin/releases/tag/v26.11.10) · [Tag comparison](https://github.com/mariuz/flamerobin/compare/v26.11.9...v26.11.10)

| ZIP checked against the 26.11.9 list | Expected paths | Actual paths | Missing paths | Exit |
| --- | ---: | ---: | --- | ---: |
| Official 26.11.10 portable ZIP | 272 | 272 | None | 0 |
| Local copy of 26.11.10 with one file deliberately omitted | 272 | 271 | `plugins/engine13.dll` under the outer directory | 1 |

The official ZIP had all the expected paths and no extras. A separate content comparison found changes at three of those paths: `flamerobin.exe`, `conf-defs/fr_settings.confdef` and `docs/fr_whatsnew.html`. The ZipRoster result covers the path list.

The second row is a test with a locally made copy. Both official ZIPs contain `plugins/engine13.dll`. We chose that DLL because FlameRobin 26.11.6 added it and other Firebird runtime files to support embedded connections. The release workflow checks for the DLL in staging, then compresses the directory and uploads the archive. A path-list check between compression and upload would also catch an omission in the finished ZIP. [Firebird packaging fix](https://github.com/mariuz/flamerobin/releases/tag/v26.11.6) · [Windows release workflow](https://github.com/mariuz/flamerobin/blob/v26.11.10/.github/workflows/release.yml#L482-L514)

## Reproduce it

Run from the repository root with Python 3.9 or newer. The first run downloads the two FlameRobin ZIPs and the ZipRoster 0.1.3 ZIP, about 52 MB in total. The script verifies the SHA-256 checksums, checks the official 26.11.10 ZIP and the local copy, and compares the results with the recorded output. [Inputs and SHA-256 checksums](inputs.json) · [Recorded results](recorded-results.json)

```sh
python examples/flamerobin/replay.py .local/flamerobin-replay
```

Add `--offline` to reuse the ZIPs. You can also place the three files from `inputs.json` in the working directory's `downloads/` folder. The script writes `baseline-26.11.9.json` and `comparisons.json` under `results/`. A replay exits 0 when it reproduces both outcomes, including exit 1 from the ZipRoster check on the local copy.
