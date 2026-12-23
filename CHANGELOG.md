# 歌词工坊 LyricForge · 开发记录

> 本文件由 `scripts/gen_stats.py` 根据 LyricForge 仓库的 git 历史自动生成，每次同步统计仓库时更新。

## 交付版本时间线

| 版本 | versionCode | 时间 | 说明 |
| --- | :---: | --- | --- |
| v0.4.1 | 6 | 2026-12-20 17:27 | 首次开源 |
| v0.4.5 | 10 | 2026-12-21 23:48 | 崩溃定位版（崩溃报告写公共下载目录） |
| v0.4.6 | 11 | 2026-12-22 00:08 | 修复启动闪退（XML bitmap drawable 改经 Drawable 绘制） |
| v0.4.7 | 12 | 2026-12-22 07:23 | 状态栏避让、列表规格、unknown 元数据兜底 |
| v0.4.8 | 13 | 2026-12-22 07:47 | 修复编辑器空白，列表白底与分组条 |
| v0.4.9 | 14 | 2026-12-22 18:13 | 按 SmartisanMusic-Revived 原版规格逐项对齐（阴影/搜索/列表/卡片） |
| v0.5.0 | 15 | 2026-12-22 19:25 | 摊开的歌词手稿本图标、卡片与工具卡间距终稿 |

## 逐次提交明细

### 2026-12-20 17:27 · v0.4.1 · `0b5f407`

feat: LyricForge 歌词工坊 v0.4.1 首次开源

- 人声分段(VAD) → 区间循环播放 → 手填歌词 → 嵌入歌曲(USLT+SYLT)
- 界面对齐 SmartisanMusic-Revived 视觉体系，支持深色模式
- 单元测试 5/5 通过；APK 见 Releases

### 2026-12-20 17:37 · v0.4.1 · `5fc1e48`

docs: README 改为面向用户的纯项目介绍，移除内部开发内容

### 2026-12-22 19:20 · v0.5.0 · `56773eb`

feat: v0.5.0 歌词本图标、原版规格 UI 与卡片/工具卡整改

- 图标改为摊开的歌词手稿本（透明底五套密度 mipmap，保留全部历史设计稿）
- 按 SmartisanMusic-Revived 源码对齐：顶栏/状态栏同色、title_bar_shadow 投影、10dp 卡片+list_content_item_single_shadow、原版胶囊搜索框、60dp 白底列表行+audio_quality 徽章+btn_more
- 编辑器改为单 LazyColumn：卡片随列表滚走，「歌词区间」stickyHeader 吸顶，去尾部空白
- 卡片四周间距统一 12dp；工具卡按原版设置行重排（17sp 标题 / 13.5sp 说明 / 14sp 操作）
- 修复编辑器底栏吃掉内容区高度导致空白、启动闪退(resource XML painterResource)、unknown 元数据兜底、日志与崩溃报告
- README/AGENTS 登记开发数据仓库
