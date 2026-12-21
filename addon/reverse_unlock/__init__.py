"""对调标签自动补打.

- 打开 Anki 时 (profile_did_open) 自动执行
- 同步完成后 (sync_did_finish) 再执行一次

给已学正向卡 (ord 0, type 1/2/3) 的 eggrolls 笔记补 `$swap_demo` 标签;
随机对调模板只对带该标签的笔记生效. 新学的笔记同步到桌面端后自动补标签,
再把标签随同步上传.
"""
from __future__ import annotations

import os
import time
import traceback

from aqt import gui_hooks, mw

_LOG = os.path.join(os.path.dirname(__file__), "unlock.log")
NT_ID = 1756866447451
SWAP_TAG = "$swap_demo"


def _log(msg: str) -> None:
    try:
        with open(_LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception:
        pass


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


def _run(where: str) -> None:
    try:
        col = mw.col
        if col is None:
            return
        tagged = tag_learned_notes(col)
        if tagged:
            _log("tagged %d learned notes (%s)" % (tagged, where))
    except Exception:
        _log("ERROR %s\n%s" % (where, traceback.format_exc()))


def _on_profile_open() -> None:
    _run("open")


def _after_sync() -> None:
    _run("after sync")


gui_hooks.profile_did_open.append(_on_profile_open)
_SYNC_HOOK = getattr(gui_hooks, "sync_did_finish", None)
if _SYNC_HOOK is not None:
    _SYNC_HOOK.append(_after_sync)
