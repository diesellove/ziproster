# ZipRoster

[English](README.md)

发布前，先看 ZIP 里实际装了哪些文件。打包脚本可能带上 Git 已忽略的内部报告，也可能在复制文件时漏掉许可证。ZipRoster 把最终 ZIP 与维护者审过的文件清单逐项比较，列出多装和漏装的路径。有差异时返回退出码 1，可直接接入发布流程。

在源码目录用 Python 3.9 或更高版本运行 `python ziproster.py --help` 即可，只用标准库。若希望在其他目录也能使用 `ziproster` 命令，可以在自己的 Python 环境中运行 `python -m pip install .`。

## 试一次

示例清单只有 `LICENSE` 和 `README.md`。在源码目录建立一个测试 ZIP，故意放错一个文件。

```sh
python -m zipfile -c demo.zip README.md pyproject.toml
python ziproster.py check demo.zip examples/docs-files.json
```

```text
DIFFERENT  2 in ZIP, 2 expected
  unexpected  "pyproject.toml"
  missing  "LICENSE"
```

两个清单的数量相同，具体差在文件名。用正确文件重新打包，同一条检查就会通过。

```sh
python -m zipfile -c demo.zip README.md LICENSE
python ziproster.py check demo.zip examples/docs-files.json
```

## 用在自己的项目

1. 把计划交付的文件放进 `staging` 目录，从该目录生成清单草稿，输出到目录外。

   ```sh
   python ziproster.py snapshot staging -o release-files.next.json
   ```

2. 逐项核对草稿，删去不应公开的路径，确认要交付的程序、许可证和说明都在。把审过的清单以 `release-files.json` 的名字放进源码仓库，后续在代码审查时一起维护。已有审过的旧版 ZIP，也可以用 `snapshot previous.zip` 生成草稿。`-o` 只创建新文件，已有清单会保留。

3. 打包完成后，用源码仓库里的清单检查候选 ZIP。

   ```sh
   python ziproster.py check dist/product-2.0.zip release-files.json --root product-2.0 --json
   ```

   如果所有发行文件都放在 `product-2.0/` 下，用 `--root` 指定这个外层目录。下一版只需改命令里的目录名。与外层目录并列的额外文件也会被列出。如果文件直接放在 ZIP 顶层，省略这个参数。给有外层目录的旧版 ZIP 做快照时，也可以用 `--root` 去掉相应前缀。

清单是 UTF-8 JSON 数组，每个字符串都是一个完整的相对路径。路径区分大小写，以 `/` 分隔，包含隐藏文件。末尾带 `/` 表示需要保留的空目录，有子项的父目录由路径推断。检查只读取 ZIP 的目录索引。结果一致表示归档内的路径符合清单。文件内容、校验和及安装行为需要单独验证。

| 退出码 | 含义 |
| --- | --- |
| 0 | 文件清单一致，或快照已生成。 |
| 1 | 有多装或漏装的条目。 |
| 2 | 输入无法使用，例如 ZIP 损坏、JSON 无效、路径重复、含链接、文件与目录同名。 |

`check --json` 向标准输出写入一个对象。`status` 为 `match` 或 `different` 时，`archive_count` 和 `expected_count` 是实际与预期条目数，`unexpected` 和 `missing` 列出 ZIP 内的完整路径。`status` 为 `error` 时，查看 `message`。

## 参与维护

运行 `python -m unittest discover -s tests -v` 执行测试。CI 还会用 `git archive` 打包当前源码，与本项目的[发行清单](release-files.json)比较。增删公开文件时一并审阅清单。反馈问题时可以提供用虚构文件名制作的小 ZIP、运行命令和输出。

本项目采用 [MIT 许可证](LICENSE)。
