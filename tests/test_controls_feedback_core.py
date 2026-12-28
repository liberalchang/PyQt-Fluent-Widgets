# coding:utf-8
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from qfluentwidgets.common.config import Theme, qconfig
from qfluentwidgets.components.widgets.feedback_notification import (
    IndeterminateProgressToast,
    Pager,
    ProgressInfoBar,
    ProgressToast,
    RoundProgressInfoBar,
    SimpleToastView,
    Toast,
)
from qfluentwidgets.components.widgets.feedback_progress import (
    FilledProgressBar,
    IndeterminateProgressPushButton,
    IndeterminateProgressRingDialog,
    MultiSegmentProgressRing,
    ProgressPushButton,
    RadialGauge,
    RingSegment,
    StepProgressBar,
    StepStatus,
)
from qfluentwidgets.components.widgets.info_bar import InfoBarIcon, InfoBarPosition


def _ensure_app():
    return QApplication.instance() or QApplication([])


class TestFeedbackProgress(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _ensure_app()

    def tearDown(self):
        qconfig.set(qconfig.themeMode, Theme.LIGHT, save=False)

    def test_progress_push_button_bounds_and_signals(self):
        btn = ProgressPushButton("Upload", minimum=10, maximum=110, useAni=False)
        values = []
        finished = []
        btn.valueChanged.connect(values.append)
        btn.finished.connect(lambda: finished.append(True))

        btn.setValue(-50)
        self.assertEqual(btn.value(), 10)
        self.assertEqual(btn.progress(), 0.0)

        btn.setValue(60)
        self.assertEqual(btn.value(), 60)
        self.assertAlmostEqual(btn.progress(), 0.5)
        self.assertEqual(values, [60])

        btn.setProgressTextVisible(True)
        btn.setBarStyle("bottom")
        btn.show()
        self.assertFalse(btn.grab().isNull())

        btn.setValue(999)
        self.assertEqual(btn.value(), 110)
        self.assertEqual(btn.progress(), 1.0)
        self.assertEqual(len(finished), 1)

        btn.pause()
        self.assertTrue(btn.isPaused())
        btn.error()
        self.assertTrue(btn.isError())
        btn.resume()
        self.assertFalse(btn.isPaused())
        self.assertFalse(btn.isError())

        # Degenerate range (min == max) must not divide by zero
        btn.setRange(50, 50)
        self.assertEqual(btn.progress(), 0.0)
        self.assertFalse(btn.grab().isNull())
        btn.close()
        btn.deleteLater()

    def test_indeterminate_progress_push_button_lifecycle(self):
        btn = IndeterminateProgressPushButton("Save", loadingText="Saving...")
        states = []
        clicks = []
        btn.loadingChanged.connect(states.append)
        btn.clicked.connect(lambda: clicks.append(True))

        btn.show()
        self.assertFalse(btn.isLoading())
        self.assertFalse(btn.isAnimating())

        btn.start()
        self.assertTrue(btn.isLoading())
        self.assertEqual(btn.text(), "Saving...")
        self.assertTrue(btn.isAnimating())
        self.assertEqual(states, [True])
        self.assertFalse(btn.grab().isNull())

        # Clicking while loading is suppressed by default
        QTest.mouseClick(btn, Qt.LeftButton)
        self.assertEqual(clicks, [])

        # Hiding stops busy animation; showing resumes it
        btn.hide()
        self.assertFalse(btn.isAnimating())
        btn.show()
        self.assertTrue(btn.isAnimating())

        # Disabling stops animation
        btn.setEnabled(False)
        self.assertFalse(btn.isAnimating())
        btn.setEnabled(True)
        self.assertTrue(btn.isAnimating())

        btn.stop()
        self.assertFalse(btn.isLoading())
        self.assertEqual(btn.text(), "Save")
        self.assertFalse(btn.isAnimating())
        self.assertEqual(states, [True, False])
        btn.close()
        btn.deleteLater()

    def test_filled_progress_bar_states_and_theme(self):
        bar = FilledProgressBar(useAni=False, height=20)
        bar.resize(240, 20)
        bar.setRange(0, 200)
        bar.setValue(100)
        self.assertEqual(bar.valText(), "50%")
        bar.show()
        self.assertFalse(bar.grab().isNull())

        qconfig.set(qconfig.themeMode, Theme.DARK, save=False)
        bar.pause()
        self.assertTrue(bar.isPaused())
        self.assertFalse(bar.grab().isNull())

        bar.error()
        self.assertTrue(bar.isError())
        bar.resume()
        self.assertFalse(bar.isPaused())
        self.assertFalse(bar.isError())

        bar.setRange(10, 10)
        self.assertEqual(bar.valText(), "")
        self.assertFalse(bar.grab().isNull())
        bar.close()
        bar.deleteLater()

    def test_step_progress_bar_navigation_and_orientation(self):
        steps = ["Draft", ("Review", "Peer check"), {"title": "Publish"}]
        bar = StepProgressBar(steps)
        bar.resize(400, 80)
        changed = []
        clicked = []
        bar.currentStepChanged.connect(changed.append)
        bar.stepClicked.connect(clicked.append)

        self.assertEqual(bar.count(), 3)
        self.assertEqual(bar.currentStep(), 0)
        self.assertEqual(bar.stepStatus(0), StepStatus.ACTIVE)
        self.assertEqual(bar.stepStatus(1), StepStatus.PENDING)

        bar.nextStep()
        self.assertEqual(bar.currentStep(), 1)
        self.assertEqual(bar.stepStatus(0), StepStatus.COMPLETED)
        bar.setCurrentStep(99)
        self.assertEqual(bar.currentStep(), 2)
        bar.previousStep()
        self.assertEqual(bar.currentStep(), 1)
        bar.setStepStatus(2, StepStatus.ERROR)
        self.assertEqual(bar.stepStatus(2), StepStatus.ERROR)

        bar.show()
        bar.setClickable(True)
        self.assertFalse(bar.grab().isNull())

        # Click first node
        self.assertTrue(len(bar._nodeCenters) == 3)
        pt = bar._nodeCenters[0].toPoint()
        QTest.mouseClick(bar, Qt.LeftButton, pos=pt)
        self.assertEqual(clicked, [0])
        self.assertEqual(bar.currentStep(), 0)

        # Vertical layout & keyboard
        bar.setOrientation(Qt.Vertical)
        bar.resize(220, 200)
        self.assertFalse(bar.grab().isNull())
        QTest.keyClick(bar, Qt.Key_Down)
        self.assertEqual(bar.currentStep(), 1)
        bar.reset()
        self.assertEqual(bar.currentStep(), 0)
        self.assertEqual(bar.stepStatus(2), StepStatus.PENDING)
        self.assertTrue(len(changed) >= 4)

        bar.close()
        bar.deleteLater()

    def test_multi_segment_progress_ring(self):
        ring = MultiSegmentProgressRing(useAni=False)
        events = []
        ring.segmentsChanged.connect(lambda: events.append("changed"))
        ring.setSegments([
            RingSegment(30, QColor("#0078d4"), "Code"),
            (20, "#107c10", "Tests"),
            {"value": -5, "color": "#d13438", "label": "Zeroed"},
        ])
        self.assertEqual(ring.total(), 50.0)
        self.assertEqual(len(ring.segments()), 3)
        self.assertEqual(ring.segments()[2].value, 0.0)
        ring.setCenterText("50", "Tasks")
        ring.show()
        self.assertFalse(ring.grab().isNull())

        # Explicit total larger than sum
        ring.setTotal(100)
        self.assertEqual(ring.total(), 100.0)
        self.assertFalse(ring.grab().isNull())

        # Empty segments must render safely
        ring.clearSegments()
        self.assertEqual(ring.segments(), [])
        self.assertFalse(ring.grab().isNull())
        self.assertGreaterEqual(len(events), 2)
        ring.close()
        ring.deleteLater()

    def test_radial_gauge_clamping_and_zones(self):
        gauge = RadialGauge(minimum=0, maximum=100, unit="%", title="CPU", useAni=False)
        values = []
        gauge.valueChanged.connect(values.append)
        gauge.setZones([(50, "#107c10"), (80, "#ffaa44"), (100, "#d13438")])
        gauge.setShowNeedle(True)
        gauge.setValue(65)
        self.assertEqual(gauge.value(), 65.0)
        self.assertEqual(values, [65.0])
        gauge.setValue(250)
        self.assertEqual(gauge.value(), 100.0)
        gauge.setValue(-10)
        self.assertEqual(gauge.value(), 0.0)
        gauge.show()
        self.assertFalse(gauge.grab().isNull())

        # Degenerate range
        gauge.setRange(5, 5)
        self.assertEqual(gauge.value(), 5.0)
        self.assertFalse(gauge.grab().isNull())
        gauge.close()
        gauge.deleteLater()

    def test_indeterminate_progress_ring_dialog_lifecycle(self):
        host = QWidget()
        host.resize(640, 480)
        host.show()

        dlg = IndeterminateProgressRingDialog("Loading", "Fetching items...", parent=host)
        canceled = []
        dlg.canceled.connect(lambda: canceled.append(True))

        self.assertEqual(dlg.title(), "Loading")
        self.assertEqual(dlg.content(), "Fetching items...")
        dlg.setTitle("Working")
        dlg.setContent("Almost done")
        self.assertEqual(dlg.title(), "Working")
        self.assertEqual(dlg.content(), "Almost done")

        dlg.show()
        self.assertTrue(dlg.isRunning())
        self.assertFalse(dlg.grab().isNull())

        dlg.hide()
        self.assertFalse(dlg.isRunning())

        dlg.show()
        self.assertTrue(dlg.isRunning())
        dlg.finish()
        self.assertFalse(dlg.isRunning())

        # Cancel emits canceled
        dlg2 = IndeterminateProgressRingDialog("Wait", "", parent=host)
        dlg2.canceled.connect(lambda: canceled.append(True))
        dlg2.show()
        dlg2.reject()
        self.assertFalse(dlg2.isRunning())
        self.assertEqual(len(canceled), 1)

        dlg.deleteLater()
        dlg2.deleteLater()
        host.close()
        host.deleteLater()


class TestFeedbackNotificationAndPager(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _ensure_app()

    def test_progress_info_bar_and_round_variant(self):
        host = QWidget()
        host.resize(640, 480)
        host.show()

        bar = ProgressInfoBar(
            InfoBarIcon.INFORMATION, "Downloading", "file.zip",
            duration=-1, position=InfoBarPosition.NONE, parent=host,
            minimum=0, maximum=100, autoCloseOnFinish=False,
        )
        finished = []
        bar.finished.connect(lambda: finished.append(True))
        bar.setProgressTextVisible(True)
        bar.show()
        bar.setValue(40)
        self.assertEqual(bar.value(), 40)
        self.assertEqual(bar.progressTextLabel.text(), "40%")
        bar.setValue(150)
        self.assertEqual(bar.value(), 100)
        self.assertEqual(len(finished), 1)
        bar.pause()
        bar.error()
        bar.resume()
        self.assertFalse(bar.grab().isNull())
        bar.close()

        rbar = RoundProgressInfoBar(
            InfoBarIcon.INFORMATION, "Syncing", "3 items",
            duration=-1, position=InfoBarPosition.NONE, parent=host,
        )
        rbar.show()
        rbar.setValue(75)
        self.assertEqual(rbar.progressRing.value(), 75)
        rbar.error()
        self.assertTrue(rbar.progressRing.isError())
        rbar.resume()
        self.assertFalse(rbar.grab().isNull())
        rbar.close()

        host.close()
        host.deleteLater()

    def test_simple_toast_view(self):
        view = SimpleToastView("Saved successfully", icon=InfoBarIcon.SUCCESS, title="Done", isClosable=True)
        closed = []
        view.closed.connect(lambda: closed.append(True))
        view.show()
        self.assertEqual(view.text(), "Saved successfully")
        self.assertEqual(view.title(), "Done")
        self.assertFalse(view.grab().isNull())
        view.closeButton.click()
        self.assertEqual(closed, [True])
        view.deleteLater()

    def test_toast_timeout_and_close(self):
        host = QWidget()
        host.resize(640, 480)
        host.show()

        toast = Toast("Notice", "Auto closing soon", duration=60,
                      position=InfoBarPosition.TOP_RIGHT, parent=host)
        timed_out = []
        closed = []
        toast.timedOut.connect(lambda: timed_out.append(True))
        toast.closed.connect(lambda: closed.append(True))
        toast.addWidget(QPushButton("Action", toast))
        toast.show()
        self.assertFalse(toast.grab().isNull())

        QTest.qWait(180)
        self.assertEqual(timed_out, [True])
        self.assertEqual(closed, [True])
        self.assertFalse(toast.isVisible())

        # Persistent toast (duration <= 0) stays open
        p = Toast("Sticky", "Manual close only", duration=-1, parent=host)
        p.show()
        QTest.qWait(80)
        self.assertTrue(p.isVisible())
        p.dismiss()
        self.assertFalse(p.isVisible())

        toast.deleteLater()
        p.deleteLater()
        host.close()
        host.deleteLater()

    def test_progress_toast_and_indeterminate_toast(self):
        host = QWidget()
        host.resize(640, 480)
        host.show()

        pt = ProgressToast("Exporting", "Page 1 of 10", minimum=0, maximum=10,
                           autoCloseOnFinish=False, position=InfoBarPosition.NONE, parent=host)
        done = []
        pt.finished.connect(lambda: done.append(True))
        pt.show()
        pt.setValue(5)
        self.assertAlmostEqual(pt.progress(), 0.5)
        self.assertEqual(pt.percentLabel.text(), "50%")
        pt.setValue(10)
        self.assertEqual(done, [True])
        self.assertFalse(pt.grab().isNull())
        pt.dismiss()

        it = IndeterminateProgressToast("Connecting", "Please wait",
                                        position=InfoBarPosition.NONE, parent=host, start=True)
        it.show()
        self.assertTrue(it.isRunning())
        self.assertFalse(it.grab().isNull())

        it.hide()
        self.assertFalse(it.isRunning())
        it.show()
        self.assertTrue(it.isRunning())
        it.complete("Connected", "Ready", autoCloseDelay=0)
        self.assertFalse(it.isRunning())
        self.assertEqual(it.title(), "Connected")

        it.fail("Failed", "Connection lost")
        self.assertTrue(it.progressBar.isError())
        it.dismiss()

        pt.deleteLater()
        it.deleteLater()
        host.close()
        host.deleteLater()

    def test_pager_ellipsis_bounds_and_navigation(self):
        pager = Pager(pageCount=20, maxVisiblePages=7, showFirstLast=True,
                      showJumpInput=True, showTotalText=True)
        emitted = []
        pager.currentPageChanged.connect(emitted.append)

        # Near start: [1, 2, 3, 4, ..., 20]
        tokens_start = pager.pageNumbers()
        self.assertEqual(tokens_start[0], 1)
        self.assertEqual(tokens_start[-1], 20)
        self.assertIn(None, tokens_start)
        self.assertFalse(pager.firstButton.isEnabled())
        self.assertFalse(pager.prevButton.isEnabled())
        self.assertTrue(pager.nextButton.isEnabled())

        # Middle: ellipsis on both sides
        pager.setCurrentPage(10)
        tokens_mid = pager.pageNumbers()
        self.assertEqual(tokens_mid[0], 1)
        self.assertEqual(tokens_mid[-1], 20)
        self.assertEqual(tokens_mid.count(None), 2)
        self.assertIn(10, tokens_mid)

        # Near end: ellipsis on left only
        pager.lastPage()
        self.assertEqual(pager.currentPage(), 20)
        tokens_end = pager.pageNumbers()
        self.assertEqual(tokens_end[0], 1)
        self.assertEqual(tokens_end[-1], 20)
        self.assertIn(None, tokens_end)
        self.assertFalse(pager.nextButton.isEnabled())
        self.assertFalse(pager.lastButton.isEnabled())

        # Jump input
        pager.jumpEdit.setText("3")
        pager.jumpEdit.returnPressed.emit()
        self.assertEqual(pager.currentPage(), 3)

        # Clamping & totalItems calculation
        pager.setCurrentPage(-5)
        self.assertEqual(pager.currentPage(), 1)
        pager.setCurrentPage(999)
        self.assertEqual(pager.currentPage(), 20)

        pager.setPageSize(10)
        pager.setTotalItems(25)
        self.assertEqual(pager.pageCount(), 3)
        self.assertEqual(pager.pageNumbers(), [1, 2, 3])
        self.assertEqual(pager.currentPage(), 3)

        # Empty pager
        pager.setPageCount(0)
        self.assertEqual(pager.currentPage(), 0)
        self.assertEqual(pager.pageNumbers(), [])
        self.assertFalse(pager.nextButton.isEnabled())
        self.assertFalse(pager.jumpEdit.isEnabled())

        pager.show()
        self.assertFalse(pager.grab().isNull())
        self.assertTrue(len(emitted) >= 5)
        pager.close()
        pager.deleteLater()


if __name__ == "__main__":
    unittest.main()
