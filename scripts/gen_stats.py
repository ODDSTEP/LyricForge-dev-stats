#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
歌词工坊 LyricForge · 开发统计生成脚本

从 LyricForge 仓库的 git 历史、Kotlin 源码、交付版本与本机开发会话记录计算统计数据，写入：
  - dev_stats.json     统计 JSON（供外部页面 / App 拉取）
  - CHANGELOG.md       逐版本开发记录
  - README.md          STATS 标记之间的统计卡片（自动更新）
  - index.html         独立数据页（数字内联，可直接打开，也可放 GitHub Pages）
  - history.json       每次同步的历史快照（追加 / 同值仅更新时间）

用法：
  python3 scripts/gen_stats.py --repo ../LyricForge [--session <会话.jsonl>] [--out .]

无第三方依赖，只用 Python 3 标准库。
"""
import argparse
import datetime
import json
import os
import re
import subprocess

PROJECT = "歌词工坊 LyricForge"
REPO_URL = "https://github.com/ODDSTEP/LyricForge"
STATS_REPO_URL = "https://github.com/ODDSTEP/LyricForge-dev-stats"
PAGE_URL = "https://oddstep.github.io/LyricForge-dev-stats/"
STARTED_AT = "2026-12-19 22:21"   # 首次需求沟通时间（本会话第一条用户消息）
TZ8 = datetime.timezone(datetime.timedelta(hours=8))


def now_local():
    return datetime.datetime.now(TZ8).replace(tzinfo=None)


def sh(args, cwd):
    return subprocess.check_output(args, cwd=cwd, text=True, errors="replace",
                                   stderr=subprocess.DEVNULL)


def git_commits(repo):
    sep = "\x1f"
    rec = "\x1e"
    out = sh(["git", "log", "--reverse", "--date=format:%Y-%m-%d %H:%M",
              "--format=%H{0}%h{0}%ad{0}%s{0}%b{1}".format(sep, rec)], repo)
    commits = []
    for chunk in out.split(rec):
        chunk = chunk.strip("\n")
        if not chunk.strip():
            continue
        parts = chunk.split(sep)
        if len(parts) < 4:
            continue
        h, short, date, subject = (p.strip() for p in parts[:4])
        body = parts[4].strip() if len(parts) > 4 else ""
        ver = ""
        code = ""
        try:
            gradle = sh(["git", "show", h + ":app/build.gradle.kts"], repo)
            m = re.search(r'versionCode\s*=\s*(\d+)', gradle)
            code = m.group(1) if m else ""
            m = re.search(r'versionName\s*=\s*"([^"]+)"', gradle)
            ver = m.group(1) if m else ""
        except Exception:
            pass
        commits.append({
            "hash": short, "full": h, "date": date, "subject": subject,
            "body": body, "version": ver, "version_code": code,
        })
    return commits


def kotlin_stats(repo):
    main_lines = 0
    main_files = 0
    base = os.path.join(repo, "app", "src", "main", "java")
    for root, _dirs, names in os.walk(base):
        for n in names:
            if n.endswith(".kt"):
                main_files += 1
                with open(os.path.join(root, n), "r", encoding="utf-8", errors="replace") as f:
                    main_lines += f.read().count("\n")
    test_lines = 0
    test_files = 0
    tests = 0
    tbase = os.path.join(repo, "app", "src", "test", "java")
    for root, _dirs, names in os.walk(tbase):
        for n in names:
            if n.endswith(".kt"):
                test_files += 1
                with open(os.path.join(root, n), "r", encoding="utf-8", errors="replace") as f:
                    text = f.read()
                test_lines += text.count("\n")
                tests += len(re.findall(r"@Test\b", text))
    res_files = 0
    rbase = os.path.join(repo, "app", "src", "main", "res")
    for _root, _dirs, names in os.walk(rbase):
        res_files += len(names)
    return {
        "main_lines": main_lines, "main_files": main_files,
        "test_lines": test_lines, "test_files": test_files, "tests": tests,
        "res_files": res_files,
    }


def parse_session(path, start_epoch):
    """统计项目期间的真实用户发言数、工具调用次数、交流字数、活跃日期。"""
    feedback = 0
    tool_calls = 0
    chars = 0
    days = set()
    seen = set()
    if not path or not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            ts = d.get("timestamp", 0) or 0
            if ts / 1000.0 < start_epoch:
                continue
            t = d.get("type")
            if t == "function_call":
                tool_calls += 1
                continue
            if t != "message":
                continue
            role = d.get("role")
            text = ""
            for c in d.get("content", []) or []:
                if isinstance(c, dict) and c.get("type") in ("input_text", "output_text"):
                    text += c.get("text", "") or ""
            if not text.strip():
                continue
            if role == "user":
                clean = re.sub(r"<system-reminder.*?</system-reminder>", "", text, flags=re.S).strip()
                clean = re.sub(r'^\{"providerData".*?"text":"', "", clean, flags=re.S).strip()
                if not clean or clean.startswith("<task-notification") or clean.startswith("<cb_summary"):
                    continue
                key = clean[:120]
                if key in seen:
                    continue
                seen.add(key)
                feedback += 1
                dt = datetime.datetime.fromtimestamp(ts / 1000.0, TZ8)
                days.add(dt.strftime("%Y-%m-%d"))
                chars += len(clean)
            elif role == "assistant":
                chars += len(text)
    return {"feedback": feedback, "tool_calls": tool_calls, "chars": chars,
            "days": sorted(days)}


def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)) or (0,)


def collect_releases(repo, deliver_dir, releases_file, commits):
    """交付版本清单：releases.json（人工登记说明） + git 版本 + 交付 APK 文件名。"""
    by_ver = {}
    if releases_file and os.path.exists(releases_file):
        try:
            with open(releases_file, "r", encoding="utf-8") as f:
                for r in json.load(f):
                    v = str(r.get("version", "")).strip()
                    if v:
                        by_ver[v] = {
                            "version": v,
                            "versionCode": int(r.get("versionCode", 0) or 0),
                            "date": r.get("date", ""),
                            "note": r.get("note", ""),
                        }
        except Exception:
            pass
    for c in commits:
        v = c.get("version", "")
        if v and v not in by_ver:
            by_ver[v] = {
                "version": v,
                "versionCode": int(c.get("version_code") or 0),
                "date": c.get("date", ""),
                "note": c.get("subject", ""),
            }
    if deliver_dir and os.path.isdir(deliver_dir):
        for name in os.listdir(deliver_dir):
            m = re.match(r"LyricForge-v([0-9.]+)\.apk$", name)
            if not m:
                continue
            v = m.group(1)
            if v in by_ver:
                continue
            mt = datetime.datetime.fromtimestamp(
                os.path.getmtime(os.path.join(deliver_dir, name)), TZ8)
            by_ver[v] = {
                "version": v, "versionCode": 0,
                "date": mt.strftime("%Y-%m-%d %H:%M"), "note": "交付包",
            }
    return sorted(by_ver.values(), key=lambda r: vtuple(r["version"]))


def fmt(n):
    return f"{int(n):,}"


def build_stats(args, now):
    repo = args.repo
    commits = git_commits(repo)
    if not commits:
        raise SystemExit("仓库没有提交记录")
    started_at = args.started_at
    start = datetime.datetime.strptime(started_at, "%Y-%m-%d %H:%M")
    start_epoch = start.replace(tzinfo=TZ8).timestamp()
    days = round((now - start).total_seconds() / 86400.0, 1)

    prev = {}
    prev_path = os.path.join(args.out, "dev_stats.json")
    if os.path.exists(prev_path):
        try:
            with open(prev_path, "r", encoding="utf-8") as f:
                prev = json.load(f)
        except Exception:
            prev = {}

    sess = None if args.no_session else parse_session(args.session, start_epoch)
    if sess and sess["feedback"] > 0:
        feedback = sess["feedback"]
        tool_calls = sess["tool_calls"]
        chars = sess["chars"]
        active_list = sess["days"]
        have_session = True
    else:
        # 无会话（如定时工作流）：沿用上次统计，避免把会话指标清零
        feedback = int(str(prev.get("feedback", "0")).replace(",", "") or 0)
        tool_calls = int(str(prev.get("tool_calls", "0")).replace(",", "") or 0)
        chars = int(str(prev.get("chars", "0")).replace(",", "") or 0)
        active_list = prev.get("active_dates") or sorted({c["date"][:10] for c in commits})
        have_session = False

    ks = kotlin_stats(repo)
    releases = collect_releases(repo, args.deliver_dir, os.path.join(args.out, "releases.json"), commits)
    last_ver = releases[-1]["version"] if releases else (
        commits[-1].get("version") or "-")
    first_ver = releases[0]["version"] if releases else (
        commits[0].get("version") or "-")
    last_code = releases[-1]["versionCode"] if releases else 0

    extra = [
        {"label": "次代码提交", "value": fmt(len(commits))},
        {"label": "个源文件", "value": str(ks["main_files"])},
        {"label": "个单元测试", "value": str(ks["tests"])},
        {"label": "个资源文件", "value": str(ks["res_files"])},
    ]
    if chars > 0:
        extra.append({"label": "万字交流", "value": f"{chars / 10000:.1f}"})

    stats = {
        "version": 1,
        "updated": now.strftime("%Y-%m-%d %H:%M"),
        "source": "LyricForge 仓库 git 历史 + Kotlin 源码 + 交付版本 + 本机开发会话记录"
                  "（由 scripts/gen_stats.py 生成，可复现）",
        "project": PROJECT,
        "repo": REPO_URL,
        "stats_repo": STATS_REPO_URL,
        "page": PAGE_URL,
        "started_at": started_at,
        "last_version": last_ver,
        "days": days,
        "active_days": len(active_list),
        "active_dates": active_list,
        "code_lines": fmt(ks["main_lines"]),
        "versions": len(releases),
        "feedback": str(feedback),
        "tool_calls": fmt(tool_calls),
        "chars": str(chars),
        "extra": extra,
        "releases": releases,
        "caliber": {
            "days": f"首次需求沟通 {started_at} 至本文件 updated 时刻",
            "active_days": "有用户真实发言的自然日数（" + " / ".join(a[5:] for a in active_list) + "）",
            "code_lines": f"app/src/main/java 下 .kt 源文件实测行数（wc -l 口径，不含资源与脚本；"
                          f"当前 {ks['main_files']} 个文件 {fmt(ks['main_lines'])} 行；"
                          f"测试另有 {ks['test_files']} 个文件 {ks['test_lines']} 行）",
            "versions": f"交付版本数量（v{first_ver} → v{last_ver}，共 {len(releases)} 个；"
                        f"最新 versionCode {last_code}），来源 releases.json + git 版本号 + 交付包",
            "feedback": "开发会话中项目期间用户真实发言条数（已剔除系统注入、任务通知、会话摘要，按前 120 字去重）",
            "tool_calls": "开发会话中项目开始后的工具调用（function_call）次数",
            "commits": f"LyricForge 仓库全部提交数（{len(commits)} 次）",
            "tests": f"app/src/test 下 @Test 数量（{ks['tests']} 个）",
            "note": "数字来自可复现静态统计，不估算、不冒充真机验证；"
                    "每次同步 LyricForge 后重新运行 scripts/gen_stats.py 即可更新。"
                    + ("" if have_session else " 本次未传 --session，会话类指标沿用上次快照。"),
        },
    }
    return stats, commits, releases


def write_changelog(commits, releases, out_dir):
    rel_by_ver = {r["version"]: r for r in releases}
    lines = []
    lines.append("# 歌词工坊 LyricForge · 开发记录")
    lines.append("")
    lines.append("> 本文件由 `scripts/gen_stats.py` 根据 LyricForge 仓库的 git 历史自动生成，"
                 "每次同步统计仓库时更新。")
    lines.append("")
    lines.append("## 交付版本时间线")
    lines.append("")
    lines.append("| 版本 | versionCode | 时间 | 说明 |")
    lines.append("| --- | :---: | --- | --- |")
    for r in releases:
        lines.append(f"| v{r['version']} | {r['versionCode'] or '-'} | {r['date']} | {r['note']} |")
    lines.append("")
    lines.append("## 逐次提交明细")
    lines.append("")
    for c in commits:
        ver = c.get("version") or ""
        head = f"### {c['date']} · {('v' + ver) if ver else '初始化'} · `{c['hash']}`"
        lines.append(head)
        lines.append("")
        lines.append(c["subject"])
        lines.append("")
        body = c["body"].strip()
        if body:
            for b in body.splitlines():
                b = b.strip()
                if not b:
                    continue
                if b.startswith("- "):
                    lines.append(b)
                else:
                    lines.append("- " + b)
            lines.append("")
    with open(os.path.join(out_dir, "CHANGELOG.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip() + "\n")


def stats_table(stats):
    lines = []
    lines.append("| 指标 | 数值 | 口径 |")
    lines.append("| --- | ---: | --- |")
    lines.append(f"| 跨度天数 | {stats['days']} 天 | 首次需求沟通至本次同步 |")
    lines.append(f"| 实际开发天数 | {stats['active_days']} 天 | 有真实用户发言的日期数 |")
    lines.append(f"| 代码行数 | {stats['code_lines']} 行 | app/src/main/java 下 .kt 源文件 wc -l |")
    lines.append(f"| 交付版本 | {stats['versions']} 个 | v{stats['releases'][0]['version']} → v{stats['last_version']} |")
    lines.append(f"| 需求沟通 | {stats['feedback']} 条 | 会话中真实用户发言（去重） |")
    lines.append(f"| 工具调用 | {stats['tool_calls']} 次 | 会话中 function_call 次数 |")
    for e in stats["extra"]:
        lines.append(f"| {e['label']} | {e['value']} | 可复现静态统计 |")
    lines.append("")
    lines.append("数据同步时间：**" + stats["updated"] + "**")
    return "\n".join(lines)


def update_readme(stats, out_dir):
    path = os.path.join(out_dir, "README.md")
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    block = "<!-- STATS:START -->\n" + stats_table(stats) + "\n<!-- STATS:END -->"
    if "<!-- STATS:START -->" in text and "<!-- STATS:END -->" in text:
        text = re.sub(r"<!-- STATS:START -->.*?<!-- STATS:END -->", block, text, flags=re.S)
    else:
        text = text.rstrip() + "\n\n" + block + "\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def write_index(stats, history, out_dir):
    html = (PAGE_TEMPLATE
            .replace("__STATS_JSON__", json.dumps(stats, ensure_ascii=False))
            .replace("__HISTORY_JSON__", json.dumps(history, ensure_ascii=False))
            .replace("__UPDATED__", stats["updated"])
            .replace("__PAGE_URL__", PAGE_URL)
            .replace("__REPO_URL__", REPO_URL)
            .replace("__STATS_REPO_URL__", STATS_REPO_URL))
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)


def append_history(stats, out_dir):
    path = os.path.join(out_dir, "history.json")
    hist = []
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                hist = json.load(f)
        except Exception:
            hist = []
    entry = {
        "updated": stats["updated"],
        "days": stats["days"],
        "active_days": stats["active_days"],
        "code_lines": stats["code_lines"],
        "versions": stats["versions"],
        "feedback": stats["feedback"],
        "tool_calls": stats["tool_calls"],
    }
    key_fields = ("code_lines", "versions", "feedback", "tool_calls", "active_days")
    if hist and all(hist[-1].get(k) == entry[k] for k in key_fields):
        hist[-1] = entry
    else:
        hist.append(entry)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return hist


PAGE_TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>歌词工坊 LyricForge · 开发数据</title>
<style>
  :root {
    --paper:#f8f7f3; --ink:#353539; --muted:#8b8d91; --line:#e9e9e9;
    --card:#ffffff; --red:#c14352; --red2:#e64040; --blue:#4a69b3;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; color: var(--ink);
    background:
      repeating-linear-gradient(90deg, rgba(0,0,0,.012) 0 14px, rgba(0,0,0,.025) 14px 15px),
      var(--paper);
    font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif;
  }
  .wrap { max-width: 900px; margin: 0 auto; padding: 34px 18px 46px; }
  header { display: flex; align-items: center; gap: 16px; margin-bottom: 26px; }
  header img { width: 64px; height: 64px; object-fit: contain; }
  h1 { margin: 0 0 5px; font-size: 26px; letter-spacing: .5px; }
  .sub { color: var(--muted); font-size: 14px; }
  .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
  .card {
    background: var(--card); border-radius: 10px; padding: 20px 18px 17px;
    border: 1px solid rgba(0,0,0,.08);
    box-shadow: 0 2px 10px rgba(0,0,0,.05);
    position: relative; overflow: hidden;
  }
  .card::before {
    content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 3px;
    background: var(--red2);
  }
  .num { color: var(--ink); font-size: 38px; font-weight: 700; line-height: 1.1; }
  .label { color: var(--muted); font-size: 14px; margin-top: 9px; }
  .extra { margin-top: 16px; display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; }
  .mini {
    background: var(--card); border-radius: 10px; padding: 13px 15px;
    border: 1px solid rgba(0,0,0,.07); box-shadow: 0 1px 5px rgba(0,0,0,.04);
  }
  .mini b { display: block; color: var(--blue); font-size: 21px; }
  .mini span { color: var(--muted); font-size: 13px; }
  h2 { font-size: 16px; margin: 30px 0 10px; color: var(--ink); font-weight: 700; }
  section.box {
    background: var(--card); border-radius: 10px; border: 1px solid rgba(0,0,0,.08);
    box-shadow: 0 2px 10px rgba(0,0,0,.05); padding: 6px 18px 8px;
  }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { text-align: left; padding: 10px 4px; border-bottom: 0.67px solid var(--line); }
  tr:last-child td { border-bottom: none; }
  th { color: var(--muted); font-weight: 500; font-size: 12px; }
  td b { font-weight: 600; }
  .tag { display: inline-block; font-size: 11px; color: var(--red); background: #fbecec; padding: 1px 6px; border-radius: 3px; }
  .foot {
    display: flex; flex-wrap: wrap; gap: 12px; justify-content: space-between; align-items: center;
    margin-top: 26px; color: var(--muted); font-size: 13px;
  }
  a { color: var(--blue); text-decoration: none; }
  a:hover { text-decoration: underline; }
  .refresh { color: var(--blue); background: none; border: none; font-size: 14px; cursor: pointer; padding: 4px 6px; }
  details { margin-top: 22px; background: var(--card); border-radius: 10px; padding: 12px 18px; border: 1px solid rgba(0,0,0,.08); }
  summary { cursor: pointer; color: var(--blue); font-size: 14px; }
  pre { white-space: pre-wrap; color: #555; font-size: 12.5px; line-height: 1.75; margin: 10px 0 4px; }
  .links { margin-top: 14px; font-size: 13px; color: var(--muted); }
  .links a { margin-right: 14px; }
  @media (max-width: 620px) {
    .grid { grid-template-columns: repeat(2, 1fr); }
    .num { font-size: 30px; }
    header img { width: 52px; height: 52px; }
    h1 { font-size: 22px; }
  }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <img src="assets/icon.png" alt="歌词工坊">
    <div>
      <h1>这些数字背后的努力</h1>
      <div class="sub">歌词工坊 LyricForge · 开发数据</div>
    </div>
  </header>

  <div class="grid" id="grid">
    <div class="card"><div class="num">-</div><div class="label">跨度天数</div></div>
    <div class="card"><div class="num">-</div><div class="label">实际开发天数</div></div>
    <div class="card"><div class="num">-</div><div class="label">行 Kotlin 代码</div></div>
    <div class="card"><div class="num">-</div><div class="label">个交付版本</div></div>
    <div class="card"><div class="num">-</div><div class="label">条需求沟通</div></div>
    <div class="card"><div class="num">-</div><div class="label">次工具调用</div></div>
  </div>

  <div class="extra" id="extra"></div>

  <h2>交付版本</h2>
  <section class="box">
    <table>
      <thead><tr><th>版本</th><th>versionCode</th><th>时间</th><th>说明</th></tr></thead>
      <tbody id="releases"></tbody>
    </table>
  </section>

  <h2>历史快照</h2>
  <section class="box">
    <table>
      <thead><tr><th>同步时间</th><th>代码行数</th><th>交付版本</th><th>需求沟通</th><th>工具调用</th></tr></thead>
      <tbody id="history"></tbody>
    </table>
  </section>

  <div class="foot">
    <span>数据已同步至 <b id="updated">__UPDATED__</b></span>
    <button class="refresh" onclick="load()">↻ 刷新数据</button>
  </div>

  <div class="links">
    <a href="__REPO_URL__" target="_blank" rel="noopener">主项目 GitHub</a>
    <a href="__STATS_REPO_URL__" target="_blank" rel="noopener">数据仓库</a>
    <a href="dev_stats.json" target="_blank">dev_stats.json</a>
    <a href="CHANGELOG.md" target="_blank">开发记录</a>
  </div>

  <details>
    <summary>统计口径</summary>
    <pre id="caliber"></pre>
  </details>
</div>
<script>
const DEFAULT_STATS = __STATS_JSON__;
const DEFAULT_HISTORY = __HISTORY_JSON__;

function text(el, v) { el.textContent = v == null ? '' : String(v); }

function render(s, hist) {
  const grid = document.querySelectorAll('#grid .card');
  const cards = [
    [String(s.days).replace(/\.0$/, ''), '跨度天数'],
    [s.active_days, '实际开发天数'],
    [s.code_lines, '行 Kotlin 代码'],
    [s.versions, '个交付版本'],
    [s.feedback, '条需求沟通'],
    [s.tool_calls, '次工具调用'],
  ];
  grid.forEach((el, i) => {
    text(el.querySelector('.num'), cards[i][0]);
    text(el.querySelector('.label'), cards[i][1]);
  });

  const extra = document.getElementById('extra');
  extra.innerHTML = '';
  (s.extra || []).forEach(e => {
    const d = document.createElement('div');
    d.className = 'mini';
    const b = document.createElement('b'); text(b, e.value);
    const sp = document.createElement('span'); text(sp, e.label);
    d.appendChild(b); d.appendChild(sp); extra.appendChild(d);
  });

  const rel = document.getElementById('releases');
  rel.innerHTML = '';
  (s.releases || []).slice().reverse().forEach(r => {
    const tr = document.createElement('tr');
    const td1 = document.createElement('td'); const b = document.createElement('b'); text(b, 'v' + r.version); td1.appendChild(b);
    if (r.version === s.last_version) {
      const tag = document.createElement('span'); tag.className = 'tag'; tag.style.marginLeft = '6px'; text(tag, '当前'); td1.appendChild(tag);
    }
    const td2 = document.createElement('td'); text(td2, r.versionCode || '-');
    const td3 = document.createElement('td'); text(td3, r.date || '-');
    const td4 = document.createElement('td'); text(td4, r.note || '');
    tr.appendChild(td1); tr.appendChild(td2); tr.appendChild(td3); tr.appendChild(td4);
    rel.appendChild(tr);
  });

  const hb = document.getElementById('history');
  hb.innerHTML = '';
  (hist || []).slice().reverse().slice(0, 8).forEach(h => {
    const tr = document.createElement('tr');
    [h.updated, h.code_lines, h.versions, h.feedback, h.tool_calls].forEach(v => {
      const td = document.createElement('td'); text(td, v); tr.appendChild(td);
    });
    hb.appendChild(tr);
  });

  text(document.getElementById('updated'), s.updated);
  text(document.getElementById('caliber'), Object.values(s.caliber || {}).join('\n'));
}

function load() {
  fetch('dev_stats.json?t=' + Date.now())
    .then(r => r.json())
    .then(s => {
      return fetch('history.json?t=' + Date.now()).then(r => r.json()).then(h => render(s, h));
    })
    .catch(() => render(DEFAULT_STATS, DEFAULT_HISTORY));
}

render(DEFAULT_STATS, DEFAULT_HISTORY);
</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="生成 LyricForge 开发统计数据")
    ap.add_argument("--repo", default="../LyricForge", help="LyricForge 仓库路径（默认 ../LyricForge）")
    ap.add_argument("--session", default="", help="开发会话 JSONL（可选）")
    ap.add_argument("--no-session", action="store_true", help="忽略会话，会话类指标沿用上次快照")
    ap.add_argument("--deliver-dir", default="../交付", help="交付包目录（可选，缺省 ../交付）")
    ap.add_argument("--out", default=".", help="输出目录（默认当前目录）")
    ap.add_argument("--started-at", default=STARTED_AT, help="首次需求沟通时间 YYYY-MM-DD HH:MM")
    args = ap.parse_args()

    if not os.path.isabs(args.repo) and not os.path.isdir(args.repo):
        cand = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", args.repo)
        if os.path.isdir(cand):
            args.repo = os.path.abspath(cand)
    if args.deliver_dir and not os.path.isdir(args.deliver_dir):
        cand = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", args.deliver_dir)
        args.deliver_dir = os.path.abspath(cand) if os.path.isdir(cand) else ""
    args.out = os.path.abspath(args.out)
    os.makedirs(args.out, exist_ok=True)

    now = now_local()
    stats, commits, releases = build_stats(args, now)
    with open(os.path.join(args.out, "dev_stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
        f.write("\n")
    hist = append_history(stats, args.out)
    write_changelog(commits, releases, args.out)
    update_readme(stats, args.out)
    write_index(stats, hist, args.out)
    print(f"updated={stats['updated']} code_lines={stats['code_lines']} "
          f"versions={stats['versions']} feedback={stats['feedback']} "
          f"tool_calls={stats['tool_calls']} days={stats['days']} active_days={stats['active_days']}")


if __name__ == "__main__":
    main()
