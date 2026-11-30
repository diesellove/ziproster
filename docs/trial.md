# Try ZipRoster on your next Windows release

[中文](trial.zh-CN.md)

Pick two ZIPs of the same edition and architecture. Use a previous release whose contents you've checked and a candidate from your usual build. Run the check after packaging, while you can still correct the candidate before uploading it.

## Prepare a file list

Download and extract `ziproster-0.1.3.zip`. The release page has its SHA-256 checksum in `ziproster-0.1.3.zip.sha256`. You'll need Python 3.9 or newer. Put `previous.zip` and `candidate.zip` next to the extracted `ziproster-0.1.3` folder, and open PowerShell in that directory. [ZipRoster 0.1.3 release](https://github.com/diesellove/ziproster/releases/tag/v0.1.3)

```powershell
python .\ziproster-0.1.3\ziproster.py snapshot previous.zip -o release-files.json
```

Edit the JSON list to reflect the files you plan to add, remove, or rename in this release. Use a new output filename if a manifest already exists. For a first release, you can use a separate, reviewed staging directory as the input to `snapshot`.

## Check the candidate

```powershell
python .\ziproster-0.1.3\ziproster.py check candidate.zip release-files.json --json
$LASTEXITCODE
```

These commands assume the ZIP stores files at its top level. If all your release files sit inside a versioned folder, append `--root my-app-1.4` to `snapshot` and `--root my-app-1.5` to `check`, using the exact names in your own ZIPs.

| Exit code | What to review |
| --- | --- |
| 0 | The candidate's paths match the list. |
| 1 | Check `unexpected` for extra paths and `missing` for absent paths. If the packaging is wrong, fix it and rerun. If a difference is intentional, record why before updating the list. |
| 2 | The check couldn't finish. See the JSON `message` for the reason. |

This check covers ZIP paths. Use a separate check for file contents.

## Check before uploading in GitHub Actions

In an existing Windows job, set up Python 3.9 or newer, put the 0.1.3 `ziproster.py` in `tools/ziproster/`, and commit your reviewed `release-files.json`. When checking ZIPs made with `tar.exe -a -cf candidate.zip -C staging .`, this version reads entries such as `./LICENSE` as `LICENSE` and skips the archive's `./` directory marker.

When packaging non-ASCII filenames with Windows tar, pass `--options zip:hdrcharset=UTF-8` to write their names as UTF-8.

Add this step between packaging and uploading. Replace the ZIP path with the actual output of your build.

```yaml
- name: Check the Windows ZIP
  shell: pwsh
  run: |
    python .\tools\ziproster\ziproster.py check .\dist\my-app-windows-x64.zip .\release-files.json --json
    exit $LASTEXITCODE
```

Codes 1 and 2 fail the step. Keep the upload step on the default success condition and point it at the same ZIP.

## Share what happened

We'd like to know what the output prompted you to do, including cases where your existing checks were enough or the tool was hard to use. For a public project, a link to the release, commit, or workflow run is useful. For a private project, a short summary you can share is enough. Keep ZIPs, internal filenames, full manifests, and raw logs on your side. [Open the optional feedback template](https://github.com/diesellove/ziproster/issues/new?template=release-trial.md)
