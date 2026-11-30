# 参与攻略共建

欢迎补充攻略、任务流程、活动和区服差异。无需掌握代码或获得部署权限。

## 投稿或纠错

打开 [攻略投稿或纠错](https://github.com/cikichen/ge-quest-guide/issues/new/choose)，选择模板，填写适用区服、对应页面、具体内容和来源。支持直接粘贴游戏截图。需要 GitHub 账号，维护者核对后纳入站点。

请注明实际验证日期，区分创天奥修、雷波多及 Steam 国际服；没有验证的内容也请明确标注。转载他人的攻略请附来源并确认获得授权。

## 直接修改页面

熟悉 GitHub 的玩家可 Fork 仓库，修改 HTML 后提交 Pull Request。维护者审核合入 main 后自动部署。主线、活动任务等目录应保留现有锚点和任务标识，方便旧链接继续使用。

仓库目前以发布页面为主。修正文案和添加攻略可直接改 HTML，无需原来的生成工具；大规模重新生成任务目录需要对应的生成来源。

`assets/official-events.json`、`current-events.html` 和首页标记区域由官方同步脚本生成，手工修改会在下次同步时被覆盖。活动抓取或展示问题请修改 `scripts/sync_official_events.py`，或通过 Issue 提供官方链接。同步规则见 [官方活动同步说明](docs/官方活动同步.md)。

补充 Steam 活动中文翻译时，修改 `assets/official-events.zh-CN.json`，保留对应原文的 `source_sha256`，然后运行 `python3 scripts/sync_official_events.py --render-only`。参与方式、奖励数量、日期和属性应与原文逐项核对；不确定的专有名词保留英文。无需提供翻译服务密钥。

涉及同步脚本时运行 `python3 -m unittest discover -s tests -v`。修改样式或交互后，用本地静态服务器检查电脑和手机宽度；避免无关页面的批量格式化。
