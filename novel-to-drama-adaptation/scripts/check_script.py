#!/usr/bin/env python3
"""镜头级剧本自检。

检查 references/script-format.md 定义的格式，重点抓三类问题：
  1. 声音混淆：对白没标口型、一个镜头多个说话人、对白与 OS/旁白混在一个镜头；
  2. 画面里混进了台词（出现引号包起来的话）；
  3. 画面里残留概括性词语（"侃侃而谈""不耐烦"这类平台无法据以生成画面的词）。
另外检查台词字数和镜头时长是否匹配（中文语速约每秒 4.5 字）。

用法：python check_script.py 剧本.txt
输出每条警告的行号和原因，最后给出统计。警告不一定都要改，但要逐条看过。
"""
import re
import sys
from collections import defaultdict

# 概括性词语：出现在〔画面〕里，说明还没展开成可见的画面。可按需增删。
ABSTRACT = [
    "侃侃而谈", "不耐烦", "不耐", "暧昧", "忙碌", "热闹", "高冷", "尴尬", "紧张", "感动",
    "开心", "难过", "生气", "害羞", "心虚", "疲惫", "专注", "冷漠", "温柔", "委屈",
    "气氛", "若无其事", "强装镇定", "一副", "满脸", "神情凝重", "认真", "激动",
]
CHARS_PER_SEC = 4.5

HEADER = re.compile(r"^■\s*镜头\s*([\d\-]+)｜(.+?)｜约\s*([\d.]+)\s*秒\s*$")
TAG = re.compile(r"^〔(场景|画面|音效|字幕|旁白|转场|闪回|对白·([^〕]+)|OS·([^〕]+))〕(.*)$")
PAREN = re.compile(r"^（(.*?)）：(.*)$")
QUOTES = re.compile(r"[“”「」『』\"]")


def spoken_len(text: str) -> float:
    """估算朗读时的"字数"：汉字按 1，英文单词按 2，数字按 1。"""
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    words = len(re.findall(r"[A-Za-z]+", text)) * 2
    digits = len(re.findall(r"\d", text))
    return cjk + words + digits


def main(path):
    lines = open(path, encoding="utf-8").read().splitlines()
    warns, errs = [], []
    W = lambda n, m: warns.append(f"  第{n}行  [警告] {m}")
    E = lambda n, m: errs.append(f"  第{n}行  [错误] {m}")

    if not any("朗读规则" in l for l in lines[:40]):
        W(1, "文件开头 40 行内没有找到「朗读规则」，平台可能把〔画面〕当台词念")

    shots = []  # 每个镜头: dict
    cur = None
    for i, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line:
            continue
        m = HEADER.match(line)
        if m:
            cur = {"no": m.group(1), "size": m.group(2), "dur": float(m.group(3)), "line": i,
                   "tags": [], "speakers": set(), "has_scene": False}
            shots.append(cur)
            continue
        if line.startswith("■"):
            E(i, f"镜头头格式不对，应为：■ 镜头 1-1-1｜景别｜约N秒。收到：{line[:30]}")
            continue
        t = TAG.match(line)
        if not t:
            continue
        kind, who_d, who_o, rest = t.group(1), t.group(2), t.group(3), t.group(4)
        if kind == "场景":
            continue
        if cur is None:
            E(i, f"〔{kind}〕出现在任何镜头之前")
            continue
        base = "对白" if who_d else "OS" if who_o else kind
        cur["tags"].append((base, i, rest, who_d or who_o))

    ep_sec = defaultdict(float)
    ep_cnt = defaultdict(int)
    for s in shots:
        ep = s["no"].split("-")[0]
        ep_sec[ep] += s["dur"]
        ep_cnt[ep] += 1
        kinds = [k for k, *_ in s["tags"]]

        if "画面" not in kinds:
            E(s["line"], f"镜头 {s['no']} 缺少〔画面〕")
        if kinds.count("画面") > 1:
            W(s["line"], f"镜头 {s['no']} 有多条〔画面〕，疑似一镜多动作，考虑拆镜头")

        speakers, spoken_total = set(), 0.0
        for k, ln, rest, who in s["tags"]:
            if k == "画面":
                txt = rest.strip()
                n = len(txt)
                if n < 40:
                    W(ln, f"镜头 {s['no']} 〔画面〕只有 {n} 字，细节不足（建议 60–120 字，反应特写最少 40 字）")
                elif n > 150:
                    W(ln, f"镜头 {s['no']} 〔画面〕有 {n} 字，过长，平台抓不住重点，考虑拆镜头")
                if QUOTES.search(txt):
                    W(ln, f"镜头 {s['no']} 〔画面〕含引号，疑似台词混进画面（屏幕文字请用〔字幕〕）")
                hit = [w for w in ABSTRACT if w in txt]
                if hit:
                    W(ln, f"镜头 {s['no']} 〔画面〕含概括词 {hit}，需展开成可见的动作或表情")
            elif k in ("对白", "OS"):
                p = PAREN.match(rest.strip())
                if not p:
                    E(ln, f"镜头 {s['no']} 〔{k}·{who}〕格式应为 （语气｜口型…）：台词")
                    continue
                meta, text = p.group(1), p.group(2)
                if k == "对白":
                    if "口型同步" not in meta:
                        E(ln, f"镜头 {s['no']} 〔对白·{who}〕缺少「口型同步」标注")
                    speakers.add(who)
                else:
                    if "口型闭合" not in meta:
                        E(ln, f"镜头 {s['no']} 〔OS·{who}〕缺少「口型闭合」标注")
                spoken_total += spoken_len(text)
                if spoken_len(text) > 25:
                    W(ln, f"镜头 {s['no']} 单条台词约 {int(spoken_len(text))} 字，过长，建议拆成同一说话人的两个镜头")
            elif k == "旁白":
                p = re.match(r"^：(.*)$", rest.strip())
                spoken_total += spoken_len(p.group(1) if p else rest)

        if len(speakers) > 1:
            W(s["line"], f"镜头 {s['no']} 有多个说话人 {sorted(speakers)}，图生视频容易把口型对错人，拆开")
        if "对白" in kinds and ("OS" in kinds or "旁白" in kinds):
            W(s["line"], f"镜头 {s['no']} 同时有对白与 OS/旁白，声音重叠，建议拆开")
        need = spoken_total / CHARS_PER_SEC
        if spoken_total and s["dur"] + 0.3 < need:
            W(s["line"], f"镜头 {s['no']} 台词约 {int(spoken_total)} 字，至少需 {need:.1f} 秒，当前仅 {s['dur']:g} 秒")

    for m in errs + warns:
        print(m)
    print()
    print(f"共 {len(shots)} 个镜头；错误 {len(errs)} 条，警告 {len(warns)} 条")
    for ep in sorted(ep_sec, key=lambda x: int(x) if x.isdigit() else 0):
        print(f"  第{ep}集：{ep_cnt[ep]} 个镜头，合计约 {ep_sec[ep]:g} 秒")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
