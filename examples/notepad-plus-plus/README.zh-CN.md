# 用 ZipRoster 核对 Notepad++ 便携版的发布内容

[English](README.md)

2026 年 11 月 29 日，ZipRoster 项目用已发布的 0.1.1 版独立检查了四个 Notepad++ 官方 Windows x64 便携 ZIP。我们想验证一个具体问题：能否在用户解压升级前，从包里发现可能覆盖个人设置的文件？

## 三份配置会不会被覆盖

一位 Notepad++ 用户报告，把便携版解压到原目录并替换同名文件后，自己的设置恢复了默认值。3 月 16 日，在 8.9.3 正式发布前，项目贡献者列出了打包时应移除的三个文件 `config.xml`、`contextMenu.xml`、`shortcuts.xml`，以及应加入的 `disableNppAutoUpdate.xml`。我们从旧版 8.9.2 生成清单，再按这四项改动写下对新版的预期。[用户报告](https://github.com/notepad-plus-plus/notepad-plus-plus/issues/9755) · [发布前的文件说明](https://github.com/notepad-plus-plus/notepad-plus-plus/issues/9755#issuecomment-4067401080) · [8.9.3 正式版](https://github.com/notepad-plus-plus/notepad-plus-plus/releases/tag/v8.9.3)

用这份清单检查 8.9.2，工具列出了多出的三份配置和缺少的新文件。8.9.3 满足了这四项预期。随后我们在临时目录里准备三份带标记的 XML，只把 ZIP 中与它们同名的文件复制过去。用旧包时，三份标记全部被覆盖。用新版时，三份全部保留。这个试验只模拟了这三份文件的解压覆盖，没有启动 Notepad++ 或使用真实配置目录。

## 其余差异从哪里来

8.9.3 仍有三条差异。新增的 `autoCompletion/d.xml` 和 `functionList/d.xml` 用于 D 语言补全和函数列表，同时移除了旧日志标记 `nppLogNulContentCorruptionIssue.xml`。我们查到对应的上游提交，在另一份清单里纳入这些改动后重跑，220 条路径全部匹配。[D 语言支持提交](https://github.com/notepad-plus-plus/notepad-plus-plus/commit/1c1de4dc9e1880c7681940f4679295e4dddf3911) · [移除日志标记的提交](https://github.com/notepad-plus-plus/notepad-plus-plus/commit/71560758e2616ff7f47ddee79edb10803afbd050)

用 8.9.9 的完整清单检查补丁版 8.9.9.1，唯一新增的路径是 `localization/lao.xml`。上游提交确认这是新增的老挝语翻译，清单加入这一行后，222 条路径全部匹配。这些结果只涉及路径，同名程序或翻译文件的内容仍可能变化。[老挝语翻译提交](https://github.com/notepad-plus-plus/notepad-plus-plus/commit/7fcd5b5a93c79de7bf1045c877e2ab2c4c2c4b69)

| 被检查的 ZIP | 作为预期的清单 | 多出 | 缺少 | ZipRoster 退出码 |
| --- | --- | ---: | ---: | ---: |
| 8.9.3 | 8.9.2 原始清单 | 3 | 4 | 1 |
| 8.9.2 | 8.9.2 清单加上 3 月 16 日公布的改动 | 3 | 1 | 1 |
| 8.9.3 | 同一份 3 月 16 日清单 | 2 | 1 | 1 |
| 8.9.9.1 | 8.9.9 原始清单 | 1 | 0 | 1 |
| 8.9.3 | 三月按上游提交复核后的清单 | 0 | 0 | 0 |
| 8.9.9.1 | 十一月按上游提交复核后的清单 | 0 | 0 | 0 |

## 怎样复现

在仓库根目录，用 Python 3.9 或更高版本运行下面这行命令。首次运行会下载四个 Notepad++ 官方 ZIP 和 ZipRoster 0.1.1 的 ZIP，共约 33 MB。脚本核对五份 SHA-256 后，运行发行包里的 ZipRoster。[下载地址、校验值及清单改动](inputs.json)

```sh
python examples/notepad-plus-plus/replay.py .local/notepadpp-replay
```

脚本会独立读取 ZIP 目录来核对工具列出的差异，再把六次检查和配置覆盖试验的结果与仓库记录逐项比较。**复现脚本**退出码为 0 表示复现成功，其中包括表内四次符合预期的差异报告。生成的清单和 `comparisons.json` 在 `.local/notepadpp-replay/results/`。[各次检查的原始结果](recorded-results.json)

再次运行时可使用已缓存的 ZIP 并加上 `--offline`。也可以自行把 `inputs.json` 指定的五个 ZIP 放进工作目录下的 `downloads/`，再离线运行。

```sh
python examples/notepad-plus-plus/replay.py .local/notepadpp-replay --offline
```
