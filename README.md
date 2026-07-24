简单桌面回测器（PySide6 + Backtrader）

准备
1. 建议使用虚拟环境：
   python -m venv .venv
   # mac/linux
   source .venv/bin/activate
   # windows (PowerShell)
   .\.venv\Scripts\Activate.ps1

2. 安装依赖：
   pip install -r requirements.txt

运行
- 在项目根目录运行：
  python app.py

使用说明（GUI）
- 可以选择本地 CSV（必须含 Date,Open,High,Low,Close,Volume）或勾选“使用 yfinance 下载”并填写 Symbol。
- 选择 Instrument（stock 或 future），配置保证金/手续费与策略参数，点击 Run Backtest。
- 日志输出在左侧，右侧显示回测后的价格+净值图像以及简要统计。

打包为独立可执行文件（Windows 示例）
1. 安装 PyInstaller：
   pip install pyinstaller

2. 打包：
   pyinstaller --onefile app.py
   注意：matplotlib/backtrader 打包时可能需要额外参数，打包过程中按提示调整 --add-data

下一步 / 可扩展功能
- 支持分钟级或逐笔数据（需要改造数据��入与策略）
- 添加策略管理器（在 GUI 中新增保存/加载策略参数）
- 增加回测结果导出（CSV、Excel）、更多分析器（收益曲线表、回测报告）
- 接入实盘下单（需要券商 API 并注意风控）
