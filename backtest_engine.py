import backtrader as bt
import pandas as pd
import yfinance as yf
import matplotlib
matplotlib.use('Agg')  # 非交互后端，便于保存图像
import matplotlib.pyplot as plt
import tempfile

class SmaCrossStrategy(bt.Strategy):
    params = dict(
        pfast=10,
        pslow=30,
        target_pct=0.1,
        instrument='stock',
        margin_per_contract=10000.0,
    )

    def __init__(self):
        self.dataclose = self.datas[0].close
        sma_fast = bt.ind.SMA(self.datas[0], period=self.p.pfast)
        sma_slow = bt.ind.SMA(self.datas[0], period=self.p.pslow)
        self.crossover = bt.ind.CrossOver(sma_fast, sma_slow)
        self.order = None
        self.value_history = []
        self.dt_history = []

    def notify_order(self, order):
        pass

    def next(self):
        dt = self.datas[0].datetime.datetime(0)
        self.dt_history.append(dt)
        self.value_history.append(self.broker.getvalue())

        if self.order:
            return

        if not self.position:
            if self.crossover > 0:
                cash = self.broker.getcash()
                if self.p.instrument == 'stock':
                    size = int((cash * self.p.target_pct) / max(0.0001, self.dataclose[0]))
                    if size > 0:
                        self.order = self.buy(size=size)
                else:
                    if self.p.margin_per_contract <= 0:
                        return
                    size = int((cash * self.p.target_pct) / self.p.margin_per_contract)
                    if size > 0:
                        self.order = self.buy(size=size)
        else:
            if self.crossover < 0:
                self.order = self.close()

class FutureCommInfo(bt.CommInfoBase):
    params = (
        ('commission_per_contract', 1.0),
    )

    def _getcommission(self, size, price):
        return abs(size) * self.p.commission_per_contract


def load_csv(path):
    df = pd.read_csv(path, parse_dates=['Date'])
    df = df.sort_values('Date')
    df.set_index('Date', inplace=True)
    return df


def download_yfinance(symbol, start=None, end=None):
    df = yf.download(symbol, start=start, end=end)
    df = df.loc[:, ['Open', 'High', 'Low', 'Close', 'Volume']]
    df.index.name = 'Date'
    return df


def run_backtest(
    *,
    data_path=None,
    download=False,
    symbol='AAPL',
    start=None,
    end=None,
    instrument='stock',
    margin=10000.0,
    commission_per_contract=2.0,
    stock_commission=0.001,
    target_pct=0.1,
    fast=10,
    slow=30,
    startcash=100000.0,
    plot_path=None,
    log_fn=None
):
    def log(s):
        if log_fn:
            log_fn(s)

    cerebro = bt.Cerebro()
    cerebro.broker.setcash(startcash)

    if download:
        log(f"Downloading {symbol} from yfinance...")
        df = download_yfinance(symbol, start=start, end=end)
    else:
        log(f"Loading CSV from {data_path}...")
        df = load_csv(data_path)

    if df.empty:
        raise ValueError("No data loaded")

    data = bt.feeds.PandasData(dataname=df)
    cerebro.adddata(data)

    if instrument == 'stock':
        cerebro.broker.setcommission(commission=stock_commission)
    else:
        comminfo = FutureCommInfo(commission_per_contract=commission_per_contract)
        cerebro.broker.addcommissioninfo(comminfo)

    strat = cerebro.addstrategy(
        SmaCrossStrategy,
        pfast=fast,
        pslow=slow,
        target_pct=target_pct,
        instrument=instrument,
        margin_per_contract=margin
    )

    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trade_analyzer')
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe')
    cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')

    log(f"Starting portfolio value: {cerebro.broker.getvalue():.2f}")
    results = cerebro.run()
    stratres = results[0]
    final_value = cerebro.broker.getvalue()
    log(f"Final portfolio value: {final_value:.2f}")

    try:
        ta = stratres.analyzers.trade_analyzer.get_analysis()
    except Exception:
        ta = {}
    try:
        dd = stratres.analyzers.drawdown.get_analysis()
    except Exception:
        dd = {}
    try:
        sr = stratres.analyzers.sharpe.get_analysis()
    except Exception:
        sr = {}
    try:
        returns = stratres.analyzers.returns.get_analysis()
    except Exception:
        returns = {}

    value_history = getattr(stratres, 'value_history', None)
    dt_history = getattr(stratres, 'dt_history', None)
    if value_history is None or dt_history is None:
        try:
            s = stratres
            value_history = getattr(s, 'value_history', [])
            dt_history = getattr(s, 'dt_history', [])
        except Exception:
            value_history = []
            dt_history = []

    if plot_path is None:
        fd, plot_path = tempfile.mkstemp(suffix='.png')

    try:
        fig, ax1 = plt.subplots(figsize=(10, 5))
        df_close = df['Close'].copy()
        ax1.plot(df_close.index, df_close.values, color='tab:blue', label='Price')
        ax1.set_xlabel('Date')
        ax1.set_ylabel('Price', color='tab:blue')
        ax1.tick_params(axis='y', labelcolor='tab:blue')

        if value_history and dt_history:
            ax2 = ax1.twinx()
            ax2.plot(dt_history, value_history, color='tab:orange', label='Equity')
            ax2.set_ylabel('Equity', color='tab:orange')
            ax2.tick_params(axis='y', labelcolor='tab:orange')

        fig.tight_layout()
        plt.title(f'Backtest: {symbol if download else data_path}')
        plt.savefig(plot_path)
        plt.close(fig)
    except Exception as e:
        log(f"Plotting failed: {e}")

    summary = {
        'final_value': final_value,
        'trade_analyzer': ta,
        'drawdown': dd,
        'sharpe': sr,
        'returns': returns,
        'plot_path': plot_path
    }

    return summary
