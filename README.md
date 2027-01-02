# 歌词工坊 · 开发数据展示源

本仓库记录「歌词工坊 LyricForge」的开发过程：统计数字、逐版本交付记录与历史快照。

- 主项目：[ODDSTEP/LyricForge](https://github.com/ODDSTEP/LyricForge)
- 数据文件：[`dev_stats.json`](dev_stats.json)（可直接拉取，供数据页 / App 展示）
- 数据页：[`index.html`](index.html)（在线版：https://oddstep.github.io/LyricForge-dev-stats/ ）
- 开发记录：[`CHANGELOG.md`](CHANGELOG.md)（逐版本时间线与每次提交明细）
- 版本清单：[`releases.json`](releases.json)（交付版本、versionCode、日期与说明）
- 历史快照：[`history.json`](history.json)（每次同步追加一条，指标不变时只刷新时间）
- 数据页图标素材：[`assets/icon.png`](assets/icon.png)

## 核心统计

<!-- STATS:START -->
| 指标 | 数值 | 口径 |
| --- | ---: | --- |
| 跨度天数 | 13.5 天 | 首次需求沟通至本次同步 |
| 实际开发天数 | 4 天 | 有真实用户发言的日期数 |
| 代码行数 | 4,012 行 | app/src/main/java 下 .kt 源文件 wc -l |
| 交付版本 | 8 个 | v0.4.1 → v0.5.1 |
| 需求沟通 | 27 条 | 会话中真实用户发言（去重） |
| 工具调用 | 1,023 次 | 会话中 function_call 次数 |
| 次代码提交 | 8 | 可复现静态统计 |
| 个源文件 | 21 | 可复现静态统计 |
| 个单元测试 | 13 | 可复现静态统计 |
| 个资源文件 | 45 | 可复现静态统计 |
| 万字交流 | 9.3 | 可复现静态统计 |

数据同步时间：**2027-01-02 10:26**
<!-- STATS:END -->

## 统计口径

| 指标 | 口径 |
| --- | --- |
| 跨度天数 | 首次 LyricForge 需求沟通（2026-12-19 22:21）至本次同步时刻 |
| 实际开发天数 | 有用户真实发言的自然日数 |
| 代码行数 | `app/src/main/java` 下 `.kt` 源文件实测行数（`wc -l` 口径），不含资源与脚本；测试另计 |
| 交付版本 | `releases.json` + git 提交中的 `versionName` + 交付目录 `LyricForge-v*.apk` 合并去重后的版本数（v0.4.1 → 最新） |
| 需求沟通 | 开发会话中项目期间用户真实发言条数（剔除系统注入、任务通知、会话摘要，按前 120 字去重） |
| 工具调用 | 开发会话中项目开始后的工具调用（`function_call`）次数 |
| 代码提交 | LyricForge 仓库全部提交数 |
| 单元测试 | `app/src/test` 下 `@Test` 注解数量 |
| 资源文件 | `app/src/main/res` 下全部文件数 |

所有数字来自可复现的静态统计，不估算、不冒充真机验证。

## 如何更新

### 本机完整同步（含会话数据）

推送 LyricForge 之后，在本仓库目录执行：

```bash
python scripts/gen_stats.py \
  --repo ../LyricForge \
  --session "C:\Users\xwp\.workbuddy\projects\c-Users-xwp-WorkBuddy-2026-12-19-22-21-07\86435ed3-ce23-4b35-8568-93919e881d65.jsonl" \
  --deliver-dir ../交付 \
  --out .
```

- `--repo`：本机 LyricForge 仓库路径（默认 `../LyricForge`）
- `--session`：本次开发会话 JSONL（可选；不传时需求沟通 / 工具调用 / 交流字数沿用上次快照）
- `--deliver-dir`：交付包目录（可选，用来补充版本清单；`releases.json` 已登记全部版本）
- 脚本会同时更新 `dev_stats.json`、`CHANGELOG.md`、`README.md` 的统计表、`index.html`、`history.json`

### 自动同步

仓库配置了 `.github/workflows/sync.yml`：每天 06:00（北京时间）自动拉取 `ODDSTEP/LyricForge` 的 git 历史与源码，重新生成统计、提交并推送；也可在 Actions 页面手动触发 `sync-dev-stats`。自动同步不读取本机会话，会话类指标保持不变。

## 数据格式（dev_stats.json 节选）

```json
{
  "version": 1,
  "updated": "2026-12-22 19:20",
  "days": 2.9,
  "active_days": 4,
  "code_lines": "3,4xx",
  "versions": 7,
  "feedback": "27",
  "tool_calls": "1,002",
  "extra": [
    { "label": "次代码提交", "value": "3" },
    { "label": "个源文件", "value": "18" }
  ],
  "releases": [ { "version": "0.5.0", "versionCode": 15, "date": "...", "note": "..." } ],
  "caliber": { "...": "每项指标的统计口径说明" }
}
```

raw 地址：`https://raw.githubusercontent.com/ODDSTEP/LyricForge-dev-stats/main/dev_stats.json`

## 相关仓库

- 主项目：[ODDSTEP/LyricForge](https://github.com/ODDSTEP/LyricForge)
- 风格参考项目：[ODDSTEP/SmartisanMusic-Revived](https://github.com/ODDSTEP/SmartisanMusic-Revived)
- 同款数据仓库参考：[ODDSTEP/ColorStudio-dev-stats](https://github.com/ODDSTEP/ColorStudio-dev-stats)
