import sys
import os
from PySide6.QtWidgets import (
    QApplication, QWidget, QMainWindow, QLabel, QPushButton, QLineEdit,
    QVBoxLayout, QHBoxLayout, QFileDialog, QTextEdit, QComboBox, QSpinBox,
    QDoubleSpinBox, QMessageBox
)
from PySide6.QtGui import QPixmap
from PySide6.QtCore import Qt, QThread, Signal
from backtest_engine import run_backtest

class BacktestThread(QThread):
    log_signal = Signal(str)
    finished_signal = Signal(dict)
    error_signal = Signal(str)

    def __init__(self, params):
        super().__init__()
        self.params = params

    def run(self):
        try:
            def logger(s):
                self.log_signal.emit(s)
            res = run_backtest(log_fn=logger, **self.params)
            self.finished_signal.emit(res)
        except Exception as e:
            self.error_signal.emit(str(e))

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("简单回测器")
        self.resize(1000, 700)
        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout()
        central.setLayout(layout)

        # 左侧：设置与日志
        left = QVBoxLayout()
        layout.addLayout(left, 1)

        # 数据选择
        h = QHBoxLayout()
        self.data_path_edit = QLineEdit()
        btn_browse = QPushButton("选择 CSV")
        btn_browse.clicked.connect(self.browse_csv)
        h.addWidget(self.data_path_edit)
        h.addWidget(btn_browse)
        left.addLayout(h)

        # 或者下载
        h2 = QHBoxLayout()
        self.symbol_edit = QLineEdit("AAPL")
        self.download_btn = QPushButton("使用 yfinance 下载")
        self.download_btn.setCheckable(True)
        h2.addWidget(QLabel("Symbol:"))
        h2.addWidget(self.symbol_edit)
        h2.addWidget(self.download_btn)
        left.addLayout(h2)

        # instrument
        instr_h = QHBoxLayout()
        instr_h.addWidget(QLabel("Instrument:"))
        self.instr_combo = QComboBox()
        self.instr_combo.addItems(['stock', 'future'])
        instr_h.addWidget(self.instr_combo)
        instr_h.addWidget(QLabel("Margin:"))
        self.margin_spin = QDoubleSpinBox()
        self.margin_spin.setMaximum(1e9)
        self.margin_spin.setValue(10000.0)
        instr_h.addWidget(self.margin_spin)
        instr_h.addWidget(QLabel("FutComm:"))
        self.futcomm_spin = QDoubleSpinBox()
        self.futcomm_spin.setMaximum(1e6)
        self.futcomm_spin.setValue(2.0)
        instr_h.addWidget(self.futcomm_spin)
        left.addLayout(instr_h)

        # strategy params
        strat_h = QHBoxLayout()
        strat_h.addWidget(QLabel("fast:"))
        self.fast_spin = QSpinBox(); self.fast_spin.setValue(10)
        strat_h.addWidget(self.fast_spin)
        strat_h.addWidget(QLabel("slow:"))
        self.slow_spin = QSpinBox(); self.slow_spin.setValue(30)
        strat_h.addWidget(self.slow_spin)
        strat_h.addWidget(QLabel("target%:"))
        self.target_spin = QDoubleSpinBox(); self.target_spin.setDecimals(3)
        self.target_spin.setRange(0.001, 1.0); self.target_spin.setSingleStep(0.01)
        self.target_spin.setValue(0.1)
        strat_h.addWidget(self.target_spin)
        left.addLayout(strat_h)

        # run controls
        run_h = QHBoxLayout()
        self.run_btn = QPushButton("Run Backtest")
        self.run_btn.clicked.connect(self.on_run)
        run_h.addWidget(self.run_btn)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        run_h.addWidget(self.stop_btn)
        left.addLayout(run_h)

        # log
        left.addWidget(QLabel("Log:"))
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        left.addWidget(self.log_view, 1)

        # 右侧：图像显示
        right = QVBoxLayout()
        layout.addLayout(right, 2)
        right.addWidget(QLabel("Backtest Result:"))
        self.img_label = QLabel("图像将在这里显示")
        self.img_label.setAlignment(Qt.AlignCenter)
        right.addWidget(self.img_label, 1)

        # thread placeholder
        self.thread = None

    def browse_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择 CSV 文件", "", "CSV Files (*.csv);;All Files (*)")
        if path:
            self.data_path_edit.setText(path)
            self.download_btn.setChecked(False)

    def append_log(self, s):
        self.log_view.append(s)

    def on_run(self):
        # collect params
        download = self.download_btn.isChecked()
        data_path = self.data_path_edit.text().strip() or None
        if not download and not data_path:
            QMessageBox.warning(self, "提示", "请指定 CSV 文件或勾选下载选项")
            return
        params = {
            'data_path': data_path,
            'download': download,
            'symbol': self.symbol_edit.text().strip() or 'AAPL',
            'instrument': self.instr_combo.currentText(),
            'margin': float(self.margin_spin.value()),
            'commission_per_contract': float(self.futcomm_spin.value()),
            'stock_commission': 0.001,
            'target_pct': float(self.target_spin.value()),
            'fast': int(self.fast_spin.value()),
            'slow': int(self.slow_spin.value()),
            'startcash': 100000.0,
            'start': None, 'end': None
        }

        # disable UI
        self.run_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.append_log("Starting backtest...")

        self.thread = BacktestThread(params)
        self.thread.log_signal.connect(self.append_log)
        self.thread.finished_signal.connect(self.on_finished)
        self.thread.error_signal.connect(self.on_error)
        self.thread.start()

    def on_finished(self, res):
        self.append_log("Backtest finished.")
        # show summary
        self.append_log(f"Final Value: {res.get('final_value')}")
        dd = res.get('drawdown', {})
        self.append_log(f"Max Drawdown: {dd.get('max', {}).get('drawdown', 'N/A')}")
        sr = res.get('sharpe', {})
        self.append_log(f"Sharpe: {sr.get('sharperatio', 'N/A')}")
        # show image
        plot_path = res.get('plot_path')
        if plot_path and os.path.exists(plot_path):
            pix = QPixmap(plot_path)
            if not pix.isNull():
                self.img_label.setPixmap(pix.scaled(self.img_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
            else:
                self.img_label.setText("无法加载图像")
        else:
            self.img_label.setText("没有图像可显示")

        self.run_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)

    def on_error(self, msg):
        self.append_log("Error: " + msg)
        QMessageBox.critical(self, "回测出错", msg)
        self.run_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.img_label.pixmap():
            self.img_label.setPixmap(self.img_label.pixmap().scaled(self.img_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

if __name__ == '__main__':
    app = QApplication(sys.argv)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())
