# 用 ZipRoster 核对 FlameRobin 的 Windows 便携 ZIP

[English](README.md)

2026 年 11 月 30 日，ZipRoster 项目用 0.1.3 版独立核对了 FlameRobin 的两个官方 Windows x64 便携 ZIP。我们从 26.11.9 生成清单，再分别用 `--root` 指定两个 ZIP 中带版本号的外层目录。两版之间改了代码、偏好设置、文档和版本号。[26.11.9 发布页](https://github.com/mariuz/flamerobin/releases/tag/v26.11.9) · [26.11.10 发布页](https://github.com/mariuz/flamerobin/releases/tag/v26.11.10) · [版本差异](https://github.com/mariuz/flamerobin/compare/v26.11.9...v26.11.10)

| 用 26.11.9 清单检查的 ZIP | 预期路径 | 实际路径 | 缺少 | 退出码 |
| --- | ---: | ---: | --- | ---: |
| 26.11.10 官方便携 ZIP | 272 | 272 | 无 | 0 |
| 刻意漏装一个文件的 26.11.10 本地副本 | 272 | 271 | 外层目录下的 `plugins/engine13.dll` | 1 |

官方包的路径全部匹配。另行比较文件内容时，有三个同名文件的字节不同，分别是 `flamerobin.exe`、`conf-defs/fr_settings.confdef` 和 `docs/fr_whatsnew.html`。ZipRoster 的结果只涵盖路径。

表里的第二个 ZIP 是本地制作的测试副本，两份官方包都包含 `plugins/engine13.dll`。选这条路径是因为 FlameRobin 26.11.6 曾为支持内嵌连接补齐它和其他 Firebird 运行时文件。现有工作流在暂存目录检查这份 DLL，随后压缩并上传。如果在压缩与上传之间核对清单，还能发现最终 ZIP 里的漏装。[Firebird 打包修复](https://github.com/mariuz/flamerobin/releases/tag/v26.11.6) · [Windows 发布工作流](https://github.com/mariuz/flamerobin/blob/v26.11.10/.github/workflows/release.yml#L482-L514)

## 复现

从仓库根目录用 Python 3.9 或更新版本运行。首次执行会下载两个 FlameRobin ZIP 和 ZipRoster 0.1.3 的发行 ZIP，共约 52 MB。脚本核对 SHA-256 后检查官方 26.11.10 ZIP 和本地副本，再和记录的输出比对。[下载地址和 SHA-256 校验值](inputs.json) · [检查记录](recorded-results.json)

```sh
python examples/flamerobin/replay.py .local/flamerobin-replay
```

已有下载文件时可以加 `--offline`。也可以手动把 `inputs.json` 指定的三个 ZIP 放在工作目录的 `downloads/` 里。脚本会在 `results/` 下留下 `baseline-26.11.9.json` 和 `comparisons.json`。两次检查都得到预期结果时，复现脚本退出码为 0，其中漏装副本的 ZipRoster 检查退出码为 1。
