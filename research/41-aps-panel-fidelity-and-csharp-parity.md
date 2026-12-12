# Round 41：真实工程面板的全量还原 —— FPHb 控件清单、Facade 截图与 C# 对照

> 日期：2026-12-12
> 对象：APS 起动系统试验台「产品测控软件」原 LabVIEW 2018 上位机
> 目标：不看源码、只靠 `.vi` / `.ctl` 与 MCP，把五个主界面的控件与布局还原到可逐项核对的程度

---

## 1. 这一轮回答的问题

前几轮解决的是「AI 能不能写出 VI」；这一轮换一个方向：

> **已有 VI 的界面，能不能被机器读出成一份可执行的控件清单，并在另一种技术栈（C#）里复刻？**

答案是能，但必须分三步，少一步就会得到「看着像、其实全错」的结果：

1. **FPHb 解出控件**（谁、什么类型、在哪）——机器可读，精确；
2. **Facade 截图读出内部**（簇里到底有几个按钮、写的什么）——机器读不到，只能看图；
3. **比例与网格重排**（原坐标是竖排、页面嵌套）——必须做坐标变换，否则越摆越错。

---

## 2. 方法

### 2.1 把 VI 解成前面板 XML

```bash
PY -m pylabview.readRSRC -i "RIU总线_MainVI.vi" -x -m out.xml
```

产出 `out_FPHb.xml`（前面板）、`out_BDHb.xml`（框图）、`out_ICON.png`。
同样适用于 `.ctl` 与 XControl 的 `*Faced*.vi`。

本项目规模：

| 类别 | 数量 |
|---|---:|
| 主界面 VI | 5 |
| 自定义控件 `.ctl` | 108 |
| XControl 外观 VI（`*Faced*.vi`） | 16 |
| 解出的顶层控件（RIU） | 86 |
| RIU 页签页数 | 19（3 个 TabControl） |

### 2.2 坐标变换（关键）

FPHb 的 `bounds` 是 `(left, top, right, bottom)`，但原面板是**竖排坐标**，
直接当 `x,y,w,h` 用会整体错位（本项目第一版就是这么错的）。

正确变换：

```
x = top
y = left
w = bottom - top
h = right - left
```

按页导出时再加页原点：

```
x = page.top + ctrl.top
y = page.left + ctrl.left
```

### 2.3 簇内部：静态解析的边界

`.ctl` 里通常只有一个簇类型定义，内部元素是**嵌套 cluster**，**没有独立坐标**。
Facade VI 里也只暴露一个 `radioClust / stdClust` 容器（如命令字块 768×396），
再往下是 LabVIEW 运行时布局。

结论：**簇内部的位置拿不到，只能靠 Facade 的真实截图。**

### 2.4 用 MCP 抓 Facade 截图

```python
lvai_open_file(viPath="…/命令字 Faced.vi")
lvai_labview_state()   # → possibleDialogs[].screenshot
```

LabVIEW 会为每个打开窗口生成 PNG。读图即可得到列数、行数与全部真实中文文案。

本轮抓取并获得内容的 Facade：

| Facade | 读出的真实结构 |
|---|---|
| `命令字 Faced.vi` | 3 列 × 13 行命令按钮（辅助动力自动起动请求 / 打开右ATS引气关断阀 / GMP停转APU / … / 0x00 / 预留） |
| `ReadLRUFaced.vi` | 3 列 × 13 行读取项（读取APSC软件版本 / 硬件版本 / 工作计时 / IPU工作时间 / IPU起动次数 / EPU富油·贫油工作计次 …） |
| `APSC模拟量 Faced(1B).vi` | 11 个飞机参数（左发转速、右发转速、气压高度、马赫数、校准空速、俯仰角、横滚角、气瓶压力、气瓶气量、瓶温、大气总温） |
| `通讯故障字 Faced(1B).vi` | 单列 8 项 |
| `飞机状态字 Faced(1B).vi` | 单列 8 项（地面 / 发动机假起动 / 电源系统请求起动辅助动力 / 发动机冷运转 / Spare…） |
| `故障字Faced(1B).vi` | **5 列 × 24 行** ≈120 条故障名 |
| `状态字Faced(1B).vi` | **4 列 × 24 行** ≈96 条状态名 |

---

## 3. 度量结果（对还原最有用的一组数）

从原面板截图量出的比例（1920 基准）：

| 面板 | 左 | 中 | 右 |
|---|---|---|---|
| RIU 主界面 | 命令区约 41% | 数值区约 42% | 文本栏约 16%（状态文本实际仅约 191 px 宽） |
| 参数监控 | 42% | 42%~83% | 83%~100% 为蓝色空白装饰栏 |
| 429 通信 | 27% | 73%（大表） | — |
| 参数曲线 | 图表 80% | 图例/日志 20% | — |
| 系统校准 | 图标栏 8% | 内容 92% | — |

> 早期把 RIU 左栏画成 21%、右文本画成 312 px 宽，是「不像」的两个主因；
> 数字一改，观感立刻接近。

---

## 4. 落地结果（C# / WinForms 对照）

- RIU 由「假页签（一排 Button）」改为**真 TabControl 10 页**：
  `2019_命令与模拟量 / 故障字 / 状态字 / HMC码`、`2034_*` 四页、`循环故障码`、`EVENT数据包`；
- 首页四段式：左命令 516 / 数值 760（4 列 × 10 行）/ 电机 292 / 右文本 191；
- 故障字页 **5×24**（名称取 `循环故障码` 430 条）；
- 状态字页 **4×24**（Facade 截图，96 条硬编码）；
- HMC 页 200 行、循环故障码页 430 行、EVENT 页 128 行；
- 429 页：左侧 11 个真实飞机参数 + 右侧 91 条协议信号表（新增「协议」列）。

### 4.1 协议口径纠正

原资料中的 **1B / 4B / 4C 已废弃**，现行只有两套：

| 协议 | 信号数 |
|---|---:|
| J4900-2019-A | 44 |
| 2034 全电台 | 47 |

信号主表 `429_signals_master.csv`（`协议,方向,标号OCT,信号名称,范围,单位,分辨率,周期ms`）。
界面所有页签、红条、发送报文组均改为 `2019 / 2034`。

---

## 5. 踩过的坑（可直接复用）

1. **`lvai_describe_vi` 不能用于布局**：控件名乱码、且**不含坐标**；
2. **JSON 里的 `x,y,w,h` 不是屏幕坐标**：实际是 `x=top, y=left`，直接用会转 90°；
3. **页签不是主面板**：TabControl 的 page 有自己的尺寸，必须单独归一化；
4. **簇内部读不到坐标**：不要浪费时间在 XML 里找，直接开 Facade 截图；
5. **`typeDef` 是隐藏容器**，不是可见控件，别摆上去；
6. **LED 不能用 `Enabled=false`**：WinForms 会把按钮画成灰色，颜色全丢；
   要 `Enabled=true` + `TabStop=false`；
7. **标签宽度不足会盖住数值框**：5 列挤在 618 px 时，长中文标签会压到数值，
   改为 4 列 × 10 行后解决；
8. **表格必须按内容设列宽**：默认 100 px 会把「故障编码/故障名称」截断。

---

## 6. 复现入口

```bash
# 1) 解一个 VI 的前面板
PY -m pylabview.readRSRC -i "RIU总线_MainVI.vi" -x -m riu.xml

# 2) 导出顶层控件清单（x=top, y=left 变换已内置）
python tools/fp_parse.py 界面_原始/RIU总线_Main_FPHb.xml riu_manifest.json

# 3) 按 TabControl 页导出
python tools/fp_pages.py 界面_原始/RIU总线_Main_FPHb.xml riu_pages.json

# 4) 批量解 ctl / Facade
python tools/decomp_all.py
python tools/decomp_faced.py

# 5) 抓 Facade 外观
#    lvai_open_file(viPath=…"命令字 Faced.vi") → lvai_labview_state()
```

产物见 `artifacts/aps-panel-2026-12-12/`：
`riu_manifest.json`、`riu_pages.json`、`ctl_index.json`、五张还原效果图。

---

## 7. 下一轮

1. 2019 / 2034 的故障字、状态字、HMC 是否各有独立定义表；
2. `电机参数显示` 簇字段（主 VI 内嵌 typedef）；
3. 2019 命令页：把 3×13 命令按钮落到第 1 页（现为 ReadLRU）；
4. 叠图校准：C# 截图与原 LabVIEW 截图半透明叠加，逐块对位。
