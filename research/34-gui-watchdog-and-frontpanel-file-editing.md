# 34 — Round 34：GUI watchdog 破模态死锁 + XControl 批量替换 + 前面板文件级编辑

> 标注惯例：【实测】= 本机一手测量数据；【经验】= 通用工程结论。
> 环境：LabVIEW 2026 26.3.1f1 中文版 + LabVIEWMCP 2.3.1（pylabview/ActiveX 路线，gRPC 不可用）。
> 场景：一个真实的 PXIe 实时测控工程（上位机 657 个 VI + 下位机 85 个 VI），17 个 XControl，
> 要求"精简工程、自制控件全部改内置"。本轮成果全部在副本上完成，有备份可回退。

本轮打通了三件之前认为做不到的事，并证伪了一件：

1. 【实测】用**独立进程的 GUI watchdog** 点掉 LabVIEW 自绘模态对话框，解开 ActiveX 死锁，
   把 typedef 数据簇里 **67 个 XControl 引用句柄字段一次性替换为内置数值控件**；
2. 【实测】用 **AIXML 文件级生成**工控界面 VI，0.5 秒生成 12 控件 + 6 连线（GUI 拖放要几分钟）；
3. 【实测】直接改 `.vi` 的 **FPHb XML**，文件级调整控件的**位置、大小、颜色、标题、显示/隐藏**，
   重建后重启 LabVIEW 从磁盘验证全部生效；
4. 【实测证伪】**字体大小/样式文件级改不了**——FTAB 字体表可改但不生效，三种注入方式全失败，
   复杂 VI 改 FTAB 后重建直接打不开（错误 0x59）。

---

## 1. GUI watchdog：解开 typedef 批量替换的模态死锁

### 1.1 死锁的形状【实测】

对一个 typedef（`MainCtl.ctl`，73 个字段）做批量 `{LV.Control} Replace`，用 ActiveX helper
（`lvai_run_vi_and_read_values` 跑 helper VI）：

- 单字段替换：`replaced=1`、错误全 0、5 秒内返回——正常；
- 全量 67 字段：COM 调用超时 240 秒，工具返回 `comCallTimedOut`，错误文本列出 LabVIEW 可见窗口：
  `关闭前保存改动？ | MainCtl.ctl自定义类型 | LabVIEW`。

根因：typedef 字段被 Replace 后，LabVIEW 要更新所有引用该 typedef 的 VI，弹出自绘的
**「关闭前保存改动？」**模态框；主线程等用户点击，ActiveX 调用等 LabVIEW 响应，互锁。
这不是脚本写错，是 LabVIEW 处理 typedef 批量更新的固有行为。

### 1.2 watchdog 的实现【实测】

独立 Python 进程（不占 COM 调用），用 `win32gui` + `pyautogui`：

```python
# 精确识别对话框：排除普通 LabVIEW 窗口（LVFrame/LVDChild 标题也是 "LabVIEW"）
def is_save_dialog(title, cls):
    return "保存改动" in title or "关闭前保存" in title or \
           (cls == "#32770" and "Save" in title)

def activate(hwnd):
    pyautogui.keyDown('alt'); pyautogui.keyUp('alt')   # 破解 Windows 前台锁
    win32gui.SetForegroundWindow(hwnd)
    return win32gui.GetForegroundWindow() == hwnd

# 自绘对话框没有标准 Button 子控件 —— EnumChildWindows 返回空，只能按坐标点
# 实测：LVDChild 类，rect ~412x442，"保存-全部"在对话框左上 +67,+171
click_rel(hwnd, 67, 171, "保存-全部")
```

关键细节：
- **对话框是自绘的**：`EnumChildWindows(hwnd)` 返回的 Button 子控件数为 0，
  按钮坐标只能靠截图放大后人工量（这是从 motor 仓库的 GUI 方法论借来的）；
- **链式对话框**：点掉「关闭前保存改动？」后会接着弹「重置VI:xxx」小对话框（~208x98），
  watchdog 要循环处理，否则下一个又卡住；
- **每个 hwnd 要点多次**（实测最多 8 次）并去重，否则同一对话框反复点。

### 1.3 结果【实测】

watchdog 后台运行期间，全量替换 helper 用 **5 秒**跑完（原来 240 秒超时）：

```
replaced=66   # 67 个目标中 1 个名字带尾随空格没匹配
replace errors: 全 0
save error: No Error
```

补替换那个尾随空格的字段（`"命令字(4C) "`）：`replaced=1`。累计 67 个全部完成。

**文件级校验**（脱离 LabVIEW，重启后读磁盘）：
`MainCtl.ctl` 的 class names 从 `[VIRefNum, LVObjectRefNum×67, RefNum, Cluster, Ring, RefNum, DAQmxName]`
变成 `[VIRefNum, Digital×47, RefNum, Cluster, Ring, RefNum, DAQmxName, Digital×25]`，
**LVObjectRefNum = 0**；6 个非 XControl 字段（VIRefNum/RefNum×2/Cluster/Ring/DAQmxName）完好保留。
文件 54656 → 15164 字节（-72%）。打开 4 个核心依赖 VI 全部 No Error，无断链。

> 【经验】这是 `research/15` 竞态问题的另一种形态：竞态是"数据流边缺失导致保存早于替换"，
> 这里是"模态对话框导致 COM 永不返回"。前者靠补一条边，后者靠独立进程点对话框。

---

## 2. XControl 的两种身份：可替换的界面控件 vs 不可替换的数据句柄

【实测】用递归探针 `lvai_typedef_tree.vi`（按 index path 逐层下钻）区分：

| 身份 | 例子 | Class Name | 能否 Replace |
|---|---|---|---|
| 前面板上的显示控件 | `复合数值显示.xctl` | 替换前 `复合数值显示`，底层 `type="double"` | ✅ 可换成内置 Digital |
| 数据簇里的引用句柄字段 | 16 个 APSC XControl | `LVObjectRefNum` | ⚠️ 可换成数值，但属于架构级改动 |

第一种：`产品参数监控.vi` / `产品参数监控429.vi` 里的 `复合数值显示`，用 `{LV.Control} Replace`
换成内置数值控件，VI 302KB→181KB，重启验证持久化。

第二种：`01_APSC Receive 4B.vi` 的 `Main In` cluster（typedef `MainCtl.ctl`）里 73 个子元素、
64 个 xControl 对象、128 个 `xCtlState`，字符串表含全部 16 个 XControl 名——
它们不是可见界面控件，而是 XControl 作为**引用句柄数据类型**嵌在数据簇里。
本来判断"不能替换"（改簇类型描述符会断链），本轮用 §1 的方法完成了替换并验证无断链，
但代价是丢失 XControl 封装的显示逻辑（位域着色等）——这是功能取舍，不是纯粹的技术可行性问题。

**探测方法的坑**：UI 探针（VI Server 读前面板控件类名）必须先 `lvai_open_file` 把目标 VI
打开到编辑器，否则控件名全读成空串（replaced=0）；批量 sweep 探针无法可靠读类名，
静态 FPHb 里 `xCtlState` 计数反而可靠。

---

## 3. AIXML 文件级生成界面：快，但没有布局

【实测】AIXML 描述控件 + 连线，`lvai_convert_aixml_to_vi` 生成：

```xml
<VI _name="HMI_Demo.vi" description="APU test bench HMI">
  <Control _name="Temp Set" type="double" value="85.5" uid="100"
           uid_parent="root" outputs="value:100.value"/>
  <Indicator _name="Temp PV" type="double" value="0" uid="120"
             uid_parent="root" inputs="value:100.value"/>
  ...
</VI>
```

**0.5 秒**生成 12 控件 + 6 连线（`executable=true`，重启读回 11 个前面板控件全在）。
对比 GUI 拖放：每个控件要"找分类→定位图标→拖放→截图复核"十几秒。

AIXML 的 schema 约束（实测）：
- **Indicator 必须有 `value` 属性**，且其连线必须有 source，否则 composer 拒绝整个文档
  （`net '20.value' has no source` / `indicatorWithoutValue`）；
- **中文标签/字符串值会编码失败**（cp1252 / mac_roman `UnicodeEncodeError`），只能用英文/ASCII；
- **没有任何坐标/颜色/字体属性**（`aixml_reference` section 1 明确 "Positions, sizes, layout: no"），
  LabVIEW 自动摆放——实测会自动排成两列对齐，简单界面够用，复杂界面不行。

> 【经验】分工：AIXML 负责"生成控件和数据流"（快），FPHb XML 负责"调位置/大小/颜色"（准），
> 两条路互补。

---

## 4. 前面板文件级编辑：能改什么、不能改什么

### 4.1 FPHb 对象结构【实测】

`pylv_extract --no-annotate` 导出的 `*_FPHb.xml` 里，每个前面板控件是一个 `<ddo>`：

```xml
<ddo class="stdNum" uid="120">
  <objFlags>393287</objFlags>
  <bounds>(16, 120, 120, 190)</bounds>          <!-- left,top,right,bottom -->
  <partsList elements="7">
    <SL__arrayElement class="label" uid="...">
      <text>"Temp PV"</text>                     <!-- 标题/标签 -->
      <fgColor>01000000</fgColor>                <!-- 前景色 00RRGGBB -->
      <bgColor>01000000</bgColor>
```

正则定位靠 `uid` + `<text>` 标签名，改完用 `pylv_rebuild(mainXmlPath, viPath)` 重建（**不需要 LabVIEW 运行**）。

### 4.2 五项可改属性（全部双重验证：文件读回 + GUI 打开）【实测】

| 属性 | 字段 | 格式 | 验证 |
|---|---|---|---|
| 位置 | `<bounds>` 前两值 | `(left,top,right,bottom)` | 行间距 316→120 生效 |
| 大小 | `<bounds>` 后两值 | 宽=right-left | 数值控件 38→104→154 生效 |
| 颜色 | `<fgColor>`/`<bgColor>` | `00RRGGBB`（红 `00FF0000`、蓝 `000000FF`、深绿 `001E4B00`） | 故障灯绿→红生效 |
| 标题 | `<text>"标签"</text>` | 英文/ASCII | "Temp Set"→"TEMP_SET_RENAMED" 界面生效 |
| 显示/隐藏 | 顶层 `<objFlags>` 的 **bit3（值 8）** | 置 1 = 隐藏 | objFlags 5→13，GUI 探针 Visible=false、界面消失 |

隐藏位来自 pylabview `LVparts.py: OBJ_FLAGS`：`OFFBit3 = 1 << 3  # isHidden`；
`OFFBit0 = isIndicator`。GUI 探针 helper（`probe_visible.vi`，读 Class Name + Visible 数组）验证：
baseline `[true×11]` → 改后 `[true×10, false]`。

**坑**：改标题不联动布局——标签变长后与相邻控件重叠（"TEMP_SET_RENAMED" 压到 "Temp PV"）。
文件改完必须 GUI 截图复查。

### 4.3 字体机制：证伪与根因【实测】

字体表在**主 XML 的 `<FTAB>` 块**：

```xml
<FTAB><Section Index="128" ...>
  <Font Prop2="17" Prop3="0" Prop4="0" Prop6="17" Prop7="241" Prop8="229">
    <Name>Segoe UI</Name></Font>
  ...
</Section></FTAB>
```

控件文字通过 `textRec` 里的 font runs 引用：`textRec` → `<fr elements="1">` →
`<SL__arrayElement class="fontRun">` → `<fontid>N</fontid>`。真实监控 VI 有 538 个 fontid；
fontid 是 FTAB 里 Font 的索引，`Prop2`=字号、`Prop3`=样式标志、`Prop6`=实际字号。

**三种文件改法全部不生效**（GUI 截图字体不变、工具栏始终 17pt）：

1. 改 FTAB 字号 13→20/28（简单 VI 的 FTAB 全 13pt Segoe UI；真实 VI 主用 fontid=10 → 22pt）；
2. 给 textHair 插入 `<fr><fontid>1</fontid></SL__arrayElement></fr>`；
3. 再加 `<flags>1536</flags>` 并改 `<mode>1028→17412`（模仿真实 VI 里带字体的 textHair 结构）。

原因：简单 VI 标签用系统"应用程序字体"，LabVIEW 只在 GUI 显式设置字体时才激活 fontRun 机制，
注入 XML 字段不够——还缺字体表绑定等协同状态。

**复杂 VI 更糟**：真实监控 VI 改 FTAB 字号后，文件里改动确实落盘，但 LabVIEW 打开报
`errorCode 89 / Hex 0x59 "另一个用户修改了该 VI 密码"`——LIvi/LIds/LIbd 三类链接块
pylabview 解析不完整，只能 raw form 保留，重建后校验失败。**复杂 VI 不能安全重建。**

> 【经验】字体/复杂 VI 这两条是文件级编辑的硬边界，别再试了。字体只能 GUI 改；
> "控件看起来小"的实用解法是放大 bounds（本轮交付了"大控件版"VI：控件 1.3~1.6 倍）。

### 4.4 重建的两条铁律【经验】

1. **VI 不能在 LabVIEW 内存里加载时重建**——LabVIEW 不锁文件，重建会成功，但它继续服务
   内存副本，验证时看到的是被替换前的版本。重建到新路径 + 重启 LabVIEW 是干净做法。
2. **文件级校验是唯一可信判据**——脱机 `pylv-extract` 读回改动字段；
   内存读回会骗人（与 `research/15` 的"五点读回"同理）。

`pylv_apply` 只支持 conpane / retarget / placeLabels 三种受限操作，改 bounds/颜色/标题
必须手动编辑 XML + `pylv_rebuild`。

---

## 5. 复用清单

| 工具/文件 | 用途 |
|---|---|
| `gui_watch3.py`（本轮临时目录） | GUI watchdog，坐标点击保存对话框，duration 参数控时长 |
| `ctl_field_replace2.vi` | 按 Label 名定位替换 cluster 内控件（输入 ctl path / target names / ctl source，`\|` 分隔多名） |
| `typedef_tree.vi` | 递归读控件树类名（index path 下钻），定位 XControl 实例 |
| `probe_visible.vi` | VI Server 读前面板 Class Name + Visible 数组，GUI 双向验证 |
| `ctl/Numeric Indicator.ctl` | 非 typedef 内置数值控件，作 Replace 源（从 `vi.lib/inst_ctl.llb` 复制） |
| `hmi_generate.xml` | AIXML 工控界面生成模板 |

GUI 自动化的通用坑（来自 motor 仓库 + 本轮实测）：
- LabVIEW 启动向导/窗口位置会变，所有坐标必须 `GetWindowRect` 动态取，不能硬编码；
- WorkBuddy 等工具窗口会抢焦点，`SetForegroundWindow` 前先用 ALT 键破解前台锁；
- 截图工具显示的是缩略图（约 0.5625 缩放），不要把它当屏幕坐标用；
- 控件选板是 LabVIEW 内部浮窗，`EnumWindows` 枚举不到，只能靠截图 + 坐标。

---

## 6. 对能力地图的修订建议

`research/00-status.md` 的"做不到"清单此前没有明确列 XControl/字体。本轮实测后的准确边界：

- **可交付**：XControl 实例 → 内置控件（VI Scripting Replace + GUI watchdog）；
  前面板位置/大小/颜色/标题/显隐（FPHb XML + rebuild）；AIXML 生成控件与数据流。
- **有条件**：typedef 数据簇字段替换（可做但会丢 XControl 封装显示逻辑）；复杂界面布局（AIXML 无坐标）。
- **做不到**：文件级改字体（三种注入全失败）；复杂 VI 重建（链接块解析不完整，错误 0x59）；
  控件外观样式切换（partsList 的 partID+ImageResID 组合，深度逆向）；中文标签（编码失败）。
