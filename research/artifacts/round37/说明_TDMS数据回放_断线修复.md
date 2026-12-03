# TDMS 数据回放 VI —— 100 ms 轮询版（原生路径控件 + 导出目录对话框）

## 本版行为

VI 运行后进入 `While Loop`，每 **100 ms** 读取一次前面板控件：

- `FilePath` 是 **LabVIEW 原生路径控件（path）**：控件右侧自带文件夹图标，点击即可选择 TDMS 文件；
- 运行中切换 `FilePath` 或 `GroupName` → 下一轮立即重新 `TDMS Open → TDMS Read → TDMS Close`，刷新 `ChannelNames` / `Values2D`；
- `ExportXLS` **上升沿**（false→true）触发导出：弹出文件对话框让用户选目录，文件名自动 = **当时的组名 + `数据导出.xls`**；
- 用户取消对话框则不写文件；
- `Stop=True` 结束循环。

> 每次导出后把 `ExportXLS` 关掉再打开，可以再次导出。

## 前面板控件/显示

| 名称 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| FilePath | path | 空 | 原生路径控件，右侧文件夹图标选 TDMS 文件 |
| GroupName | string | 空 | TDMS 组名（保存时的启动时间，精确到秒）；导出文件名前缀 |
| ExportXLS | bool | false | 上升沿触发一次导出并弹出目录对话框 |
| Stop | bool | false | 停止循环 |
| ChannelNames | array{string} | — | 每轮刷新 |
| Values2D | 2D double | — | 每轮刷新 |
| Error | error cluster | — | 每轮刷新 |

## XLS 格式与命名

- 导出时 `File Dialog` 的 `default name` = `组名 + 数据导出.xls`；
- 用户在对话框里选目录后，VI 取所选路径的目录，用上面的默认名拼接最终文件；
- 第一行：`组名` + 各通道名；
- 数据区第一列：`0.000 / 0.100 / 0.200 / …`（相对组名，每次 +100 ms），后面是各通道值。

## 断线修复回顾

之前截图的红叉来自：

1. `For Loop` 的 `N=0`，循环不执行 → 输出隧道无数据源；
2. `Select` 一端 string、一端 path → 类型冲突；
3. `File Dialog.start path` 接了字符串而非路径。

现在 `FilePath` 本身就是 path，直接接 `TDMS Open.file path`；`TDMS Read` 每轮都在 While 内直接执行，不再被任何 For Loop 包住。

## 验证结果

- AIXML 严格校验（grpc）：`errorCode 0`；
- 生成后执行状态：`eIdle`，可执行，`errors=[]`；
- 导出 XML 复核：`FilePath` 控件类型为 `path`，中文常量 `数据导出.xls` 正确写入；
- 渲染框图（顶层 + 两个 Case 帧）：无红色断线叉号；
- `runForMs` 实跑：循环持续运行，运行中改写 `GroupName` 成功。

## 文件

- `429解析VI/ReplayTDMS.vi`：100 ms 轮询版 VI（原生路径控件 + 导出目录对话框）。
- `429解析VI/ReplayTDMS.xml`：pylabview 版 AIXML 源。
- `429解析VI/gen_tdms_replay_loop.py`：本版生成器（同时产出 grpc 版 XML）。
- `VI_Snippet输出/ReplayTDMS_导出目录对话框版_可拖入.png`：可拖入 LabVIEW 框图的片段（含 niVI chunk）。

> 注意：如果 LabVIEW 中还开着旧版 `ReplayTDMS.vi`，请关闭后重新打开磁盘上的新版本。
