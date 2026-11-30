#!/usr/bin/env python3
"""小说文本结构统计：字数、对话/内心独白/叙述占比，以及按章节标记分段的字数。

用途：改编诊断的第一步。短剧靠对话和画面推进，对话占比过低、内心独白过高，
说明原文大量内容"拍不出来"，需要在改编时转成动作/道具/对白。

用法示例：
  python analyze_text.py novel.txt --dialogue "【】" --thought "「」"
  python analyze_text.py novel.txt --dialogue "“”" 
  python analyze_text.py novel.txt --dialogue "“”" --section-regex "^第[一二三四五六七八九十百0-9]+章.*$"

--dialogue / --thought 各接受若干"成对符号"，每个符号对写成两个字符，如 "【】"、"“”"、"「」"。
不同作者的标记习惯不同（有人用「」表示对白，有人用来表示内心独白），
所以必须先通读一小段，确认后再传参，不要盲猜。
"""
import argparse
import re
import sys

DEFAULT_SECTION = r"^[「『\[【(（]?[一二三四五六七八九十百零0-9]+[」』\]】)）]?$|^第[一二三四五六七八九十百零0-9]+[章节回集卷].*$"


def cjk(s: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", s))


def split_sections(text: str, pattern: str):
    """按"独占一行的章节标记"分段，返回 [(标题, 正文)]。第一段标题为"开头"。"""
    rx = re.compile(pattern)
    sections, title, buf = [], "开头", []
    for line in text.splitlines():
        if line.strip() and rx.match(line.strip()):
            sections.append((title, "\n".join(buf)))
            title, buf = line.strip(), []
        else:
            buf.append(line)
    sections.append((title, "\n".join(buf)))
    return [(t, b) for t, b in sections if cjk(b) > 0 or t != "开头"]


def inside(text: str, pairs):
    """返回被成对符号包起来的内容拼接成的字符串。"""
    parts = []
    for p in pairs:
        if len(p) != 2:
            sys.exit(f"符号对必须是两个字符，收到: {p!r}")
        o, c = re.escape(p[0]), re.escape(p[1])
        parts += re.findall(f"{o}(.*?){c}", text, flags=re.S)
    return "".join(parts)


def longest_gaps(text: str, d_pairs, top=5):
    """找出"连续没有任何对白"的最长几段（按汉字数），返回 [(字数, 开头片段)]。
    连续大段无对白 = 观众只能看画面、听旁白的区间，是短剧里最容易流失观众的地方。"""
    if not d_pairs:
        return []
    spans = []
    for p in d_pairs:
        o, c = re.escape(p[0]), re.escape(p[1])
        spans += [(m.start(), m.end()) for m in re.finditer(f"{o}.*?{c}", text, flags=re.S)]
    spans.sort()
    gaps, prev = [], 0
    for a, b in spans + [(len(text), len(text))]:
        seg = text[prev:a]
        n = cjk(seg)
        if n:
            gaps.append((n, re.sub(r"\s+", "", seg)[:22]))
        prev = max(prev, b)
    return sorted(gaps, reverse=True)[:top]


def stats(text: str, d_pairs, t_pairs):
    total = cjk(text)
    dialogue = cjk(inside(text, d_pairs)) if d_pairs else 0
    thought = cjk(inside(text, t_pairs)) if t_pairs else 0
    narration = max(total - dialogue - thought, 0)
    pct = lambda x: round(100 * x / total, 1) if total else 0.0
    return {"total": total, "dialogue": dialogue, "thought": thought,
            "narration": narration, "d%": pct(dialogue), "t%": pct(thought), "n%": pct(narration)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path")
    ap.add_argument("--dialogue", nargs="*", default=[], help='对白的成对符号，如 "【】" "“”"')
    ap.add_argument("--thought", nargs="*", default=[], help='内心独白的成对符号，如 "「」"')
    ap.add_argument("--section-regex", default=DEFAULT_SECTION)
    a = ap.parse_args()

    text = open(a.path, encoding="utf-8").read()
    secs = split_sections(text, a.section_regex)

    # 章节标记行本身不计入统计
    body = "\n".join(b for _, b in secs)
    s = stats(body, a.dialogue, a.thought)
    print(f"总字数(汉字): {s['total']}")
    print(f"  对白    : {s['dialogue']:>6}  {s['d%']}%")
    print(f"  内心独白: {s['thought']:>6}  {s['t%']}%")
    print(f"  叙述描写: {s['narration']:>6}  {s['n%']}%")
    print()
    print(f"{'分段':<10}{'字数':>6}{'对白%':>8}{'独白%':>8}{'叙述%':>8}")
    for title, b in secs:
        x = stats(b, a.dialogue, a.thought)
        if x["total"]:
            print(f"{title:<10}{x['total']:>6}{x['d%']:>8}{x['t%']:>8}{x['n%']:>8}")

    gaps = longest_gaps(body, a.dialogue)
    if gaps:
        print()
        print("最长的连续无对白段（汉字数 / 开头片段）：")
        for n, snip in gaps:
            print(f"  {n:>5}  {snip}…")


if __name__ == "__main__":
    main()
