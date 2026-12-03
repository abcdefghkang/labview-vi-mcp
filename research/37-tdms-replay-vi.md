# 37 — Round 37：TDMS 数据回放 VI — 100 ms 轮询、原生路径控件、导出目录对话框

> 标注惯例：【实测】= 本机一手测量数据；【经验】= 通用工程结论；【外部】= 官方/权威资料。
> 环境：LabVIEW 2026 26.3.1f1 + LabVIEWMCP 2.3.1（pylabview/ActiveX + grpc 双路线）。
> 本轮产物：`research/artifacts/round37/`（ReplayTDMS.vi + AIXML + 生成器 + snippet + 配套 TDMS 保存 VI）。

## 摘要

给 round36 的 ARINC429 解析结果配了一套**采集—回放闭环**：`SaveSignals_TDMS.vi` 每 100 ms 把一路信号写进同一个 TDMS；`ReplayTDMS.vi` 则在运行时**每 100 ms 轮询**前面板，用户切换文件或组名即自动重新读取，并在导出时弹目录对话框，把数据写成 XLS。

最终架构：

```
While Loop (Wait 100ms)
  ├─ FilePath(path, 原生浏览按钮) ──> TDMS Open ──> TDMS Read(group=GroupName) ──> TDMS Close
  │                                        └─> ChannelNames / Values2D（显示件在循环内刷新）
  └─ ExportXLS 上升沿 ──> File Dialog(选目录, default name=GroupName+"数据导出.xls")
                            └─> Case(exists) ──> Strip Path + Build Path
                                  ├─ Write Delimited Spreadsheet (UTF-8 String) 写表头
                                  └─ Write Delimited Spreadsheet (DBL) 追加数据
```

XLS 结构：第一行 = 组名 + 通道名；数据区首列 = 0.000/0.100/0.200…（相对组名 +100 ms），后面是各通道值。

---

## 1. 需求演进（逐轮纠正）

| 轮次 | 用户要求 | 实现要点 |
|---|---|---|
| 1 | 回放 VI：选文件、选组名、提取通道名/值、导 XLS | TDMS Open/Read/Close + 显示件 |
| 2 | 「一个 100 毫秒的循环来响应，用户可切换文件和组名」 | 改 While Loop + Wait(ms) 100，控件与显示件全放循环内 |
| 3 | 「路径控件右边有文件夹图标，点击选文件」 | `FilePath` 改原生 path 控件，删掉自造的 Browse/File Dialog |
| 4 | 「导出目录用文件对话框选，名称=组名+数据导出.xls」 | 导出时用 File Dialog 选目录 + Concatenate Strings 拼文件名 |

关键认知：**LabVIEW path 控件自带浏览按钮**。最初用 string 控件 + 自造 Browse 按钮 + 上升沿 File Dialog 模拟，是多余设计；直接用 `type="path"` 控件即可，AIXML 一行就能生成。

---

## 2. 断线根因（用户截图反馈）

用户截图显示 TDMS Read 后输出隧道红叉。三个独立根因：

1. **TDMS Read 被包进一个 `N=0` 的 For Loop**：循环零次执行，输出隧道无数据源 → 红叉。
2. **Select 混接类型**：`t` 接 string 的 FilePath，`f` 接 path 的对话框输出 → 类型冲突。
3. **File Dialog 的 `start path` 接了字符串**：该端子要 path。

修复：TDMS Read 直接放 While 内、不套 For；FilePath 用原生 path 直接接 TDMS Open；删掉所有 String↔Path 的中转。

---

## 3. 100 ms 轮询的正确 AIXML 形态

【实测】While Loop 的 `count` 属性是**迭代端子 i，不是循环次数**：

```xml
<Structure _name="While Loop" count="" uid="100" uid_parent="root">
```

写成 `count="14.v"`（Stop 控件）会导致「连线多数据源 + int32→bool 类型不匹配」校验失败。

【实测】控件/显示件的 `uid_parent` 设为循环 uid，才会**每轮读取当前值、每轮刷新显示**：

```xml
<Control _name="FilePath" type="path" uid="10" uid_parent="100" outputs="value:10.v"/>
<Indicator _name="ChannelNames" uid_parent="100" inputs="value:41.c"/>
```

若留在 root，连线值只在循环启动前取一次，用户运行中切换控件无效。

【实测】Tunnel `_id` 必须匹配正则 `(In|Out)[1-9][0-9]*`——写成 `InDef` 直接被 NI 生成器拒绝（error -2628）。

---

## 4. 跨结构边界的两条硬规则

1. **net 不能跨边界裸用**：While→Case、Case→内层 For 引用的信号，必须走 Tunnel；常量也要在目标结构内部重新定义，否则 pylabview composer 报 `net 'X' crosses a diagram boundary without a tunnel`。
2. **For 输出自动索引**：输出隧道要 `mode="index"`，且同一个 Tunnel 元素同时带 `inputs` 与 `outputs`、写在 For Structure 内部：

```xml
<Tunnel _id="Out1" inputs="value:314.numrow" mode="index" outputs="value:415.data2d" uid="415" uid_parent="410"/>
```

【实测】TDMS Read 的 `data type` 常量要用 `array.2{double}`（二维），才与 2D data 输出匹配；用一维 `array{double}` 会维度冲突。

---

## 5. 导出目录对话框

用户要「导出目录用文件对话框选，文件名=组名+数据导出.xls」。实现：

- `ExportXLS` 用移位寄存器做**上升沿**（Browse 同理），避免每 100 ms 弹一次对话框：
  `rise = ExportXLS AND NOT lastExport`
- True 帧内 `Concatenate Strings(GroupName, "数据导出.xls")` → `File Dialog.default name`；
- `File Dialog` 输出 `selected path` + `exists`，内层 Case(exists) 为 True 才写文件（用户取消则跳过）；
- `Strip Path(selected path)` 取目录 → `Build Path(dir, 文件名)`。

【实测】**File Dialog 没有 `error in` 端子**。pylabview composer 的已知端子列表里只有 `error out`、`exists`、`pattern (all files)`、`prompt`、`selected path`、`start path`、`default name` 等。写 `error in:...` 会被 composer 拒绝；NI 校验器虽接受（它按另一套模板），但生成的 VI 在 pylabview 路线下不可用。

---

## 6. 中文常量的编码路线分叉（本轮最大的坑）

GBK-as-latin1 是 round36 起就用的中文写入技巧（`s.encode('gbk').decode('latin-1')`），pylabview composer 按 cp1252/mac_roman 写回，LabVIEW 正确显示。但本轮新增中文常量时踩坑：

【实测】`数据导出.xls` 的 GBK 字节里含 mac_roman 无法编码的字符，pylabview composer 报：

```
UnicodeEncodeError: 'charmap' codec can't encode characters in position 78-81
```

同样字节的 `数据文件夹`、`选择TDMS文件` 在旧版本却成功——说明**是否触发取决于常量内容与 composer 当时的编码分支**，不可靠。

【实测】NI grpc 路线**直接吃 UTF-8 中文**（无 `utf8="true"` 属性），校验与实际写入都正常：

```xml
<Constant _name="Suffix" type="string" value="数据导出.xls" .../>
```

最终方案：生成器同时输出两份 AIXML——pylabview 版（GBK-as-latin1 + `utf8="true"`）与 grpc 版（真实中文、无 utf8 属性），用 grpc backend 转换含新中文常量的版本。校验通过、`execState=1`、`errors=[]`，渲染确认中文正确。

> 经验：新中文常量优先走 grpc + UTF-8；pylabview 的 GBK-as-latin1 作为兼容旧版本的退路。

---

## 7. 写入 XLS 的正确调用

【实测】`Write Delimited Spreadsheet` 是多态 VI，Call 必须指向具体实例，且端子名精确：

```xml
<Call target="Write Delimited Spreadsheet (UTF-8 String).vi"
      inputs="file path (dialog if empty):...,format (%s):...,1D data:...,
              append to file? (new file\3AF):...,delimiter (\5Ct):..."
      outputs="error out:..."/>
<Call target="Write Delimited Spreadsheet (DBL).vi"
      inputs="file path (dialog if empty):...,format (%.3f):...,2D data:...,
              append to file? (new file\3AF):...,delimiter (\5Ct):..."
      outputs="error out:..."/>
```

- 第一次写表头：`append=false`；第二次写数据：`append=true`，error 从第一次串联下来。
- delimiter 端子写 `\5Ct`（反斜杠的 AIXML 转义 + t），常量值用 `\09`（Tab）。

---

## 8. 验证结果

- NI grpc `ValidateAIXML`：`errorCode 0`。
- `lvai_exec_state`：`eIdle - executable`，`errors=[]`，无 linker 错误。
- `lvai_render_diagrams`：顶层 + 两个 Case 帧渲染，无断线红叉。
- `runForMs` 500 ms 实跑：循环持续运行，运行中改写 GroupName 成功；无 TDMS 文件时给出 error 118（符合预期）。
- snippet：真实框图渲染作封面，`niVI` chunk 字节与原 VI 一致，可拖入还原。

---

## 9. 复现方法

```bash
cd research/artifacts/round37
# 生成双版 AIXML（pylabview 版 ReplayTDMS.xml + grpc 版由脚本产出）
python gen_tdms_replay_loop.py
# 用 grpc backend 转换含中文常量版本
#   lvai_convert_aixml_to_vi(aiXmlFilePath=_ReplayTDMS_grpc.xml, viPath=ReplayTDMS.vi, backend=grpc)
# 渲染真框图 → 顶层 PNG 嵌 niVI chunk 生成 snippet
```

配套 `SaveSignals_TDMS.vi`（round37 artifacts 附带）用 While + Wait(ms) 100 每 100 ms 往同一 TDMS 追加一个样本，组名 = 启动时格式化时间 `%Y-%m-%d_%H%M%S`。

## 10. 边界

- 回放 VI 每轮都 Open/Read/Close，未复用 refnum——100 ms 周期下可接受，高频场景应改常开 refnum + 事件触发。
- XLS 每次导出重建文件（append=false 写表头），同名会覆盖。
- 时间列是相对组名的 0.100 s 步进，不是绝对时钟字符串；组名是保存时的启动时间。
- 导出对话框的 prompt 用 ASCII（`Select XLS export directory`），规避部分中文 prompt 的编码分支问题。

## 11. 经验教训

1. **先认出原生控件**：path 控件自带浏览按钮，别用 string + 自造按钮模拟。
2. **循环内实时性靠 uid_parent**：控件留在 root 的轮询是假轮询。
3. **跨边界一律 Tunnel**：常量也不能裸跨，这是 composer 与 NI 校验器共同的硬约束。
4. **中文常量优先 grpc UTF-8**：GBK-as-latin1 有编码分支地雷。
5. **端子名以 composer 为准**：File Dialog 无 `error in`，NI 模板与 pylabview 模板不一致时，以实际生成路线的列表为准。
6. **用户说"断线"先看结构**：红叉常在循环/隧道边界，不在节点本身。
