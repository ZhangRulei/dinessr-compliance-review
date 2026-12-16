#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
违禁词自动扫描脚本（内容合规审核技能配套）

用法:
    python scan_banned_words.py <文件路径>
    python scan_banned_words.py "直接传入文本"
    echo "文本" | python scan_banned_words.py

可选参数:
    --words-file <path>   指定违禁词库文件（.json 结构化词库或 .md 词表）
                          默认优先加载 data/word-library.json，缺失时回退 references/banned-words.md
    --layer absolute|high_risk|boundary   只按指定层级扫描（默认全层级）
    --level 严重|中|低     只扫描指定等级及以上（默认全部）

输出:
    命中词清单（行号 | 等级 | 层级/类别 | 命中词 | 上下文），并按等级、类别汇总计数。
    严重级命中附处罚后果与合规替换建议。
    退出码: 0=未命中; 1=命中（便于脚本自动化判断）。

说明:
    结构化词库（data/word-library.json）为唯一维护入口，词条含违规等级、来源平台、
    处罚后果等字段，可用 scripts/wordlib.py 进行检索与增补维护。
    Markdown 词表仅在 JSON 词库缺失时作兜底，此时不区分违规等级。
    命中即提示高危，最终定级需结合语境复核（商业推广 vs 日常闲聊）。
"""

import json
import os
import re
import sys
from pathlib import Path

LAYER_NAMES = {
    "absolute": "绝对违禁词",
    "high_risk": "高风险违规词",
    "boundary": "违规边界类",
}
LEVEL_WEIGHT = {"严重": 0, "中": 1, "低": 2}
CAPTION_SUFFIXES = {".srt", ".vtt"}  # 字幕文件：自动剥离时间轴与标签后扫描


def normalize_path(p: str) -> str:
    """跨环境路径归一化：Git Bash 会把 Windows 路径转成 /d/xxx POSIX 形式，
    Windows Python 的 Path 不认 /d/ 前缀。此处还原为 D:/xxx。"""
    if os.name == "nt" and isinstance(p, str):
        m = re.match(r"^/([a-zA-Z])/(.*)$", p)
        if m:
            return f"{m.group(1).upper()}:/{m.group(2)}"
    return p


def strip_captions(text: str, suffix: str) -> str:
    """剥离字幕文件（srt/vtt）的时间轴、序号与标签，只保留对白文本行。
    同时将多行对白按字幕块合并为单行，避免跨行拆词漏检。"""
    lines = text.splitlines()
    cleaned = []
    block = []
    i = 0
    while i < len(lines):
        raw = lines[i].strip()
        # 跳过空行 / 纯序号行（1, 2, 3...）/ 时间轴行（含 --> ）
        if not raw or re.fullmatch(r"\d+", raw) or "-->" in raw:
            if block:
                cleaned.append("".join(block))
                block = []
            i += 1
            continue
        # 剥离 HTML 标签 <i> </i> <c> 等 与 VTT 样式头
        text = re.sub(r"<[^>]+>", "", raw)
        text = re.sub(r"\{\{[^}]+\}\}", "", text)
        text = text.strip()
        if text:
            block.append(text)
        i += 1
    if block:
        cleaned.append("".join(block))
    if suffix == ".vtt":
        # VTT 文件头（WEBVTT / NOTE 说明行）需剔除
        cleaned = [ln for ln in cleaned if not re.match(r"^(WEBVTT|NOTE|STYLE|REGION)\b", ln)]
    return "\n".join(cleaned)


def read_input_text(args) -> tuple:
    """统一输入处理，返回 (text, source)。
    优先级: 命令行指定文件 > 命令行文本 > stdin；空参数且无 stdin 时返回 (None, None) 由调用方打印帮助。"""
    if not args:
        if sys.stdin.isatty():
            return None, None  # 交互终端无输入 → 打印帮助
        return sys.stdin.read(), "stdin"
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
        return text, source
    return " ".join(args), "命令行文本"


def load_json_library(path: Path):
    """加载结构化 JSON 词库，返回 [(词, 类别, 等级, 层级名), ...]（含别名展开）"""
    lib = json.loads(path.read_text(encoding="utf-8"))
    terms = []
    for e in lib.get("entries", []):
        layer_name = LAYER_NAMES.get(e.get("layer", ""), e.get("layer", ""))
        cat = e.get("category", "")
        level = e.get("level", "中")
        terms.append((e["word"], cat, level, layer_name))
        for a in e.get("aliases", []) or []:
            if isinstance(a, str) and a.strip():
                terms.append((a.strip(), cat, level, layer_name))
    return terms, len(lib.get("entries", []))


def parse_md_library(path: Path):
    """兜底: 从 banned-words.md 解析违禁词，返回 [(词, 类别, '', 层级名), ...]"""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()

    keywords = []
    section = "通用违禁词"
    sub = ""

    def add_items(items_str: str, cat: str, subcat: str):
        for raw in re.split(r"[、，,；;|/]", items_str):
            w = raw.strip()
            # 去引号/括号/星号等装饰字符
            w = re.sub(r'^["“”‘’〔【\[(*]+|["“”‘’〕】\])*]+$', "", w)
            w = w.strip()
            if len(w) < 2 or len(w) > 20:
                continue
            # 跳过纯数字或明显是说明文字的片段
            if re.fullmatch(r"[\d\s]+", w):
                continue
            if w.startswith("仅") or w.startswith("（") or w.startswith("无"):
                continue
            keywords.append((w, cat, "", subcat or cat))

    for line in lines:
        line = line.strip()
        if line.startswith("## "):
            section = line[3:].strip()
            sub = ""
            continue
        if line.startswith("### "):
            sub = line[4:].strip()
            continue
        # 分类目表格行: | 类目 | 禁用 | 合规替换 |
        m = re.match(r"^\|\s*([^|]+?)\s*\|\s*(.+?)\s*\|\s*([^|]*)\|$", line)
        if m and "类目" not in m.group(1):
            cat = f"分类目:{m.group(1).strip()}"
            add_items(m.group(2), cat, "")
            continue
        # 列表项: - **子类**：词、词、词
        m = re.match(r"^[-*]\s+\*{0,2}(.*?)\*{0,2}\s*[:：]\s*(.+)$", line)
        if m:
            detail = m.group(1).strip()
            add_items(m.group(2), section, detail or sub)
            continue
        m = re.match(r"^[-*]\s+(.+)$", line)
        if m:
            add_items(m.group(1), section, sub)
            continue
        # 兜底: 章节内出现以顿号分隔的裸词行（如"词、词、词"），
        # 且不含句末标点（排除正文描述句），则按关键词解析
        if (
            "、" in line
            and not re.search(r"[。！？.!?]", line)
            and not re.search(r"[|#*]", line)
            and len(line) <= 150
        ):
            add_items(line, section, sub)
    return keywords, len(keywords)


def scan(text: str, terms, level_floor: int = 3):
    """扫描文本，返回 [(行号, 类别, 等级, 层级名, 词, 上下文), ...]，同行子串命中去重"""
    results = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        line_hits = []
        for word, cat, level, layer_name in terms:
            if LEVEL_WEIGHT.get(level, 1) > level_floor:
                continue
            if word in line:
                line_hits.append((lineno, cat, level, layer_name, word, line.strip()[:60]))
        kept = []
        for h in line_hits:
            if any(h[4] != h2[4] and h[4] in h2[4] for h2 in line_hits):
                continue
            kept.append(h)
        results.extend(kept)
    return results


def main():
    args = sys.argv[1:]
    words_file = None
    layer_filter = None
    level_floor = 3
    if "--words-file" in args:
        idx = args.index("--words-file")
        words_file = args[idx + 1]
        del args[idx:idx + 2]
    if "--layer" in args:
        idx = args.index("--layer")
        layer = args[idx + 1]
        layer_filter = layer if layer in LAYER_NAMES else next(
            (k for k, v in LAYER_NAMES.items() if v == layer), None)
        if layer_filter is None:
            print(f"错误: 未知层级 '{layer}'，可选: {'/'.join(LAYER_NAMES.values())} 或 absolute/high_risk/boundary",
                  file=sys.stderr)
            sys.exit(2)
        del args[idx:idx + 2]
    if "--level" in args:
        idx = args.index("--level")
        lv = args[idx + 1]
        level_floor = LEVEL_WEIGHT.get(lv, 3)
        del args[idx:idx + 2]

    script_dir = Path(__file__).resolve().parent
    json_path = script_dir.parent / "data" / "word-library.json"
    md_path = script_dir.parent / "references" / "banned-words.md"

    lib_source = None
    if words_file:
        lib_path = Path(words_file)
    elif json_path.exists():
        lib_path = json_path
    elif md_path.exists():
        lib_path = md_path
    else:
        print(f"错误: 找不到词库（已尝试 {json_path} 与 {md_path}）", file=sys.stderr)
        sys.exit(2)

    if not lib_path.exists():
        print(f"错误: 违禁词库文件不存在: {lib_path}", file=sys.stderr)
        sys.exit(2)

    # 加载词库: JSON 结构化优先, Markdown 兜底
    if lib_path.suffix == ".json":
        try:
            terms, entry_count = load_json_library(lib_path)
            lib_source = f"结构化词库 {lib_path.name}（{entry_count} 词条）"
        except json.JSONDecodeError as e:
            print(f"错误: JSON 词库解析失败: {e}", file=sys.stderr)
            sys.exit(2)
    else:
        terms, entry_count = parse_md_library(lib_path)
        lib_source = f"Markdown 词表 {lib_path.name}（{entry_count} 词，无等级字段）"

    # 层级过滤
    if layer_filter:
        terms = [t for t in terms if t[3] == LAYER_NAMES[layer_filter]]
        if not terms:
            print(f"错误: 层级 '{layer_filter}' 下无词条", file=sys.stderr)
            sys.exit(2)

    if not terms:
        print("错误: 违禁词库解析为空", file=sys.stderr)
        sys.exit(2)

    # 输入获取优先级: 命令行文件 > 命令行文本 > stdin
    text, source = read_input_text(args)
    if text is None:
        print(__doc__)
        sys.exit(0)

    results = scan(text, terms, level_floor)
    if not results:
        print(f"✓ 未命中违禁词（共扫描 {len(terms)} 个检索项，来源: {source}，词库: {lib_source}）")
        sys.exit(0)

    # 严重级优先排序
    results.sort(key=lambda r: (LEVEL_WEIGHT.get(r[2], 1), r[0]))

    print(f"⚠ 命中 {len(results)} 处违禁词（来源: {source}），按违规等级排序：\n")
    has_level = any(r[2] for r in results)
    if has_level:
        print(f"{'行号':<6}{'等级':<5}{'类别':<12}{'命中词':<13}上下文")
        print("-" * 84)
        for lineno, cat, level, layer_name, word, ctx in results:
            print(f"{lineno:<6}{level:<5}{cat[:11]:<12}{word:<12}{ctx}")
    else:
        print(f"{'行号':<6}{'类别':<16}{'命中词':<12}上下文")
        print("-" * 80)
        for lineno, cat, level, layer_name, word, ctx in results:
            print(f"{lineno:<6}{cat[:15]:<16}{word:<12}{ctx}")

    # 按等级与类别汇总
    from collections import Counter
    lv_counter = Counter(r[2] or "未知" for r in results)
    cat_counter = Counter(r[1] for r in results)
    print("\n等级汇总:")
    for k in ("严重", "中", "低", "未知"):
        if lv_counter.get(k):
            print(f"  {k}: {lv_counter[k]} 处")
    print("\n类别汇总:")
    for cat, n in cat_counter.most_common():
        print(f"  {cat}: {n} 处")
    print(f"\n词库: {lib_source}")
    print("参考: 词条详情/合规替换可用 scripts/wordlib.py search --word <命中词> 查询")
    sys.exit(1)


if __name__ == "__main__":
    main()
