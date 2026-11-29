# Try ZipRoster on your next Windows release

[中文](trial.zh-CN.md)

Pick two ZIPs of the same edition and architecture. Use a previous release whose contents you've checked and a candidate from your usual build. Run the check after packaging, while you can still correct the candidate before uploading it.

## Prepare a file list

Download and extract `ziproster-0.1.2.zip`. The release page has its SHA-256 checksum in `ziproster-0.1.2.zip.sha256`. You'll need Python 3.9 or newer. Put `previous.zip` and `candidate.zip` next to the extracted `ziproster-0.1.2` folder, and open PowerShell in that directory. [ZipRoster 0.1.2 release](https://github.com/diesellove/ziproster/releases/tag/v0.1.2)

```powershell
python .\ziproster-0.1.2\ziproster.py snapshot previous.zip -o release-files.json
```

Edit the JSON list to reflect the files you plan to add, remove, or rename in this release. Use a new output filename if a manifest already exists. For a first release, you can use a separate, reviewed staging directory as the input to `snapshot`.

## Check the candidate

```powershell
python .\ziproster-0.1.2\ziproster.py check candidate.zip release-files.json --json
$LASTEXITCODE
```

These commands assume the ZIP stores files at its top level. If all your release files sit inside a versioned folder, append `--root my-app-1.4` to `snapshot` and `--root my-app-1.5` to `check`, using the exact names in your own ZIPs.

| Exit code | What to review |
| --- | --- |
| 0 | The candidate's paths match the list. |
| 1 | Check `unexpected` for extra paths and `missing` for absent paths. If the packaging is wrong, fix it and rerun. If a difference is intentional, record why before updating the list. |
| 2 | The check couldn't finish. See the JSON `message` for the reason. |

This check covers ZIP paths. Use a separate check for file contents.

## Share what happened

We'd like to know what the output prompted you to do, including cases where your existing checks were enough or the tool was hard to use. For a public project, a link to the release, commit, or workflow run is useful. For a private project, a short summary you can share is enough. Keep ZIPs, internal filenames, full manifests, and raw logs on your side. [Open the optional feedback template](https://github.com/diesellove/ziproster/issues/new?template=release-trial.md)
