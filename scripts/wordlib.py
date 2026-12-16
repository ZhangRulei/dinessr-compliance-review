#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
结构化内容审核词库：检索 / 扫描 / 统计 / 维护工具

词库文件: data/word-library.json（三层分级：absolute=绝对违禁词 / high_risk=高风险违规词 / boundary=违规边界类）
每个词条字段: word(主词) aliases(变体) layer(层) category(类别) level(严重/中/低)
              sources(规则来源平台) consequence(处罚后果) note(语境要点) replacement(合规替换)

用法:
    python wordlib.py search --word 加微信                # 按词条模糊检索
    python wordlib.py search --layer absolute             # 按层检索
    python wordlib.py search --level 严重                 # 按违规等级检索
    python wordlib.py search --category 站外导流          # 按类别检索
    python wordlib.py search --platform 抖音              # 按来源平台检索
    python wordlib.py search --word 最低价 --layer boundary   # 组合过滤（AND）
    python wordlib.py scan <文件路径|直接文本>            # 用结构化词库扫描文本
    python wordlib.py stats                               # 词库统计概览
    python wordlib.py add <新词条.json文件路径>           # 合并新增词条（word+category去重）
    python wordlib.py validate                            # 校验词库结构完整性

退出码: search无结果/scan命中/校验失败返回 1，其余 0。
"""

import json
import os
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
LIB_PATH = SCRIPT_DIR.parent / "data" / "word-library.json"

LAYER_NAMES = {
    "absolute": "绝对违禁词",
    "high_risk": "高风险违规词",
    "boundary": "违规边界类",
}
VALID_LAYERS = set(LAYER_NAMES)
VALID_LEVELS = {"严重", "中", "低"}
REQUIRED_FIELDS = ["word", "layer", "category", "level", "sources", "consequence"]
CAPTION_SUFFIXES = {".srt", ".vtt"}


def normalize_path(p: str) -> str:
    """跨环境路径归一化：Git Bash 会把 Windows 路径转成 /d/xxx POSIX 形式，
    Windows Python 的 Path 不认 /d/ 前缀。此处还原为 D:/xxx。"""
    if os.name == "nt" and isinstance(p, str):
        m = re.match(r"^/([a-zA-Z])/(.*)$", p)
        if m:
            return f"{m.group(1).upper()}:/{m.group(2)}"
    return p


def strip_captions(text: str, suffix: str) -> str:
    """剥离字幕文件（srt/vtt）的时间轴、序号与标签，只保留对白文本行。"""
    lines = text.splitlines()
    cleaned = []
    block = []
    i = 0
    while i < len(lines):
        raw = lines[i].strip()
        if not raw or re.fullmatch(r"\d+", raw) or "-->" in raw:
            if block:
                cleaned.append("".join(block))
                block = []
            i += 1
            continue
        text = re.sub(r"<[^>]+>", "", raw)
        text = re.sub(r"\{\{[^}]+\}\}", "", text)
        text = text.strip()
        if text:
            block.append(text)
        i += 1
    if block:
        cleaned.append("".join(block))
    if suffix == ".vtt":
        cleaned = [ln for ln in cleaned if not re.match(r"^(WEBVTT|NOTE|STYLE|REGION)\b", ln)]
    return "\n".join(cleaned)


def load_library(path: Path = LIB_PATH) -> dict:
    if not path.exists():
        print(f"错误: 词库文件不存在: {path}", file=sys.stderr)
        sys.exit(2)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"错误: 词库 JSON 解析失败: {e}", file=sys.stderr)
        sys.exit(2)


def iter_terms(entry: dict):
    """展开词条主词 + 别名，返回 (词, 是否主词)"""
    yield entry["word"], True
    for a in entry.get("aliases", []) or []:
        if isinstance(a, str) and a.strip():
            yield a.strip(), False


def print_entry(idx: int, e: dict):
    layer_name = LAYER_NAMES.get(e["layer"], e["layer"])
    print(f"[{idx}] {e['word']}  ({layer_name} / {e['category']} / 等级:{e['level']})")
    if e.get("aliases"):
        print(f"    变体: {'、'.join(e['aliases'])}")
    print(f"    来源: {'、'.join(e['sources'])}")
    print(f"    后果: {e['consequence']}")
    if e.get("note"):
        print(f"    要点: {e['note']}")
    if e.get("replacement"):
        print(f"    合规替换: {e['replacement']}")


def cmd_search(args):
    opts = {}
    i = 0
    while i < len(args):
        key = args[i].lstrip("-").replace("-", "_")
        if key in ("word", "layer", "level", "category", "platform") and i + 1 < len(args):
            opts[key] = args[i + 1]
            i += 2
        else:
            i += 1

    lib = load_library()
    entries = lib["entries"]
    layer_input = opts.get("layer", "")
    # 支持"绝对违禁词"中文或英文 key 两种输入
    layer_key = None
    if layer_input:
        layer_key = layer_input if layer_input in VALID_LAYERS else next(
            (k for k, v in LAYER_NAMES.items() if v == layer_input), None)
        if layer_key is None:
            print(f"错误: 未知层级 '{layer_input}'，可选: {'/'.join(LAYER_NAMES.values())} 或 absolute/high_risk/boundary",
                  file=sys.stderr)
            sys.exit(2)

    results = []
    for e in entries:
        if layer_key and e["layer"] != layer_key:
            continue
        if opts.get("level") and e["level"] != opts["level"]:
            continue
        if opts.get("category") and opts["category"] not in e["category"]:
            continue
        if opts.get("platform") and not any(
            opts["platform"] in s for s in e["sources"]
        ):
            continue
        if opts.get("word"):
            kw = opts["word"]
            if not (kw in e["word"]
                    or any(kw in a for a in e.get("aliases", []) if isinstance(a, str))
                    or kw in e["category"]):
                continue
        results.append(e)

    if not results:
        print("✓ 未找到匹配词条（可运行 stats 查看词库概览）")
        return 1
    print(f"共匹配 {len(results)} 个词条:\n")
    for idx, e in enumerate(results, 1):
        print_entry(idx, e)
    return 0


def cmd_scan(args):
    if not args:
        print("用法: wordlib.py scan <文件路径|直接文本>", file=sys.stderr)
        sys.exit(2)
    first = normalize_path(args[0])
    if first and Path(first).is_file():
        suffix = Path(first).suffix.lower()
        try:
            text = Path(first).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError) as e:
            print(f"错误: 读取文件失败 {first}: {e}", file=sys.stderr)
            sys.exit(2)
        if suffix in CAPTION_SUFFIXES:
            text = strip_captions(text, suffix)
            source = f"字幕文件 {first}（已剥离时间轴）"
        else:
            source = first
    else:
        text = " ".join(args)
        source = "命令行文本"

    lib = load_library()
    entries = lib["entries"]
    hits = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        line_hits = []
        for e in entries:
            for term, is_main in iter_terms(e):
                if len(term) < 2:
                    continue
                if term in line:
                    line_hits.append((lineno, e, term, line.strip()[:50]))
        # 去重: 同行内若命中词是另一命中词的子串，只保留更具体的那个
        # (如"加V"并入"加V信"、"最低价"并入"全网最低价")
        kept = []
        for h in line_hits:
            term = h[2]
            if any(term != h2[2] and term in h2[2] for h2 in line_hits):
                continue
            kept.append(h)
        hits.extend(kept)

    if not hits:
        total = sum(1 for e in entries for _ in iter_terms(e))
        print(f"✓ 未命中违规词（词库 {len(entries)} 词条 / {total} 检索项，来源: {source}）")
        return 0

    level_weight = {"严重": 0, "中": 1, "低": 2}
    hits.sort(key=lambda h: (level_weight.get(h[1]["level"], 3), h[0]))

    print(f"⚠ 命中 {len(hits)} 处（来源: {source}），按违规等级排序:\n")
    print(f"{'等级':<5}{'层级':<7}{'类别':<10}{'命中词':<14}行号 上下文")
    print("-" * 88)
    for lineno, e, term, ctx in hits:
        print(f"{e['level']:<5}{LAYER_NAMES[e['layer']]:<7}{e['category'][:9]:<10}{term:<13}{lineno:<5}{ctx}")

    # 分级汇总
    from collections import Counter
    lv = Counter(e["level"] for _, e, _, _ in hits)
    ly = Counter(LAYER_NAMES[e["layer"]] for _, e, _, _ in hits)
    print("\n等级汇总: " + "，".join(f"{k} {v} 处" for k, v in lv.most_common()))
    print("层级汇总: " + "，".join(f"{k} {v} 处" for k, v in ly.most_common()))

    # 严重级词条给出后果与替换
    severe = [(e, t) for _, e, t, _ in hits if e["level"] == "严重"]
    if severe:
        print("\n🔴 严重级命中详情（必须修改后发布）:")
        seen = set()
        for e, t in severe:
            if e["word"] in seen:
                continue
            seen.add(e["word"])
            print(f"  · {t} → {e['consequence']}")
            if e.get("replacement"):
                print(f"    合规替换: {e['replacement']}")
    return 1


def cmd_stats(args):
    lib = load_library()
    entries = lib["entries"]
    terms = sum(1 for e in entries for _ in iter_terms(e))
    print(f"词库: {lib['meta']['name']}  版本: {lib['meta']['schema_version']}  "
          f"更新: {lib['meta']['updated_at']}")
    print(f"词条总数: {len(entries)}（含别名变体共 {terms} 个检索项）\n")

    from collections import Counter
    by_layer = Counter(LAYER_NAMES[e["layer"]] for e in entries)
    print("按层级:")
    for k, v in by_layer.most_common():
        print(f"  {k}: {v} 词条")
    by_level = Counter(e["level"] for e in entries)
    print("\n按违规等级:")
    for k in ("严重", "中", "低"):
        print(f"  {k}: {by_level.get(k, 0)} 词条")
    by_cat = Counter(e["category"] for e in entries)
    print(f"\n按类别（共 {len(by_cat)} 类）:")
    for k, v in by_cat.most_common():
        print(f"  {k}: {v}")
    plat = Counter(s for e in entries for s in e["sources"])
    print(f"\n涉及平台（共 {len(plat)} 个）:")
    print("  " + "，".join(f"{k}({v})" for k, v in plat.most_common()))
    print("\n最近更新:")
    for log in lib["meta"].get("update_log", [])[-3:]:
        print(f"  {log.get('date')}: {log.get('note')}")
    return 0


def cmd_add(args):
    if not args:
        print("用法: wordlib.py add <新词条.json文件路径>\n"
              "JSON 格式: {\"entries\": [ {word, aliases, layer, category, level, sources, consequence, note, replacement}, ... ]}",
              file=sys.stderr)
        sys.exit(2)
    src = Path(normalize_path(args[0]))
    if not src.exists():
        print(f"错误: 新词条文件不存在: {src}", file=sys.stderr)
        sys.exit(2)
    try:
        patch = json.loads(src.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"错误: 新词条 JSON 解析失败: {e}", file=sys.stderr)
        sys.exit(2)
    new_entries = patch.get("entries") or (patch if isinstance(patch, list) else [])

    lib = load_library()
    existing = {(e["word"], e["category"]) for e in lib["entries"]}

    added, rejected = [], []
    for e in new_entries:
        missing = [f for f in REQUIRED_FIELDS if f not in e or not e[f]]
        if missing:
            rejected.append((e.get("word", "?"), f"缺少必填字段: {','.join(missing)}"))
            continue
        if e["layer"] not in VALID_LAYERS:
            rejected.append((e["word"], f"layer 非法: {e['layer']}"))
            continue
        if e["level"] not in VALID_LEVELS:
            rejected.append((e["word"], f"level 非法: {e['level']}"))
            continue
        if (e["word"], e["category"]) in existing:
            rejected.append((e["word"], "与现有词条 word+category 重复"))
            continue
        e.setdefault("aliases", [])
        e.setdefault("note", "")
        e.setdefault("replacement", "")
        lib["entries"].append(e)
        existing.add((e["word"], e["category"]))
        added.append(e["word"])

    if added:
        import datetime
        today = datetime.date.today().isoformat()
        lib["meta"]["updated_at"] = today
        lib["meta"].setdefault("update_log", []).append(
            {"date": today, "note": f"新增 {len(added)} 个词条: {'、'.join(added[:10])}"
             + ("..." if len(added) > 10 else "")}
        )
        LIB_PATH.write_text(json.dumps(lib, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"✓ 已合并新增 {len(added)} 个词条: {'、'.join(added)}")
    if rejected:
        print(f"✗ 拒绝 {len(rejected)} 个词条:")
        for w, why in rejected:
            print(f"  · {w}: {why}")
    return 0 if not rejected else 1


def cmd_validate(args):
    lib = load_library()
    entries = lib["entries"]
    problems = []
    words = {}
    for i, e in enumerate(entries):
        for f in REQUIRED_FIELDS:
            if f not in e or not e[f]:
                problems.append(f"词条#{i + 1}({e.get('word', '?')}): 缺少/为空字段 {f}")
        if e.get("layer") not in VALID_LAYERS:
            problems.append(f"词条#{i + 1}({e.get('word', '?')}): layer 非法 {e.get('layer')}")
        if e.get("level") not in VALID_LEVELS:
            problems.append(f"词条#{i + 1}({e.get('word', '?')}): level 非法 {e.get('level')}")
        if not isinstance(e.get("sources", []), list):
            problems.append(f"词条#{i + 1}({e.get('word', '?')}): sources 应为数组")
        for a in e.get("aliases", []) or []:
            if not isinstance(a, str):
                problems.append(f"词条#{i + 1}({e.get('word', '?')}): alias 非字符串 {a!r}")
        key = (e.get("word"), e.get("category"))
        words.setdefault(key, 0)
        words[key] += 1
    for (w, c), n in words.items():
        if n > 1:
            problems.append(f"词条重复 (word={w}, category={c}) 出现 {n} 次")

    if problems:
        print(f"✗ 校验发现 {len(problems)} 个问题:")
        for p in problems:
            print(f"  · {p}")
        return 1
    terms = sum(1 for e in entries for _ in iter_terms(e))
    print(f"✓ 词库校验通过: {len(entries)} 词条 / {terms} 检索项，字段完整，无重复词条")
    return 0


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    cmd, args = sys.argv[1], sys.argv[2:]
    handler = {
        "search": cmd_search, "scan": cmd_scan, "stats": cmd_stats,
        "add": cmd_add, "validate": cmd_validate,
    }.get(cmd)
    if handler is None:
        print(f"错误: 未知子命令 '{cmd}'，可选: search / scan / stats / add / validate", file=sys.stderr)
        sys.exit(2)
    sys.exit(handler(args) or 0)


if __name__ == "__main__":
    main()
