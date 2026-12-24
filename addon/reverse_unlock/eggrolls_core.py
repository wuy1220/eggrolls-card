# -*- coding: utf-8 -*-
"""eggrolls 卡面插件核心（纯函数，不依赖 aqt，便于离线自测）.

职责:
  - 检测模板/样式是否缺少 v14 标记（同步自愈判断：无顶栏，仅自定义学习交互）
  - 解析 / 生成 / 写回 CONFIG().settings 里的 swap 与 study 配置块
  - 把用户设置迁移到仓库模板上（修复旧版模板时保留自定义设置）
"""
from __future__ import annotations

import re
import time

NT_ID = 1756866447451
SWAP_TAG = "$swap_demo"
VERSION_MARK = "<!-- swap-demo-v14 -->"

FORMS = [
    "ます形", "て形", "た形", "ない形", "ば形", "可能形", "受身形",
    "使役形", "意向形", "否定形", "過去形", "副詞形", "連用形",
]
IMM_MODES = ("android", "all", "off")

Q_MARKERS = (
    VERSION_MARK,
    "study: {",
    "initImmersion",
    "maskSentenceText",
    "renderSwapExplain",
    "ImmPad",
    "ImmPickNext",
    "setSwapExplain",
    "ImmQuick",
    "immQuickRun",
    "immHoldFire",
    "v14: 不绘制自绘顶栏",
)
A_MARKERS = ("SwapHeadSource",)
CSS_MARKERS = ("/* swap-demo-v1 */", "/* eggrolls-study-v14 */")

IMM_DEFAULT = "android"


def default_config():
    return {
        "swap": {
            "enable": True,
            "rate": 50,
            "dictionary": True,
            "forms": {k: True for k in FORMS},
        },
        "study": {
            "immersive": IMM_DEFAULT,
            "explain": True,
            "hint": True,
            "adaptive": True,
            "quick": True,
        },
    }


def has_all(text, markers) -> bool:
    text = text or ""
    return all(m in text for m in markers)


def _js_bool(v) -> str:
    return "true" if v else "false"


def _clamp_rate(v) -> int:
    try:
        n = int(round(float(v)))
    except Exception:
        n = 50
    return max(0, min(100, n))


# ---------------------------------------------------------------------------
# CONFIG().settings block locating / parsing / rendering
# ---------------------------------------------------------------------------
def _block_end(src: str, brace: int) -> int:
    """Return index just past the matching `}` (plus optional comma). -1 if unbalanced."""
    depth = 0
    i = brace
    n = len(src)
    quote = None
    while i < n:
        c = src[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in "'\"`":
            quote = c
        elif c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                e = i + 1
                if e < n and src[e] == ",":
                    e += 1
                return e
        i += 1
    return -1


def block_span(src: str, key: str):
    """(start, end) of a `key: { ... },` block including its leading indentation."""
    m = re.search(r"(?m)^([ \t]*)" + re.escape(key) + r"\s*:\s*\{", src or "")
    if not m:
        return None
    brace = src.find("{", m.start())
    end = _block_end(src, brace)
    if end < 0:
        return None
    return (m.start(), end)


def line_indent(src: str, pos: int) -> str:
    ls = src.rfind("\n", 0, pos) + 1
    i = ls
    while i < len(src) and src[i] in " \t":
        i += 1
    return src[ls:i]


def parse_config(qfmt: str):
    """Read swap/study values out of a front template (missing -> defaults)."""
    cfg = default_config()
    qfmt = qfmt or ""
    span = block_span(qfmt, "swap")
    if span:
        txt = qfmt[span[0]:span[1]]
        for key in ("enable", "dictionary"):
            m = re.search(r"\b" + key + r"\s*:\s*(true|false)", txt)
            if m:
                cfg["swap"][key] = m.group(1) == "true"
        m = re.search(r"\brate\s*:\s*(-?\d+(?:\.\d+)?)", txt)
        if m:
            cfg["swap"]["rate"] = _clamp_rate(m.group(1))
        fspan = block_span(txt, "forms")
        if fspan:
            ftxt = txt[fspan[0]:fspan[1]]
            for f in FORMS:
                fm = re.search(
                    r"['\"]?" + re.escape(f) + r"['\"]?\s*:\s*(true|false)", ftxt
                )
                if fm:
                    cfg["swap"]["forms"][f] = fm.group(1) == "true"
    span = block_span(qfmt, "study")
    if span:
        txt = qfmt[span[0]:span[1]]
        m = re.search(r"\bimmersive\s*:\s*['\"]([a-z]+)['\"]", txt)
        if m and m.group(1) in IMM_MODES:
            cfg["study"]["immersive"] = m.group(1)
        for key in ("explain", "hint", "adaptive", "quick"):
            m = re.search(r"\b" + key + r"\s*:\s*(true|false)", txt)
            if m:
                cfg["study"][key] = m.group(1) == "true"
    return cfg


def _pad(line: str, col: int = 28) -> str:
    return line + " " * max(1, col - len(line))


def render_swap_block(swap, base: str = "      ") -> str:
    i1 = base + "  "
    i2 = base + "    "
    forms = swap.get("forms") or {}
    lines = [
        base + "swap: {               // 随机对调模式",
        _pad(i1 + "enable: %s," % _js_bool(swap.get("enable", True)))
        + "// 总开关: true 开启 | false 关闭（关闭后与普通卡完全一致）",
        _pad(i1 + "rate: %d," % _clamp_rate(swap.get("rate", 50)))
        + "// 对调出现频率 0-100（%）：每次翻开正面重新随机",
        _pad(i1 + "dictionary: %s," % _js_bool(swap.get("dictionary", True)))
        + "// 无可用变形时显示词典形假名（原形题面）；false 则这类词不对调",
        i1 + "forms: {            // 各变形题面单独开关: true 开启 | false 关闭",
    ]
    for k in FORMS:
        lines.append(i2 + "'%s': %s," % (k, _js_bool(forms.get(k, True))))
    lines.append(i1 + "},")
    lines.append(base + "},")
    return "\n".join(lines)


def render_study_block(study, base: str = "      ") -> str:
    i1 = base + "  "
    imm = study.get("immersive", IMM_DEFAULT)
    if imm not in IMM_MODES:
        imm = IMM_DEFAULT
    lines = [
        base + "study: {               // 学习增强（AnkiDroid 优先）",
        i1 + "immersive: '%s', // 沉浸交互: 'android' 仅 AnkiDroid | 'off' 关闭 | 'all' 所有端" % imm,
        _pad(i1 + "explain: %s," % _js_bool(study.get("explain", True)), 29)
        + "// 背面点词头展开变形解析（行内文字，默认收起）",
        _pad(i1 + "hint: %s," % _js_bool(study.get("hint", True)), 29)
        + "// 变形题面的 ■ 遮罩可点击逐字提示",
        _pad(i1 + "adaptive: %s," % _js_bool(study.get("adaptive", True)), 29)
        + "// 自适应抽形：偏向未练/少练的变形，减少连续重复",
        _pad(i1 + "quick: %s," % _js_bool(study.get("quick", True)), 29)
        + "// 长按底部呼出快捷操作：撤销 / 搁置 / 取消搁置",
        base + "},",
    ]
    return "\n".join(lines)


def render_blocks(cfg, base: str = "      ") -> str:
    return render_swap_block(cfg["swap"], base) + "\n" + render_study_block(cfg["study"], base)


def apply_config(qfmt: str, cfg) -> str:
    """Replace (or insert) swap/study blocks in a front template."""
    out = qfmt
    # study first (it comes after swap), so swap span indices stay valid
    span = block_span(out, "study")
    if span:
        base = line_indent(out, span[0])
        out = out[:span[0]] + render_study_block(cfg["study"], base) + out[span[1]:]
    else:
        sw = block_span(out, "swap")
        if sw:
            base = line_indent(out, sw[0])
            out = out[:sw[1]] + "\n" + render_study_block(cfg["study"], base) + out[sw[1]:]
        else:
            m = re.search(r"const\s+settings\s*=\s*\{", out)
            if not m:
                raise ValueError("CONFIG().settings block not found")
            out = out[:m.end()] + "\n" + render_study_block(cfg["study"], "      ") + out[m.end():]
    span = block_span(out, "swap")
    if span:
        base = line_indent(out, span[0])
        out = out[:span[0]] + render_swap_block(cfg["swap"], base) + out[span[1]:]
    else:
        m = re.search(r"const\s+settings\s*=\s*\{", out)
        if not m:
            raise ValueError("CONFIG().settings block not found")
        out = out[:m.end()] + "\n" + render_swap_block(cfg["swap"], "      ") + out[m.end():]
    return out


def heal_front(live: str, asset: str) -> str:
    """Return `asset` with the live template's swap/study settings carried over."""
    if live and "swap: {" in live:
        try:
            return apply_config(asset, parse_config(live))
        except Exception:
            pass
    return asset


# ---------------------------------------------------------------------------
# Sync dirty flags (used only as a fallback after col.models.save())
# ---------------------------------------------------------------------------
def mark_dirty(col, now=None) -> None:
    now_s = int(now if now is not None else time.time())
    now_ms = now_s * 1000
    col.db.execute(
        "update templates set usn=-1, mtime_secs=? where ntid=? and ord=0",
        (now_s, NT_ID),
    )
    col.db.execute(
        "update notetypes set usn=-1, mtime_secs=? where id=?",
        (now_s, NT_ID),
    )
    col.db.execute("update col set mod=?, usn=-1", (now_ms,))
