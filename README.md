# Float Quotes（Windows 桌面悬浮行情）

一个无边框、半透明、苹果风格的 Windows 桌面悬浮行情应用。

支持显示：
- BTC / ETH / SOL
- 黄金 / 白银
- 上证指数 / 标普500 / 纳斯达克
- 美元指数 / WTI 原油

## 特性

- 无边框、圆角、半透明玻璃感 UI
- 始终置顶，可像桌面组件一样悬浮
- 左键拖拽移动，支持锁定位置
- 右键极简菜单（刷新、锁定、置顶、开机自启、退出）
- 开机自启动（Windows 注册表 Run）
- 高频刷新行情（默认 1 秒）
- 涨跌幅：绿色为涨，红色为跌

## 快速开始（uv）

```powershell
uv venv
.\.venv\Scripts\Activate.ps1
uv sync --extra dev
pre-commit install
uv run float-quotes
```

> Windows 下 `uv run float-quotes` 会自动切到后台进程运行。  
> 即使关闭当前终端窗口，悬浮应用也不会被一起关闭。

## 使用说明

- 拖动：鼠标左键拖动浮窗
- 右键菜单：
  - `立即刷新`
  - `锁定位置`
  - `始终置顶`
  - `开机自启`
  - `退出`

- 展示样式：
  - 双列网格卡片布局
  - 仅显示标的名称、符号、最新价、涨跌幅

配置文件自动保存到：
`%APPDATA%\FloatQuotes\config.json`

## 开机自动启动

- 方式 1（推荐）：应用内右键菜单开启 `开机自启`
- 方式 2（手动写入）：执行一次 `uv run python -c "from float_quotes.startup import set_autostart; set_autostart(True)"`

## 说明

- 行情数据来源：Stooq（指数/贵金属等）+ Binance（数字货币）。
- 若网络环境限制外部数据源访问，会显示连接异常。
