# ZipRoster

[English](README.md)

ZipRoster 用一份文件清单核对打好的 ZIP。比如发布包漏了许可证，或混进了一份调试报告，它会列出对应的文件名。

在源码目录运行 `python ziproster.py --help` 即可查看用法，需要 Python 3.9 或更高版本，只用标准库。想在其他目录使用 `ziproster` 命令，可以在当前 Python 环境中运行 `python -m pip install .`。

## 试一次

示例清单里有 `LICENSE` 和 `README.md`。试着打一个 ZIP，把许可证换成 `pyproject.toml`。

```sh
python -m zipfile -c demo.zip README.md pyproject.toml
python ziproster.py check demo.zip examples/docs-files.json
```

```text
DIFFERENT  2 in ZIP, 2 expected
  unexpected  "pyproject.toml"
  missing  "LICENSE"
```

换回许可证，再检查一次。

```sh
python -m zipfile -c demo.zip README.md LICENSE
python ziproster.py check demo.zip examples/docs-files.json
```

- 核对覆盖升级时可能替换用户设置的文件。[Notepad++ 案例](examples/notepad-plus-plus/README.zh-CN.md)
- 对比相邻两版，并在本地副本里模拟漏装一个 Firebird DLL。[FlameRobin 案例](examples/flamerobin/README.zh-CN.md)

如果你也发布 Windows ZIP，可以用自己的下一份候选包试一次，看看结果能否帮你确认打包内容。[自助试用和反馈](docs/trial.zh-CN.md)

## 用在自己的项目

1. 把计划交付的文件放进 `staging` 目录，从该目录生成清单草稿，输出到目录外。

   ```sh
   python ziproster.py snapshot staging -o release-files.next.json
   ```

2. 核对文件名，记得算上构建生成的程序。把确认要交付的清单存为 `release-files.json`，提交到仓库。如果手头有核对过的旧版 ZIP，也可以用 `snapshot previous.zip` 起草清单。`-o` 每次都需要一个新文件名。

3. 打包完成后，用源码仓库里的清单检查候选 ZIP。

   ```sh
   python ziproster.py check dist/product-2.0.zip release-files.json --root product-2.0 --json
   ```

   例子里的文件放在 `product-2.0/` 下。版本号变化时，改 `--root` 的值即可。与这个目录并列的文件仍会报出来。如果文件直接放在 ZIP 顶层，省略 `--root`。给旧版 ZIP 做快照时，也可以用它去掉外层目录名。

清单是 JSON 数组，每项是一个区分大小写的相对路径。ZipRoster 以 UTF-8 写出清单，也能读取带 BOM 的 UTF-16 清单，例如在 Windows PowerShell 5.1 中用 `>` 保存的文件。路径用 `/` 分隔，隐藏文件也要列出。空目录以 `/` 结尾，有内容的目录只列其中的条目。

ZipRoster 只读 ZIP 的目录索引。即使文件内容变了，只要路径相同，检查仍会通过。

## 退出码和 JSON 输出

| 退出码 | 含义 |
| --- | --- |
| 0 | 文件清单一致，或快照已生成。 |
| 1 | 有多装或漏装的条目。 |
| 2 | 输入无法使用，例如 ZIP 损坏、JSON 无效、路径重复、含链接、文件与目录同名。 |

`check --json` 把结果写到标准输出。`status` 为 `match` 或 `different` 时，`archive_count` 和 `expected_count` 分别是实际和预期条目数，`unexpected` 和 `missing` 列出包含外层目录名的路径。`status` 为 `error` 时，原因在 `message` 里。

## 参与维护

用 `python -m unittest discover -s tests -v` 跑测试。CI 会把 `git archive` 生成的 ZIP 与[发行清单](release-files.json)核对。增删发行文件时，在同一个 PR 里更新清单。反馈问题时，请附上运行命令和能复现问题的小 ZIP，文件名可以换成虚构的名称。

准备发行时，先推送与工具版本一致的标签。然后从默认分支运行 [Release ZIP](https://github.com/diesellove/ziproster/actions/workflows/release.yml)，填写该标签。默认运行会用标签里的清单检查 ZIP，将 ZIP 和 SHA-256 校验文件保存为工作流产物，并在运行摘要里记录清单链接和校验值。正式发新版本时勾选 **publish**，工作流就会把本次检查过的两份文件上传到 GitHub Releases。

本项目采用 [MIT 许可证](LICENSE)。
