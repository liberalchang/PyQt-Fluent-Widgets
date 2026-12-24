# coding:utf-8
import os
import subprocess
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from PySide6.QtCore import QAbstractAnimation, QCoreApplication, QEvent, QRect, Qt
from PySide6.QtGui import QColor, QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

import qfluentwidgets as q
from qfluentwidgets import (
    DensityMode,
    EmptyState,
    FluentIcon,
    MotionToken,
    NumberBox,
    PathMode,
    PathPicker,
    SemanticColor,
    Skeleton,
    SkeletonShape,
    StateView,
    StatusBadge,
    StatusBar,
    StatusLevel,
    Tag,
    TagVariant,
    Theme,
    UnitSpinBox,
    ViewState,
    clearWidgetDesignOverrides,
    designMetric,
    motionDuration,
    resetDesignTokens,
    semanticColor,
    setDensity,
    setReducedMotion,
    setSemanticColorOverride,
    setTheme,
    setThemeColor,
    setWidgetDensity,
    setWidgetReducedMotion,
    setWidgetSemanticColor,
)
from qfluentwidgets.components import widgets as qw


def _flush_events(ms: int = 0):
    if ms > 0:
        QTest.qWait(ms)
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()


def _send_key(widget: QWidget, key: Qt.Key):
    press = QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier)
    release = QKeyEvent(QEvent.KeyRelease, key, Qt.NoModifier)
    QApplication.sendEvent(widget, press)
    QApplication.sendEvent(widget, release)
    _flush_events()


class TestM3StatusAndInput(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        setThemeColor("#009faa")
        _flush_events()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        setThemeColor("#009faa")
        _flush_events()

    # ------------------------------------------------------------------
    # 0. Exports & NumPy-free import
    # ------------------------------------------------------------------
    def test_public_exports_and_numpy_free_import(self):
        names = (
            "StateView", "EmptyState", "ViewState",
            "Skeleton", "SkeletonShape",
            "StatusBadge", "StatusLevel",
            "Tag", "TagVariant",
            "StatusBar",
            "NumberBox", "UnitSpinBox",
            "PathPicker", "PathMode",
        )
        for name in names:
            self.assertTrue(hasattr(q, name), f"missing top-level export {name}")
            self.assertTrue(hasattr(qw, name), f"missing widgets export {name}")
            self.assertIs(getattr(q, name), getattr(qw, name))

        # Verify importing & instantiating all 9 components works with numpy blocked
        script = (
            "import os, sys\n"
            "os.environ['QT_QPA_PLATFORM'] = 'offscreen'\n"
            "sys.modules['numpy'] = None\n"
            "sys.path.insert(0, %r)\n"
            "from PySide6.QtWidgets import QApplication\n"
            "app = QApplication.instance() or QApplication([])\n"
            "from qfluentwidgets import (\n"
            "    StateView, EmptyState, Skeleton, StatusBadge, Tag,\n"
            "    StatusBar, NumberBox, UnitSpinBox, PathPicker,\n"
            ")\n"
            "ws = [\n"
            "    StateView(), EmptyState('空'), Skeleton(), StatusBadge('OK'),\n"
            "    Tag('T', closable=True), StatusBar(), NumberBox(),\n"
            "    UnitSpinBox(unit='m'), PathPicker(),\n"
            "]\n"
            "assert len(ws) == 9\n"
            "assert 'numpy' not in {k for k, v in sys.modules.items() if v is not None}\n"
            "print('NUMPY_FREE_M3_OK')\n"
        ) % (REPO_ROOT,)
        res = subprocess.run([sys.executable, "-B", "-c", script], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"stderr:\n{res.stderr}\nstdout:\n{res.stdout}")
        self.assertIn("NUMPY_FREE_M3_OK", res.stdout)

    # ------------------------------------------------------------------
    # 1. StatusBadge
    # ------------------------------------------------------------------
    def test_status_badge_levels_accessibility_elide_and_theme(self):
        b_ok = StatusBadge.success("服务运行中")
        b_warn = StatusBadge.warning("延迟偏高")
        b_err = StatusBadge.error("连接异常")
        b_info = StatusBadge.info("同步中", icon=FluentIcon.SYNC)
        b_neutral = StatusBadge("默认状态", "default")

        self.assertEqual(b_ok.level(), StatusLevel.SUCCESS)
        self.assertEqual(b_warn.level(), StatusLevel.WARNING)
        self.assertEqual(b_err.level(), StatusLevel.ERROR)
        self.assertEqual(b_info.level(), StatusLevel.INFO)
        self.assertEqual(b_neutral.level(), StatusLevel.NEUTRAL)

        # Not color-only: accessibleName contains semantic status label and text
        self.assertIn("成功", b_ok.accessibleName())
        self.assertIn("服务运行中", b_ok.accessibleName())
        self.assertIn("错误", b_err.accessibleName())

        # Empty text still retains semantic status in accessibleName
        b_empty = StatusBadge("", StatusLevel.WARNING, showDot=True)
        self.assertIn("警告", b_empty.accessibleName())

        # Invalid level rejected
        with self.assertRaises(ValueError):
            StatusBadge("x", "unknown_level")

        # Three densities update height
        setDensity(DensityMode.COMPACT)
        _flush_events()
        self.assertEqual(b_ok.height(), designMetric("badgeHeight"))
        h_compact = b_ok.height()
        setDensity(DensityMode.STANDARD)
        _flush_events()
        h_standard = b_ok.height()
        setDensity(DensityMode.COMFORTABLE)
        _flush_events()
        h_comfort = b_ok.height()
        self.assertTrue(h_compact < h_standard < h_comfort)

        # Live semantic color override + theme switch without rebuild
        fg_before, bg_before, _ = b_ok._resolveColors()
        setSemanticColorOverride(SemanticColor.SUCCESS, light="#123456", dark="#abcdef")
        _flush_events()
        fg_ov, _, _ = b_ok._resolveColors()
        self.assertEqual(fg_ov.name(), "#123456")
        setTheme(Theme.DARK)
        _flush_events()
        fg_dark, bg_dark, _ = b_ok._resolveColors()
        self.assertEqual(fg_dark.name(), "#abcdef")
        self.assertNotEqual(bg_before.name(), bg_dark.name())

        # Disabled state switches to disabled colors
        b_ok.setEnabled(False)
        fg_dis, _, _ = b_ok._resolveColors()
        self.assertEqual(fg_dis.name(), semanticColor(SemanticColor.TEXT_DISABLED).name())

        # Long Chinese text eliding + auto tooltip (without overwriting explicit tooltip)
        long_text = "这是一个非常非常长的中文状态徽标文本用于验证自动省略与提示功能"
        b_long = StatusBadge(long_text, StatusLevel.INFO, showDot=True)
        b_long.resize(90, b_long.height())
        b_long.show()
        _flush_events()
        b_long.repaint()
        self.assertTrue(b_long.isElided())
        self.assertEqual(b_long.toolTip(), long_text)

        b_long.setToolTip("自定义提示")
        b_long.resize(80, b_long.height())
        b_long.repaint()
        self.assertEqual(b_long.toolTip(), "自定义提示")
        b_long.close()
        b_long.deleteLater()
        _flush_events()

    # ------------------------------------------------------------------
    # 2. Tag
    # ------------------------------------------------------------------
    def test_tag_variants_closable_checkable_keyboard_and_isolation(self):
        t1 = Tag("激光点云", TagVariant.ACCENT, closable=True, checkable=True)
        t2 = Tag.error("异常帧", closable=True)
        closed_events = []
        toggled_events = []
        t1.closed.connect(lambda: closed_events.append("t1"))
        t1.toggled.connect(lambda checked: toggled_events.append(checked))
        t2.closed.connect(lambda: closed_events.append("t2"))

        self.assertIn("关闭", t1.closeButton.accessibleName())
        self.assertIn("激光点云", t1.closeButton.accessibleName())
        self.assertEqual(t1.closeButton.focusPolicy(), Qt.StrongFocus)
        self.assertEqual(t1.focusPolicy(), Qt.StrongFocus)
        self.assertEqual(t2.focusPolicy(), Qt.NoFocus)

        t1.show()
        t2.show()
        _flush_events()

        # Keyboard toggle on Tag via Space & Return
        t1.setFocus()
        _send_key(t1, Qt.Key_Space)
        self.assertTrue(t1.isChecked())
        _send_key(t1, Qt.Key_Return)
        self.assertFalse(t1.isChecked())
        self.assertEqual(toggled_events, [True, False])

        # Keyboard close on closeButton via Enter & Space (does not cross-fire t2)
        t1.closeButton.setFocus()
        _send_key(t1.closeButton, Qt.Key_Enter)
        _send_key(t1.closeButton, Qt.Key_Space)
        self.assertEqual(closed_events, ["t1", "t1"])

        # Disabled tag ignores both toggle and close
        t1.setEnabled(False)
        self.assertFalse(t1.closeButton.isEnabled())
        _send_key(t1, Qt.Key_Space)
        _send_key(t1.closeButton, Qt.Key_Space)
        self.assertFalse(t1.isChecked())
        self.assertEqual(len(closed_events), 2)

        # Long Chinese eliding & tooltip
        long_text = "用于测试三档密度与省略提示的超长中文标签内容字段"
        t_long = Tag(long_text, TagVariant.INFO, closable=True)
        t_long.resize(100, t_long.height())
        t_long.show()
        _flush_events()
        t_long.repaint()
        self.assertTrue(t_long.isElided())
        self.assertEqual(t_long.toolTip(), long_text)

        # Density + local override isolation
        setWidgetDensity(t1, DensityMode.COMFORTABLE)
        setWidgetDensity(t2, DensityMode.COMPACT)
        _flush_events()
        self.assertGreater(t1.height(), t2.height())
        clearWidgetDesignOverrides(t1)
        _flush_events()
        self.assertEqual(t1.height(), 26)

        t1.deleteLater()
        t2.deleteLater()
        t_long.deleteLater()
        _flush_events()

    # ------------------------------------------------------------------
    # 3. Skeleton
    # ------------------------------------------------------------------
    def test_skeleton_shapes_reduced_motion_and_lifecycle(self):
        sk_text = Skeleton.text(lines=3)
        sk_rect = Skeleton.rectangle(120, 60, radius=6)
        sk_circle = Skeleton.avatar()
        sk_img = Skeleton.image(200, 100)

        self.assertIsInstance(sk_rect.rect(), QRect)
        self.assertIsInstance(sk_img.rect(), QRect)

        self.assertEqual(sk_text.shape(), SkeletonShape.TEXT)
        self.assertEqual(sk_text.lineCount(), 3)
        self.assertEqual(sk_rect.size().width(), 120)
        self.assertEqual(sk_circle.width(), sk_circle.height())
        self.assertEqual(sk_img.shape(), SkeletonShape.IMAGE)

        # Animation starts when shown & motion enabled
        sk_text.show()
        _flush_events()
        self.assertTrue(sk_text.isAnimating())
        self.assertEqual(sk_text._animation.duration(), motionDuration(MotionToken.SKELETON))

        # Global reduced motion stops animation immediately
        setReducedMotion(True)
        _flush_events()
        self.assertFalse(sk_text.isAnimating())
        sk_text.start()  # must remain static while reduced motion is on
        self.assertFalse(sk_text.isAnimating())

        # Restoring motion restarts visible skeleton
        setReducedMotion(False)
        _flush_events()
        self.assertTrue(sk_text.isAnimating())

        # Local reduced motion affects only target skeleton
        setWidgetReducedMotion(sk_circle, True)
        sk_circle.show()
        _flush_events()
        self.assertFalse(sk_circle.isAnimating())
        self.assertTrue(sk_text.isAnimating())

        # Hide stops animation
        sk_text.hide()
        _flush_events()
        self.assertFalse(sk_text.isAnimating())

        # Manual stop
        sk_text.show()
        _flush_events()
        self.assertTrue(sk_text.isAnimating())
        sk_text.stop()
        self.assertFalse(sk_text.isAnimating())

        # Density changes avatar size & line height
        setDensity(DensityMode.COMPACT)
        _flush_events()
        av_compact = sk_circle.height()
        setDensity(DensityMode.COMFORTABLE)
        _flush_events()
        av_comfort = sk_circle.height()
        self.assertLess(av_compact, av_comfort)

        # Destroy cleans up animation without error
        sk_text.deleteLater()
        sk_rect.deleteLater()
        sk_circle.deleteLater()
        sk_img.deleteLater()
        _flush_events()

    # ------------------------------------------------------------------
    # 4. EmptyState & StateView
    # ------------------------------------------------------------------
    def test_empty_state_and_state_view_lifecycle_motion_focus(self):
        # Standalone EmptyState: 0, 1, multiple actions
        es = EmptyState("无匹配记录", "请调整筛选条件后重试", FluentIcon.SEARCH)
        self.assertEqual(es.actions(), [])
        calls = []
        es.setPrimaryAction("重置筛选", lambda: calls.append("reset"))
        self.assertEqual(len(es.actions()), 1)
        es.setSecondaryAction("新建记录", lambda: calls.append("new"))
        es.addAction("导入", lambda: calls.append("import"))
        self.assertEqual(len(es.actions()), 3)
        es.primaryButton().click()
        self.assertEqual(calls, ["reset"])
        es.clearActions()
        self.assertEqual(es.actions(), [])
        self.assertIn("无匹配记录", es.accessibleName())

        # StateView with persistent content widget
        content = QWidget()
        cl = QVBoxLayout(content)
        inner_edit = QLineEdit("原始文本")
        cl.addWidget(inner_edit)

        sv = StateView(content=content, state=ViewState.CONTENT)
        sv.resize(500, 400)
        sv.show()
        _flush_events()

        states_seen = []
        retries = []
        sv.stateChanged.connect(lambda s: states_seen.append(s))
        sv.retryRequested.connect(lambda: retries.append(True))
        sv.setRetryCallback(lambda: retries.append("cb"))

        # Check all 6 states
        self.assertIs(sv.contentWidget(), content)
        self.assertFalse(sv._loadingSpinner.aniGroup.state() == QAbstractAnimation.Running)

        # Switch with reduced motion -> immediate final state, no running fade animation
        setReducedMotion(True)
        inner_edit.setFocus()
        _flush_events()
        sv.setState(ViewState.ERROR)
        self.assertEqual(sv.state(), ViewState.ERROR)
        self.assertFalse(sv.isTransitionAnimating())
        self.assertIn("错误", sv.accessibleName())
        # Focus moved to retry button since focus was previously inside StateView
        retry_btn = sv.statusPanel().primaryButton()
        self.assertIsNotNone(retry_btn)
        self.assertIs(QApplication.focusWidget(), retry_btn)

        # Clicking retry triggers callback + signal
        retry_btn.click()
        self.assertEqual(retries, ["cb", True])

        # OFFLINE, NO_PERMISSION, EMPTY, LOADING
        sv.setState(ViewState.OFFLINE)
        self.assertIn("离线", sv.accessibleName())
        sv.setState(ViewState.NO_PERMISSION)
        self.assertIn("无权限", sv.accessibleName())
        sv.setState(ViewState.EMPTY, title="空列表")
        self.assertIn("空列表", sv.accessibleName())
        sv.setState(ViewState.LOADING)
        self.assertIn("加载中", sv.accessibleName())
        # Spinner must NOT run under reduced motion
        self.assertNotEqual(sv._loadingSpinner.aniGroup.state(), QAbstractAnimation.Running)

        # Return to CONTENT -> original widget intact & value preserved
        sv.setState(ViewState.CONTENT)
        self.assertIs(sv.contentWidget(), content)
        self.assertEqual(inner_edit.text(), "原始文本")

        # Action visibility & clear
        sv.setState(ViewState.ERROR)
        sv.setStateActionsVisible(ViewState.ERROR, False)
        self.assertFalse(sv.statusPanel().areActionsVisible())
        sv.setStateActionsVisible(ViewState.ERROR, True)
        self.assertTrue(sv.statusPanel().areActionsVisible())
        sv.clearStateActions(ViewState.ERROR)
        self.assertEqual(sv.statusPanel().actions(), [])

        # Enable motion and verify fade animation starts, then stops immediately when reduced motion toggles on
        setReducedMotion(False)
        sv.setState(ViewState.EMPTY)
        self.assertTrue(sv.isTransitionAnimating())
        setReducedMotion(True)
        _flush_events()
        self.assertFalse(sv.isTransitionAnimating())

        # Destroy safety: subsequent global token changes do not crash
        sv.deleteLater()
        es.deleteLater()
        _flush_events()
        setTheme(Theme.DARK)
        setDensity(DensityMode.COMPACT)
        _flush_events()

    # ------------------------------------------------------------------
    # 5. StatusBar
    # ------------------------------------------------------------------
    def test_status_bar_messages_timeout_cancel_density_and_cleanup(self):
        sb = StatusBar()
        sb.resize(260, sb.height())
        self.assertTrue(sb.isEmpty())

        msgs = []
        sb.messageChanged.connect(lambda m: msgs.append(m))

        sb.setPersistentMessage("基础就绪信息")
        self.assertEqual(sb.currentMessage(), "基础就绪信息")
        self.assertFalse(sb.isEmpty())

        # Left / permanent widgets + separator
        left_lbl = QLabel("左")
        perm_badge = StatusBadge.success("在线")
        sep = sb.addSeparator(permanent=True)
        sb.addWidget(left_lbl)
        sb.addPermanentWidget(perm_badge)
        self.assertEqual(len(sb.widgets()), 3)

        # Long message elides with tooltip and does not push bar wider
        long_msg = "这是一段非常非常长的中文状态栏消息用于确保在窄窗口中不会截断或撑爆布局"
        sb.showMessage(long_msg)
        sb.show()
        _flush_events()
        sb.messageLabel().resize(100, sb.height())
        sb.messageLabel()._refreshElide()
        self.assertTrue(sb.messageLabel().isElided())
        self.assertEqual(sb.messageLabel().toolTip(), long_msg)

        # Timed message auto-restores persistent message
        sb.showMessage("临时提示", timeout=60)
        self.assertTrue(sb.isMessageTimerActive())
        _flush_events(120)
        self.assertFalse(sb.isMessageTimerActive())
        self.assertEqual(sb.currentMessage(), "基础就绪信息")

        # Cancelable timer
        sb.showMessage("将被清除", timeout=5000)
        self.assertTrue(sb.isMessageTimerActive())
        sb.clearMessage()
        self.assertFalse(sb.isMessageTimerActive())
        self.assertEqual(sb.currentMessage(), "基础就绪信息")

        # Remove widget
        sb.removeWidget(sep)
        self.assertNotIn(sep, sb.widgets())
        sep.deleteLater()

        # Three density heights
        setDensity(DensityMode.COMPACT)
        _flush_events()
        h1 = sb.height()
        setDensity(DensityMode.STANDARD)
        _flush_events()
        h2 = sb.height()
        setDensity(DensityMode.COMFORTABLE)
        _flush_events()
        h3 = sb.height()
        self.assertTrue(h1 < h2 < h3)

        # Destroy with active timer must not leave active callbacks
        sb.showMessage("销毁测试", timeout=30)
        sb.deleteLater()
        _flush_events(80)

    # ------------------------------------------------------------------
    # 6. NumberBox
    # ------------------------------------------------------------------
    def test_number_box_precision_keyboard_validation_and_states(self):
        # Decimal precision stepping (0.1 + 0.2 == 0.3)
        nb = NumberBox(value=0.1, minimum=0.0, maximum=1.0, step=0.1, decimals=2)
        nb.setAccessibleName("增益")
        self.assertEqual(nb.lineEdit().accessibleName(), "增益")
        self.assertEqual(nb.focusPolicy(), Qt.StrongFocus)

        emitted = []
        nb.valueChanged.connect(lambda v: emitted.append(v))
        nb.stepUp()
        nb.stepUp()
        self.assertAlmostEqual(nb.value(), 0.3, places=6)
        self.assertEqual(nb.lineEdit().text(), "0.30")

        # Keyboard arrows, PageUp/Down, Home/End
        nb.show()
        nb.setFocus()
        _send_key(nb.lineEdit(), Qt.Key_Up)
        self.assertAlmostEqual(nb.value(), 0.4, places=6)
        _send_key(nb.lineEdit(), Qt.Key_Down)
        self.assertAlmostEqual(nb.value(), 0.3, places=6)
        _send_key(nb.lineEdit(), Qt.Key_End)
        self.assertAlmostEqual(nb.value(), 1.0, places=6)
        _send_key(nb.lineEdit(), Qt.Key_Home)
        self.assertAlmostEqual(nb.value(), 0.0, places=6)

        # Invalid text reverts & shows inline error
        nb.setValue(0.5)
        nb.lineEdit().setText("abc")
        _send_key(nb.lineEdit(), Qt.Key_Return)
        self.assertTrue(nb.isError())
        self.assertIn("有效数字", nb.errorMessage())
        self.assertAlmostEqual(nb.value(), 0.5, places=6)
        self.assertEqual(nb.lineEdit().text(), "0.50")

        # Escape clears error & reverts
        nb.lineEdit().setText("0.7")
        _send_key(nb.lineEdit(), Qt.Key_Escape)
        self.assertFalse(nb.isError())
        self.assertEqual(nb.lineEdit().text(), "0.50")

        # Out-of-range clamp mode
        nb.lineEdit().setText("99")
        _send_key(nb.lineEdit(), Qt.Key_Return)
        self.assertFalse(nb.isError())
        self.assertAlmostEqual(nb.value(), 1.0, places=6)

        # Out-of-range error mode (does not overwrite value)
        nb_err = NumberBox(value=50, minimum=10, maximum=90, clampOnOutOfRange=False)
        nb_err.lineEdit().setText("150")
        _send_key(nb_err.lineEdit(), Qt.Key_Return)
        self.assertTrue(nb_err.isError())
        self.assertIn("10", nb_err.errorMessage())
        self.assertEqual(nb_err.value(), 50.0)

        # Range validation error
        with self.assertRaises(ValueError):
            nb_err.setRange(100, 10)

        # readOnly & disabled block edits/stepping
        nb.setReadOnly(True)
        before = nb.value()
        nb.stepDown()
        _send_key(nb.lineEdit(), Qt.Key_Down)
        self.assertEqual(nb.value(), before)
        self.assertFalse(nb.upButton().isEnabled())
        self.assertFalse(nb.downButton().isEnabled())

        nb.setReadOnly(False)
        nb.setEnabled(False)
        nb.stepDown()
        self.assertEqual(nb.value(), before)

        nb.deleteLater()
        nb_err.deleteLater()
        _flush_events()

    # ------------------------------------------------------------------
    # 7. UnitSpinBox
    # ------------------------------------------------------------------
    def test_unit_spin_box_conversion_readonly_and_accessibility(self):
        # Convertible units
        usb = UnitSpinBox(
            value=1.5,
            units=[("mm", 0.001), ("cm", 0.01), ("m", 1.0)],
            unit="m",
            minimum=0.0,
            maximum=10.0,
            step=0.1,
            decimals=3,
        )
        usb.setAccessibleName("距离")
        self.assertEqual(usb.accessibleName(), "距离 (m)")
        self.assertEqual(usb.lineEdit().accessibleName(), "距离 (m)")
        self.assertAlmostEqual(usb.baseValue(), 1.5, places=6)

        units_emitted = []
        usb.unitChanged.connect(lambda u: units_emitted.append(u))
        usb.setUnit("mm")
        self.assertEqual(usb.unit(), "mm")
        self.assertAlmostEqual(usb.value(), 1500.0, places=3)
        self.assertAlmostEqual(usb.maximum(), 10000.0, places=3)
        self.assertEqual(usb.accessibleName(), "距离 (mm)")
        self.assertEqual(units_emitted, ["mm"])

        usb.setUnit("m")
        self.assertAlmostEqual(usb.value(), 1.5, places=3)

        # Static single unit is non-editable
        static_u = UnitSpinBox(value=25, unit="°C", minimum=-50, maximum=100, decimals=1)
        self.assertTrue(static_u._unitLabel.isVisibleTo(static_u) or not static_u._unitLabel.isHidden())
        self.assertTrue(static_u._unitCombo.isHidden())
        self.assertEqual(static_u._unitLabel.textInteractionFlags(), Qt.NoTextInteraction)
        self.assertIn("°C", static_u.accessibleName())

        # Multiple units without conversion factors
        no_conv = UnitSpinBox(value=10, units=["ms", "s"], unit="ms", convertOnUnitChange=False)
        no_conv.setUnit("s")
        self.assertEqual(no_conv.value(), 10.0)

        # Disabled/readOnly locks unit combo
        usb.setReadOnly(True)
        self.assertFalse(usb._unitCombo.isEnabled())
        usb.setReadOnly(False)
        self.assertTrue(usb._unitCombo.isEnabled())
        usb.setEnabled(False)
        self.assertFalse(usb._unitCombo.isEnabled())

        # Unknown unit rejected
        with self.assertRaises(ValueError):
            usb.setUnit("km")

        usb.deleteLater()
        static_u.deleteLater()
        no_conv.deleteLater()
        _flush_events()

    # ------------------------------------------------------------------
    # 8. PathPicker
    # ------------------------------------------------------------------
    def test_path_picker_modes_dialog_mock_validation_and_keyboard(self):
        with tempfile.TemporaryDirectory() as tmp:
            file_path = os.path.join(tmp, "sample.txt")
            with open(file_path, "w", encoding="utf-8") as f:
                f.write("ok")
            missing_file = os.path.join(tmp, "missing.txt")
            missing_parent = os.path.join(tmp, "no_such_dir", "out.json")
            save_ok = os.path.join(tmp, "result.json")

            # Injectable mock dialog handler
            calls = []
            def mock_dialog(parent, mode, start_dir, caption, name_filter):
                calls.append((mode, start_dir, caption, name_filter))
                return file_path

            pp = PathPicker(
                mode=PathMode.FILE,
                filter="文本 (*.txt)",
                placeholder="请选择文件",
                dialogHandler=mock_dialog,
            )
            changed = []
            submitted = []
            pp.pathChanged.connect(lambda p: changed.append(p))
            pp.pathSubmitted.connect(lambda p: submitted.append(p))

            self.assertEqual(pp.browseButton.focusPolicy(), Qt.StrongFocus)
            self.assertIn("浏览文件", pp.browseButton.accessibleName())

            # Trigger browse button via keyboard Space
            pp.show()
            _flush_events()
            pp.browseButton.setFocus()
            _send_key(pp.browseButton, Qt.Key_Space)
            self.assertEqual(pp.path(), file_path)
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][0], PathMode.FILE)
            self.assertEqual(submitted, [file_path])
            self.assertFalse(pp.isError())

            # File validation errors
            pp.setPath(missing_file, validate=True)
            self.assertTrue(pp.isError())
            self.assertIn("不存在", pp.errorMessage())

            pp.setPath(tmp, validate=True)
            self.assertTrue(pp.isError())
            self.assertIn("不是文件", pp.errorMessage())

            # Clear button works
            pp.clearButton().click()
            self.assertEqual(pp.path(), "")
            self.assertFalse(pp.isError())

            # Folder mode validation
            fp = PathPicker(mode=PathMode.FOLDER)
            fp.setPath(tmp, validate=True)
            self.assertFalse(fp.isError())
            fp.setPath(file_path, validate=True)
            self.assertTrue(fp.isError())
            self.assertIn("不是文件夹", fp.errorMessage())

            # Save mode validation
            sp = PathPicker(mode=PathMode.SAVE)
            sp.setPath(save_ok, validate=True)
            self.assertFalse(sp.isError())
            sp.setPath(tmp, validate=True)
            self.assertTrue(sp.isError())
            self.assertIn("文件夹", sp.errorMessage())
            sp.setPath(missing_parent, validate=True)
            self.assertTrue(sp.isError())
            self.assertIn("目标文件夹不存在", sp.errorMessage())

            # Long path preserves full text() and sets tooltip
            long_path = os.path.join(tmp, "very_long_subdir_name_alpha_beta_gamma", "deep_file_name_for_elide.pcd")
            pp.setPath(long_path, validate=False)
            self.assertEqual(pp.path(), long_path)
            self.assertEqual(pp.lineEdit().toolTip(), long_path)

            # Browse button visibility/disable & readOnly
            pp.setBrowseButtonEnabled(False)
            self.assertFalse(pp.browseButton.isEnabled())
            self.assertEqual(pp.openDialog(), "")
            pp.setBrowseButtonVisible(False)
            self.assertTrue(pp.browseButton.isHidden())
            pp.setBrowseButtonVisible(True)
            pp.setBrowseButtonEnabled(True)
            pp.setReadOnly(True)
            self.assertFalse(pp.browseButton.isEnabled())

            pp.deleteLater()
            fp.deleteLater()
            sp.deleteLater()
            _flush_events()

    # ------------------------------------------------------------------
    # 9. Cross-instance & destroy safety check
    # ------------------------------------------------------------------
    def test_cross_instance_isolation_and_density_switch(self):
        a = QWidget()
        b = QWidget()
        nb_a = NumberBox(a)
        nb_b = NumberBox(b)
        sb_a = StatusBar(a)
        sb_b = StatusBar(b)
        tag_a = Tag("A", parent=a, closable=True)
        tag_b = Tag("B", parent=b, closable=True)

        setWidgetDensity(a, DensityMode.COMPACT)
        setWidgetDensity(b, DensityMode.COMFORTABLE)
        _flush_events()

        self.assertLess(nb_a.inputFrame().height(), nb_b.inputFrame().height())
        self.assertLess(sb_a.height(), sb_b.height())
        self.assertLess(tag_a.height(), tag_b.height())

        # Local semantic color override isolated
        setWidgetSemanticColor(a, SemanticColor.ERROR, light="#aa0000", dark="#ff5555")
        self.assertEqual(semanticColor(SemanticColor.ERROR, Theme.LIGHT, nb_a).name(), "#aa0000")
        self.assertNotEqual(semanticColor(SemanticColor.ERROR, Theme.LIGHT, nb_b).name(), "#aa0000")

        a.deleteLater()
        b.deleteLater()
        _flush_events()
        # Global theme/density updates after destroy must not error
        setTheme(Theme.DARK)
        setDensity(DensityMode.STANDARD)
        _flush_events()

    # ------------------------------------------------------------------
    # 10. Demo window smoke test (offscreen, with show + grab matrix)
    # ------------------------------------------------------------------
    def test_demo_window_smoke(self):
        from examples.widgets.status_input_demo import M3StatusInputDemoWindow

        errors = []
        old_hook = sys.excepthook
        sys.excepthook = lambda exc_type, exc_val, exc_tb: errors.append((exc_type, exc_val))
        try:
            win = M3StatusInputDemoWindow()
            win.resize(980, 720)
            win.show()
            _flush_events()

            for st in (
                ViewState.LOADING,
                ViewState.EMPTY,
                ViewState.ERROR,
                ViewState.OFFLINE,
                ViewState.NO_PERMISSION,
                ViewState.CONTENT,
            ):
                win.state_view.setState(st, animate=False)
                _flush_events(20)
                pm = win.grab()
                self.assertFalse(pm.isNull())

            win.state_view.setState(ViewState.LOADING, animate=False)
            for theme in (Theme.LIGHT, Theme.DARK):
                setTheme(theme)
                for mode in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
                    setDensity(mode)
                    _flush_events(20)
                    self.assertFalse(win.grab().isNull())

            setReducedMotion(True)
            _flush_events()

            win.close()
            win.deleteLater()
            _flush_events()
        finally:
            sys.excepthook = old_hook

        self.assertEqual(errors, [], f"Uncaught exceptions during demo render: {errors}")

    # ------------------------------------------------------------------
    # 11. Regressions from review round 1
    # ------------------------------------------------------------------
    def test_skeleton_all_shapes_paint_and_grab_without_exception(self):
        errors = []
        old_hook = sys.excepthook
        sys.excepthook = lambda exc_type, exc_val, exc_tb: errors.append((exc_type, exc_val))
        try:
            shapes = [
                Skeleton.text(lines=3, width=160),
                Skeleton.rectangle(120, 40),
                Skeleton.circle(48),
                Skeleton.image(140, 80),
            ]
            for sk in shapes:
                self.assertIsInstance(sk.rect(), QRect)
                sk.show()
                _flush_events(30)
                pm = sk.grab()
                self.assertFalse(pm.isNull())
                self.assertGreater(pm.width(), 0)
                sk.close()
                sk.deleteLater()
            _flush_events()
        finally:
            sys.excepthook = old_hook
        self.assertEqual(errors, [], f"Uncaught paint exceptions: {errors}")

    def test_reparent_in_and_out_of_local_override_container_all_9(self):
        host = QWidget()
        setWidgetDensity(host, DensityMode.COMPACT)
        setWidgetSemanticColor(host, SemanticColor.TEXT_PRIMARY, light="#ff0000", dark="#00ff00")

        badge = StatusBadge.success("运行")
        tag = Tag("标签", closable=True)
        skel = Skeleton.text(lines=1)
        sbar = StatusBar()
        nb = NumberBox(value=5)
        usb = UnitSpinBox(value=5, unit="m")
        pp = PathPicker()
        es = EmptyState("空", "描述", FluentIcon.SEARCH)
        sv = StateView(content=QLabel("ok"), state=ViewState.EMPTY)

        all_widgets = [badge, tag, skel, sbar, nb, usb, pp, es, sv]
        for w in all_widgets:
            w.setParent(host)
            w.show()
        _flush_events()

        self.assertEqual(badge.height(), 20)
        self.assertEqual(tag.height(), 22)
        self.assertEqual(skel.height(), 12)
        self.assertEqual(sbar.height(), 24)
        self.assertEqual(nb.inputFrame().height(), 28)
        self.assertEqual(usb.inputFrame().height(), 28)
        self.assertEqual(pp._frame.height(), 28)
        self.assertEqual(es._iconWidget.height(), 36)
        self.assertEqual(sv.statusPanel()._iconWidget.height(), 36)
        self.assertEqual(nb.lineEdit().palette().color(nb.lineEdit().foregroundRole()).name(), "#ff0000")
        self.assertEqual(usb.lineEdit().palette().color(usb.lineEdit().foregroundRole()).name(), "#ff0000")
        self.assertEqual(pp.lineEdit().palette().color(pp.lineEdit().foregroundRole()).name(), "#ff0000")

        # Reparent out of host -> revert to STANDARD global metrics & default color
        for w in all_widgets:
            w.setParent(None)
        _flush_events()

        self.assertEqual(badge.height(), 24)
        self.assertEqual(tag.height(), 26)
        self.assertEqual(skel.height(), 14)
        self.assertEqual(sbar.height(), 30)
        self.assertEqual(nb.inputFrame().height(), 32)
        self.assertEqual(usb.inputFrame().height(), 32)
        self.assertEqual(pp._frame.height(), 32)
        self.assertEqual(es._iconWidget.height(), 48)
        self.assertEqual(sv.statusPanel()._iconWidget.height(), 48)
        self.assertNotEqual(nb.lineEdit().palette().color(nb.lineEdit().foregroundRole()).name(), "#ff0000")

        for w in all_widgets:
            w.deleteLater()
        host.deleteLater()
        _flush_events()

    def test_number_box_and_unit_spin_box_non_finite_and_invalid_inputs(self):
        # Constructor with NaN / ±inf / invalid value falls back safely with error
        for bad in (float("nan"), float("inf"), float("-inf"), "nan", "abc", None):
            nb_bad = NumberBox(value=bad, minimum=0, maximum=100)
            self.assertTrue(nb_bad.isError(), f"expected error for initial value {bad!r}")
            self.assertEqual(nb_bad.value(), 0.0)
            nb_bad.deleteLater()

        nb = NumberBox(value=42, minimum=0, maximum=100)
        for bad in (float("nan"), float("inf"), float("-inf"), "nan", "inf", "abc", None):
            nb.setValue(bad)
            self.assertTrue(nb.isError(), f"expected error for setValue({bad!r})")
            self.assertEqual(nb.value(), 42.0)

        # Invalid configuration constraints raise clean ValueError (never decimal.InvalidOperation)
        for bad in (float("nan"), float("inf"), float("-inf"), "abc", None):
            with self.assertRaises(ValueError):
                nb.setMinimum(bad)
            with self.assertRaises(ValueError):
                nb.setMaximum(bad)
            with self.assertRaises(ValueError):
                nb.setRange(bad, 10)
            with self.assertRaises(ValueError):
                nb.setStep(bad)
        for bad in ("abc", None, True, -1):
            with self.assertRaises(ValueError):
                nb.setDecimals(bad)

        usb = UnitSpinBox(value=1, units=[("mm", 0.001), ("m", 1.0)], unit="m")
        for bad in (float("nan"), float("inf"), "abc", 0, -2):
            with self.assertRaises(ValueError):
                usb.setUnits([("mm", bad), ("m", 1.0)])
        usb.setValue(float("nan"))
        self.assertTrue(usb.isError())
        self.assertEqual(usb.value(), 1.0)

        nb.deleteLater()
        usb.deleteLater()
        _flush_events()

    def test_path_picker_stale_error_and_invalid_dialog_submit(self):
        with tempfile.TemporaryDirectory() as tmp:
            existing_file = os.path.join(tmp, "ok.txt")
            with open(existing_file, "w", encoding="utf-8") as f:
                f.write("data")
            missing_file = os.path.join(tmp, "missing.txt")

            pp = PathPicker(mode=PathMode.FILE)
            pp.setPath(missing_file, validate=True)
            self.assertTrue(pp.isError())

            # Programmatic setPath to existing file clears stale error even with validate=None
            pp.setPath(existing_file)
            self.assertFalse(pp.isError())
            self.assertEqual(pp.errorMessage(), "")

            # setMode/setMustExist revalidate when an error is active
            pp.setPath(tmp, validate=True)
            self.assertTrue(pp.isError())
            pp.setMode(PathMode.FOLDER)
            self.assertFalse(pp.isError())

            pp.setPath(missing_file, validate=True)
            self.assertTrue(pp.isError())
            pp.setMustExist(False)
            self.assertFalse(pp.isError())

            # openDialog returning invalid path must keep error and NOT emit pathSubmitted
            submitted = []
            pp2 = PathPicker(
                mode=PathMode.FILE,
                dialogHandler=lambda *args: missing_file,
            )
            pp2.pathSubmitted.connect(lambda p: submitted.append(p))
            pp2.openDialog()
            self.assertTrue(pp2.isError())
            self.assertEqual(submitted, [])

            # Switching dialog to valid file DOES emit pathSubmitted
            pp2.setDialogHandler(lambda *args: existing_file)
            pp2.openDialog()
            self.assertFalse(pp2.isError())
            self.assertEqual(submitted, [existing_file])

            pp.deleteLater()
            pp2.deleteLater()
            _flush_events()

    def test_state_view_preserves_external_action_connections(self):
        sv = StateView(content=QLabel("content"), state=ViewState.CONTENT)
        sv.setState(ViewState.ERROR, animate=False)

        user_hits = []
        internal_hits = []
        sv.setRetryCallback(lambda: internal_hits.append("retry1"))
        btn = sv.statusPanel().primaryButton()
        self.assertIsNotNone(btn)
        btn.clicked.connect(lambda: user_hits.append("user"))

        # Cycle states and update internal retry callback
        sv.setState(ViewState.LOADING, animate=False)
        sv.setState(ViewState.ERROR, animate=False)
        sv.setRetryCallback(lambda: internal_hits.append("retry2"))
        sv.configureState(ViewState.ERROR, primaryText="再试一次")

        sv.statusPanel().primaryButton().click()
        self.assertEqual(user_hits, ["user"])
        self.assertEqual(internal_hits, ["retry2"])

        sv.deleteLater()
        _flush_events()


if __name__ == "__main__":
    unittest.main()
