# 用自己的 Windows 发布包试一次

[English](trial.md)

准备两份类型和架构相同的 ZIP，比如两份 x64 便携版。一份是已经核对过的上一版，另一份是按平常流程打出的候选包。打好包后、上传前跑检查，发现装错了还有时间改。

## 准备这次要发的文件清单

下载并解压 `ziproster-0.1.3.zip`。同一发布页的 `ziproster-0.1.3.zip.sha256` 提供了 SHA-256 校验值。需要 Python 3.9 或更高版本。把旧包和候选包分别命名为 `previous.zip` 和 `candidate.zip`，与解压出来的 `ziproster-0.1.3` 文件夹放在同一目录，再在该目录打开 PowerShell。也可以直接把命令里的文件名换成你自己的。[ZipRoster 0.1.3 发布页](https://github.com/diesellove/ziproster/releases/tag/v0.1.3)

```powershell
python .\ziproster-0.1.3\ziproster.py snapshot previous.zip -o release-files.json
```

打开生成的 JSON，根据本次发布计划把要加、要删或要改名的路径写进去。已有同名清单时，给新文件另取一个名字。首次发布可以用事先审核过的暂存目录作为 `snapshot` 的输入。

## 检查候选包

```powershell
python .\ziproster-0.1.3\ziproster.py check candidate.zip release-files.json --json
$LASTEXITCODE
```

上面的命令适用于文件直接放在 ZIP 顶层的包。如果包里有一层版本目录，就给 `snapshot` 加上旧包目录名（例如 `--root my-app-1.4`），给 `check` 加上候选包目录名（例如 `--root my-app-1.5`）。

| 退出码 | 怎么看结果 |
| --- | --- |
| 0 | 候选包的路径和清单一致。 |
| 1 | `unexpected` 是多出的路径，`missing` 是缺少的路径。如果是打包失误，修好后重跑。有意变动则先记下原因，再更新清单。 |
| 2 | 检查未能完成，原因在 JSON 的 `message` 字段里。 |

这一步只核对 ZIP 里的路径。同名文件的内容需要另行验证。

## 在 GitHub Actions 里上传前检查

在现有的 Windows job 中准备 Python 3.9 或更新版本，把 0.1.3 的 `ziproster.py` 放到 `tools/ziproster/`，并提交审核过的 `release-files.json`。检查用 `tar.exe -a -cf candidate.zip -C staging .` 生成的 ZIP 时，这版会把包内的 `./LICENSE` 读作 `LICENSE`，并跳过表示归档根目录的 `./` 条目。

用 Windows tar 打包含中文等非 ASCII 文件名的目录时，可以加上 `--options zip:hdrcharset=UTF-8`，让 tar 以 UTF-8 写入文件名。

把这段放在打包和上传之间，将 ZIP 路径换成构建实际生成的那一份。

```yaml
- name: Check the Windows ZIP
  shell: pwsh
  run: |
    python .\tools\ziproster\ziproster.py check .\dist\my-app-windows-x64.zip .\release-files.json --json
    exit $LASTEXITCODE
```

退出码 1 或 2 会让这一步失败。让上传步骤沿用默认的成功条件，上传刚检查过的同一份 ZIP。

## 告诉我们你看到了什么

如果愿意反馈，写下检查结果和你看完后做了什么就够了。现有流程已经够用，或者命令在哪一步没跑通，也欢迎说。公开项目可附发布页、提交或 CI 运行链接。私有项目只贴能公开的摘要即可，ZIP、内部文件名、完整清单和原始日志留在本地。[打开自愿反馈模板](https://github.com/diesellove/ziproster/issues/new?template=release-trial.md)
