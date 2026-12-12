# APS 面板还原产物（Round 41）

| 文件 | 说明 |
|---|---|
| `riu_manifest.json` | RIU 主 VI 的 86 个顶层控件：class / uid / bounds / 中文名 |
| `riu_pages.json` | 按 TabControl 页导出的控件（3 个 Tab、19 页） |
| `ctl_index.json` | 108 个 `.ctl` 解出的控件索引 |
| `429_signals_master.csv` | 现行协议信号表：J4900-2019-A 44 条 + 2034 全电台 47 条 |
| `01-riu-home.png` | C# 还原后的 RIU 首页 |
| `02-fault-page.png` | 故障字页（5 列 × 24 行） |
| `03-state-page.png` | 状态字页（4 列 × 24 行） |
| `04-429.png` | 429 通信页（含协议列） |
| `tools/*.py` | 解析/解压脚本，用法见 Round 41 文档第 6 节 |

## 坐标变换（务必按此用）

FPHb `bounds = (left, top, right, bottom)`，转屏幕坐标：

```
x = top
y = left
w = bottom - top
h = right - left
```

按页导出时加页原点：`x += page.top; y += page.left`。
