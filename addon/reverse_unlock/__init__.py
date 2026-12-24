# -*- coding: utf-8 -*-
"""eggrolls 卡面插件：对调标签补打 · 模板同步自愈 · 内嵌设置面板 · 快捷操作桥.

- 打开 Anki 时 (profile_did_open) 与同步完成后 (sync_did_finish) 自动执行:
  1. 模板同步自愈: 若 live 的 eggrolls-JLPT10k-v3 正面/背面模板或样式缺少
     v14 标记（常见于云端旧模板覆盖本地，或只同步了部分字段），从插件
     assets/ 里随插件分发的仓库模板写回（保留 live 中已有的 swap/study
     自定义设置），并同时标脏 templates / notetypes / col 以便下次同步上传。
  2. 补标签: 给已学正向卡 (ord 0, type 1/2/3) 的 eggrolls 笔记补 `$swap_demo`。
- 工具栏菜单「工具 → eggrolls 卡面设置…」打开 Qt 设置面板，直接读写当前
  笔记类型正面模板里的 swap / study 配置并标脏。
- 模板里长按底部呼出的「撤销 / 搁置 / 取消搁置」在桌面端通过
  pycmd("eggrolls:undo|bury|unbury") 送达 webview_did_receive_js_message，
  由本插件调用 Anki 官方操作（mw.undo / bury_current_card / unbury_deck）。
"""
from __future__ import annotations

import os
import sys
import time
import traceback

_ADDON_DIR = os.path.dirname(os.path.abspath(__file__))
if _ADDON_DIR not in sys.path:
    sys.path.insert(0, _ADDON_DIR)

from aqt import gui_hooks, mw  # noqa: E402

import eggrolls_core as core  # noqa: E402

_LOG = os.path.join(_ADDON_DIR, "unlock.log")
NT_ID = core.NT_ID
SWAP_TAG = core.SWAP_TAG


def _log(msg: str) -> None:
    try:
        with open(_LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 模板同步自愈
# ---------------------------------------------------------------------------
def _read_asset(name: str):
    path = os.path.join(_ADDON_DIR, "assets", name)
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception:
        return None


def heal_templates(col, where: str = "") -> list:
    """Restore repo templates/CSS when the live notetype reverted to an older version."""
    try:
        nt = col.models.get(NT_ID)
    except Exception:
        _log("ERROR heal models.get (%s)\n%s" % (where, traceback.format_exc()))
        return []
    if not nt:
        return []
    tmpl = None
    for t in nt.get("tmpls", []):
        if t.get("ord") == 0:
            tmpl = t
            break
    if tmpl is None:
        return []
    q = tmpl.get("qfmt") or ""
    a = tmpl.get("afmt") or ""
    css = nt.get("css") or ""
    changed = []

    if not core.has_all(q, core.Q_MARKERS):
        asset = _read_asset("front.html")
        if asset:
            new_q = core.heal_front(q, asset)
            if new_q != q:
                tmpl["qfmt"] = new_q
                changed.append("front")
    if not core.has_all(a, core.A_MARKERS):
        asset = _read_asset("back.html")
        if asset:
            tmpl["afmt"] = asset
            changed.append("back")
    if not core.has_all(css, core.CSS_MARKERS):
        asset = _read_asset("card.css")
        if asset:
            nt["css"] = asset
            changed.append("css")

    if not changed:
        return []
    try:
        col.models.save(nt)
        try:
            core.mark_dirty(col)
        except Exception:
            _log("WARN heal mark_dirty (%s)\n%s" % (where, traceback.format_exc()))
        _log("healed templates (%s): %s" % (where, ",".join(changed)))
    except Exception:
        _log("ERROR heal save (%s)\n%s" % (where, traceback.format_exc()))
        return []
    return changed


# ---------------------------------------------------------------------------
# 对调标签自动补打
# ---------------------------------------------------------------------------
def tag_learned_notes(col) -> int:
    """给已学正向卡的 eggrolls 笔记补 `$swap_demo` 标签（对调用）."""
    db = col.db
    rows = db.all(
        f"""
        select n.id, n.tags from notes n
        where n.mid = {NT_ID}
          and n.tags not like '%{SWAP_TAG}%'
          and exists (
            select 1 from cards c
            where c.nid = n.id and c.ord = 0 and c.type in (1, 2, 3)
          )
        """
    )
    if not rows:
        return 0
    now_ms = int(time.time() * 1000)
    n = 0
    for nid, tags in rows:
        tags = tags or ""
        if not tags.startswith(" "):
            tags = " " + tags
        tags = tags.rstrip() + " " + SWAP_TAG + " "
        safe = tags.replace("'", "''")
        try:
            db.execute(
                f"update notes set tags='{safe}', mod={now_ms}, usn=-1 where id={int(nid)}"
            )
            n += 1
        except Exception:
            _log("ERROR tag note %s\n%s" % (nid, traceback.format_exc()))
    if n:
        db.execute(
            f"insert or ignore into tags(tag, usn, collapsed, config) "
            f"values('{SWAP_TAG}', -1, 0, null)"
        )
        db.execute(f"update col set mod={now_ms}, usn=-1")
        try:
            db.commit()
        except Exception:
            pass
    return n


# ---------------------------------------------------------------------------
# 快捷操作桥：pycmd('eggrolls:undo' | 'eggrolls:bury' | 'eggrolls:unbury')
# ---------------------------------------------------------------------------
def _reviewer_card():
    rv = getattr(mw, "reviewer", None)
    try:
        card = getattr(rv, "card", None)
        if card is not None:
            return card
    except Exception:
        pass
    return getattr(rv, "_card", None)


def _current_deck_id(col):
    try:
        decks = getattr(col, "decks", None)
        if decks is not None:
            fn = getattr(decks, "get_current_id", None)
            if callable(fn):
                did = fn()
                if did is not None:
                    return did
            fn = getattr(decks, "current", None)
            if callable(fn):
                cur = fn()
                if isinstance(cur, dict) and cur.get("id") is not None:
                    return cur.get("id")
    except Exception:
        pass
    card = _reviewer_card()
    did = getattr(card, "did", None)
    return did


def _unbury_via_ops(deck_id) -> bool:
    try:
        from aqt.operations.scheduling import unbury_deck as op_unbury
        from anki.scheduler import UnburyDeck
        mode = getattr(getattr(UnburyDeck, "Mode", None), "ALL", None)
        if mode is None:
            return False
        op_unbury(parent=mw, deck_id=deck_id, mode=mode).run_in_background()
        return True
    except Exception:
        return False


def reviewer_action(cmd: str) -> bool:
    """执行模板快捷操作: bury 搁置当前卡 / unbury 取消当前牌组搁置 / undo 撤销."""
    if mw is None:
        return False
    col = getattr(mw, "col", None)
    if col is None:
        return False
    state = getattr(mw, "state", None)
    if state not in (None, "review"):
        return False
    if cmd == "undo":
        fn = getattr(mw, "undo", None)
        if not callable(fn):
            return False
        fn()
        return True
    if cmd == "bury":
        rv = getattr(mw, "reviewer", None)
        fn = getattr(rv, "bury_current_card", None)
        if callable(fn):
            fn()
            return True
        card = _reviewer_card()
        if card is None:
            return False
        try:
            col.sched.bury_cards([card.id])
        except Exception:
            _log("ERROR bury fallback\n" + traceback.format_exc())
            return False
        reset = getattr(mw, "reset", None)
        if callable(reset):
            try:
                reset()
            except Exception:
                pass
        return True
    if cmd == "unbury":
        did = _current_deck_id(col)
        if did is None:
            return False
        if _unbury_via_ops(did):
            return True
        mode = 0
        try:
            from anki.scheduler import UnburyDeck
            mode = getattr(getattr(UnburyDeck, "Mode", None), "ALL", 0)
        except Exception:
            pass
        sched = getattr(col, "sched", None)
        fn = getattr(sched, "unbury_deck", None)
        if callable(fn):
            try:
                fn(did, mode)
            except TypeError:
                try:
                    fn(did)
                except Exception:
                    _log("ERROR unbury_deck\n" + traceback.format_exc())
                    return False
            except Exception:
                _log("ERROR unbury_deck\n" + traceback.format_exc())
                return False
        else:
            legacy = getattr(sched, "unburyCardsForDeck", None)
            if not callable(legacy):
                return False
            try:
                legacy()
            except Exception:
                _log("ERROR unburyCardsForDeck\n" + traceback.format_exc())
                return False
        rv = getattr(mw, "reviewer", None)
        refresh = getattr(rv, "refresh_if_needed", None)
        if callable(refresh):
            try:
                refresh()
            except Exception:
                pass
        else:
            reset = getattr(mw, "reset", None)
            if callable(reset):
                try:
                    reset()
                except Exception:
                    pass
        return True
    return False


_JS_ACTIONS = ("bury", "unbury", "undo")


def _on_js_message(handled, message, context):
    try:
        if handled and handled[0]:
            return handled
    except Exception:
        pass
    if not isinstance(message, str) or not message.startswith("eggrolls:"):
        return handled
    cmd = message.split(":", 1)[1]
    if cmd not in _JS_ACTIONS:
        return handled
    try:
        ok = reviewer_action(cmd)
        _log("js action %s -> %s" % (cmd, ok))
        return (True, ok)
    except Exception:
        _log("ERROR js action %s\n%s" % (cmd, traceback.format_exc()))
        return (True, False)


# ---------------------------------------------------------------------------
# 设置面板
# ---------------------------------------------------------------------------
def _open_settings() -> None:
    try:
        import eggrolls_settings_ui as ui
        ui.open_settings_dialog()
    except Exception:
        _log("ERROR open settings\n" + traceback.format_exc())


def _setup_menu() -> None:
    if mw is None:
        return
    try:
        from aqt.qt import QAction
        act = QAction("eggrolls 卡面设置…", mw)
        act.triggered.connect(_open_settings)
        mw.form.menuTools.addAction(act)
    except Exception:
        _log("ERROR menu\n" + traceback.format_exc())


# ---------------------------------------------------------------------------
# hooks
# ---------------------------------------------------------------------------
def _run(where: str) -> None:
    try:
        col = mw.col
        if col is None:
            return
        heal_templates(col, where)
        tagged = tag_learned_notes(col)
        if tagged:
            _log("tagged %d learned notes (%s)" % (tagged, where))
    except Exception:
        _log("ERROR %s\n%s" % (where, traceback.format_exc()))


def _on_profile_open() -> None:
    _run("open")


def _after_sync() -> None:
    _run("after sync")


_setup_menu()
gui_hooks.profile_did_open.append(_on_profile_open)
_SYNC_HOOK = getattr(gui_hooks, "sync_did_finish", None)
if _SYNC_HOOK is not None:
    _SYNC_HOOK.append(_after_sync)
_JS_HOOK = getattr(gui_hooks, "webview_did_receive_js_message", None)
if _JS_HOOK is not None:
    _JS_HOOK.append(_on_js_message)
