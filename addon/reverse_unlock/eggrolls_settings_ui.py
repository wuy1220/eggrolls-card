# -*- coding: utf-8 -*-
"""桌面端 Qt 设置面板：读写 eggrolls 笔记类型正面模板里的 swap / study 配置并标脏."""
from __future__ import annotations

import os
import time
import traceback

from aqt import mw
from aqt.qt import (
    QCheckBox,
    QComboBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSlider,
    QVBoxLayout,
    Qt,
)

import eggrolls_core as core

_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "unlock.log")

IMM_ITEMS = [
    ("android", "仅 AnkiDroid（自定义学习交互）"),
    ("all", "所有端（桌面端也使用自定义交互）"),
    ("off", "关闭（使用平台默认界面）"),
]


def _log(msg: str) -> None:
    try:
        with open(_LOG, "a", encoding="utf-8") as fh:
            fh.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception:
        pass


class SettingsDialog(QDialog):
    def __init__(self, parent, cfg):
        super().__init__(parent)
        self.setWindowTitle("eggrolls 卡面设置")
        self.setMinimumWidth(500)
        root = QVBoxLayout(self)

        intro = QLabel(
            "设置直接写入 eggrolls-JLPT10k-v3（日-中）正面模板，并标记为待同步；"
            "保存后同步一次即可在桌面端与 AnkiDroid 生效。"
        )
        intro.setWordWrap(True)
        root.addWidget(intro)

        # ---------------- swap ----------------
        root.addWidget(QLabel("<b>对调模式</b>"))
        self.chk_enable = QCheckBox("开启对调模式（关闭后与普通卡完全一致）")
        root.addWidget(self.chk_enable)

        rate_row = QHBoxLayout()
        rate_row.addWidget(QLabel("出现频率"))
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setPageStep(5)
        rate_row.addWidget(self.slider, 1)
        self.lbl_rate = QLabel("")
        self.lbl_rate.setMinimumWidth(48)
        rate_row.addWidget(self.lbl_rate)
        root.addLayout(rate_row)

        self.chk_dict = QCheckBox("无可用变形时显示词典形假名（原形题面）")
        root.addWidget(self.chk_dict)

        root.addWidget(QLabel("变形题面（勾选允许抽取的变形）"))
        grid = QGridLayout()
        self.form_boxes = {}
        for idx, key in enumerate(core.FORMS):
            cb = QCheckBox(key)
            self.form_boxes[key] = cb
            grid.addWidget(cb, idx // 4, idx % 4)
        root.addLayout(grid)

        # ---------------- study ----------------
        root.addWidget(QLabel("<b>学习增强</b>"))
        imm_row = QHBoxLayout()
        imm_row.addWidget(QLabel("沉浸学习交互"))
        self.cmb_imm = QComboBox()
        for val, label in IMM_ITEMS:
            self.cmb_imm.addItem(label, val)
        imm_row.addWidget(self.cmb_imm, 1)
        root.addLayout(imm_row)

        self.chk_explain = QCheckBox("背面变形解析（原形 → 变形 · 活用型）")
        self.chk_hint = QCheckBox("遮罩逐字提示（点击 ■ 逐字揭示）")
        self.chk_adaptive = QCheckBox("自适应抽形（偏向未练 / 少练，减少重复）")
        self.chk_quick = QCheckBox("快捷操作（长按底部：撤销 / 搁置 / 取消搁置）")
        root.addWidget(self.chk_explain)
        root.addWidget(self.chk_hint)
        root.addWidget(self.chk_adaptive)
        root.addWidget(self.chk_quick)

        note = QLabel(
            "提示：AnkiDroid 自定义学习交互需要在 AnkiDroid 设置 → 学习 中开启"
            "「全屏（隐藏系统栏和回答按钮）」，模板才会接管轻点翻面、手势评分与快捷操作。"
        )
        note.setWordWrap(True)
        root.addWidget(note)

        # ---------------- buttons ----------------
        btns = QHBoxLayout()
        btn_reset = QPushButton("恢复默认")
        btn_cancel = QPushButton("取消")
        btn_save = QPushButton("保存并写回模板")
        btn_save.setDefault(True)
        btns.addWidget(btn_reset)
        btns.addStretch(1)
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_save)
        root.addLayout(btns)

        btn_reset.clicked.connect(self._reset)
        btn_cancel.clicked.connect(self.reject)
        btn_save.clicked.connect(self._save)
        self.slider.valueChanged.connect(self._on_rate)
        self._load(cfg)

    # ------------------------------------------------------------------
    def _load(self, cfg) -> None:
        sw = cfg["swap"]
        st = cfg["study"]
        self.chk_enable.setChecked(bool(sw["enable"]))
        self.slider.setValue(core._clamp_rate(sw["rate"]))
        self.lbl_rate.setText("%d%%" % self.slider.value())
        self.chk_dict.setChecked(bool(sw["dictionary"]))
        for key, cb in self.form_boxes.items():
            cb.setChecked(bool(sw["forms"].get(key, True)))
        idx = self.cmb_imm.findData(st["immersive"])
        self.cmb_imm.setCurrentIndex(idx if idx >= 0 else 0)
        self.chk_explain.setChecked(bool(st["explain"]))
        self.chk_hint.setChecked(bool(st["hint"]))
        self.chk_adaptive.setChecked(bool(st["adaptive"]))
        self.chk_quick.setChecked(bool(st.get("quick", True)))

    def _on_rate(self, value: int) -> None:
        self.lbl_rate.setText("%d%%" % value)

    def _reset(self) -> None:
        self._load(core.default_config())

    def _collect(self):
        return {
            "swap": {
                "enable": self.chk_enable.isChecked(),
                "rate": self.slider.value(),
                "dictionary": self.chk_dict.isChecked(),
                "forms": {k: cb.isChecked() for k, cb in self.form_boxes.items()},
            },
            "study": {
                "immersive": self.cmb_imm.currentData() or core.IMM_DEFAULT,
                "explain": self.chk_explain.isChecked(),
                "hint": self.chk_hint.isChecked(),
                "adaptive": self.chk_adaptive.isChecked(),
                "quick": self.chk_quick.isChecked(),
            },
        }

    def _save(self) -> None:
        col = mw.col if mw is not None else None
        if col is None:
            QMessageBox.warning(self, "eggrolls 卡面设置", "没有打开的牌组。")
            return
        try:
            nt = col.models.get(core.NT_ID)
        except Exception:
            _log("ERROR models.get\n" + traceback.format_exc())
            nt = None
        if not nt:
            QMessageBox.warning(self, "eggrolls 卡面设置", "未找到笔记类型 eggrolls-JLPT10k-v3。")
            return
        tmpl = None
        for t in nt.get("tmpls", []):
            if t.get("ord") == 0:
                tmpl = t
                break
        if tmpl is None:
            QMessageBox.warning(self, "eggrolls 卡面设置", "未找到「日-中」卡片模板。")
            return
        old = tmpl.get("qfmt") or ""
        try:
            new = core.apply_config(old, self._collect())
        except Exception as exc:
            QMessageBox.warning(self, "eggrolls 卡面设置", "无法生成新模板：%s" % exc)
            return
        if new == old:
            QMessageBox.information(self, "eggrolls 卡面设置", "设置未变化，无需写入。")
            self.accept()
            return
        tmpl["qfmt"] = new
        try:
            col.models.save(nt)
            try:
                core.mark_dirty(col)
            except Exception:
                _log("WARN mark_dirty failed\n" + traceback.format_exc())
        except Exception:
            _log("ERROR models.save\n" + traceback.format_exc())
            QMessageBox.critical(
                self, "eggrolls 卡面设置",
                "保存失败：\n" + traceback.format_exc()[-500:],
            )
            return
        _log("settings saved: front %d -> %d chars" % (len(old), len(new)))
        QMessageBox.information(
            self, "eggrolls 卡面设置",
            "已写入模板并标记同步。\n请同步一次（桌面端 → 云端 → AnkiDroid），新翻面或下一张卡生效。",
        )
        self.accept()


def open_settings_dialog() -> None:
    col = mw.col if mw is not None else None
    if col is None:
        return
    nt = None
    try:
        nt = col.models.get(core.NT_ID)
    except Exception:
        _log("ERROR open models.get\n" + traceback.format_exc())
    if not nt:
        QMessageBox.warning(mw, "eggrolls 卡面设置", "未找到笔记类型 eggrolls-JLPT10k-v3。")
        return
    qfmt = ""
    for t in nt.get("tmpls", []):
        if t.get("ord") == 0:
            qfmt = t.get("qfmt") or ""
            break
    dlg = SettingsDialog(mw, core.parse_config(qfmt))
    dlg.exec()
