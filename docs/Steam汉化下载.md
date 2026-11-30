# Steam 汉化文件发布

- 下载页面：`/downloads.html#steam-localization`；新手入门和技巧工具的汉化说明均链接至此。
- 下载文件：`/downloads/steam/dictionary.ipf`；页面使用 `download="dictionary.ipf"`，并以内容哈希作为查询参数，更新时避开旧缓存。
- 校验文件：`/downloads/steam/dictionary.ipf.sha256`。
- 本次来源：用户指定的 `ge-ai-dev/steam汉化/物品双语/dictionary.ipf` 成品，按原字节复制，未重新生成或修改。
- 发布日期：2026-11-30；大小：19,361,074 字节（约 18.5 MiB）。
- SHA-256：`a435f1a4d6d2caaa155a3d7bc97a1afcb7b33a9fedd4426973dc55ca3052c9db`，与来源目录的 `bilingual-report.json` 中 `output_sha256` 一致。

页面说明依据来源项目的 `steam汉化/README.md`：物品名称保持中文修订包原文，适用的物品说明附英文市场搜索词，角色名中英对照。游戏正常退出后安装到 `ge/dictionary.ipf`；原先已有同名覆盖包时先备份，保留官方的 `ge/dictionary00000.ipf`。

GitHub Actions 的静态站打包步骤包含 `downloads` 目录。后续更新时替换成品，同步修改校验文件、页面日期、文件大小和下载链接的哈希参数，并在部署后实际下载核对大小及 SHA-256。公告的周三同步不会更新汉化文件。
