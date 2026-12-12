# Round 42 · 「AIXML 写 → Scripting 改 → lvproj 文本增删」闭环探索

> 上一轮（R41）把真实工程的面板还原做到像素级；本轮换一个问法：
> **能不能不依赖 LabVIEW 版本，把“写 VI、改 VI、增删工程条目”三件事都变成可编程、可复现的操作？**
> 结论：**写**已闭环（AIXML 双向），**增删工程条目**已闭环（lvproj 是 XML，可直接编辑），
> **2026 上的就地修改**还差一层适配（属性/类名命名空间变了），2018 上已完全可用。

---

## 0. 一句话

`AIXML` 负责“生成”，`VI Scripting` 负责“就地改与验收”，`lvproj` 的 XML 文本编辑负责“工程增删”——
三者拼起来，LabVIEW 工程的读写不再受 GUI 限制；**唯一的缺口是 2026 的属性命名空间适配**。

## 1. 命题拆解与结论

| 命题 | 结论 | 证据 |
|---|---|---|
| AIXML 能把 VI 写出来吗 | ✅ 能 | `lvai_convert_aixml_to_vi`：validate 0.4 s + convert 0.2 s，产物 4 459 B |
| 写出来的 VI 能读回 AIXML 吗 | ✅ 能，0.3 s | 同一 VI → 8 行声明（744 B），含 uid 与连线网名 |
| 能在已生成的 VI 上就地改吗（2018） | ✅ 能 | 已加控件 + Add 节点 + 3 根线并 `run` 出值 |
| 能在 2026 上就地改吗 | ⚠️ 部分 | 能开（0.00 s）、能读属性、**能跑值**；改图仍缺 26 版 worker/类名适配 |
| 工程增删必须用 GUI 吗 | ❌ 不必 | `.lvproj` 是 XML，`lvproj_edit.py` 自测 451→452→451 全绿 |

## 2. 2026 会话：三处补丁才连得上

`lvscript` 的版本白名单是 `(18, 21)`，本机装的是 2026（26.3、x64），直接连会被拦。三处最小补丁：

| # | 位置 | 改动 | 原因 |
|---|---|---|---|
| 1 | `SUPPORTED` | `(18, 21)` → `(18, 21, 26)` | 版本白名单 |
| 2 | `_installation_missing` | 2026 把 `vi.lib/Utility/traverseref.llb` 变成目录形态，`is_file()` 误判；开关 `LVPATCH_RELAX_HOME=1` 只校验 `LabVIEW.exe` | 环境探针误报“不是可用安装” |
| 3 | `__init__` 的 locale 加载 | `if major == 18` → `if major in (18, 26)` | 不加载中文标签映射时，`search_styles` 直接报 1113；补上后恢复 **1117** 种对象 |

补丁后实测：

```
identity : {'home': '...\LabVIEW 2026', 'major': 26, 'year': 2026, 'version': '26.3', 'bitness': 64}
styles   : 1117
open OK  : 0.00s
nodes    : 2
```

## 3. 2026 的属性命名空间变了（关键发现）

对同一个 AIXML 产物的 VI 引用逐项探测：

| 属性 | 2026 结果 | 说明 |
|---|---|---|
| `Panel` | ✅ 650117137 | 仍可用 |
| `FrontPanel` | ✅ 650117137 | 与 Panel 同 ID（别名） |
| `Diagram` | ✅ 676331545 | 仍可用 |
| `ConnectorPane` | ✅ 688914451 | 仍可用 |
| `BlockDiagram` | ❌ 无此属性 | 建议名 `Mods.BlockDiagram` —— 命名空间化 |
| `Title` | ❌ 无此属性 | 建议名 `FP.Title` —— 前面板属性移到 `FP.*` |
| `OwningProject` | ❌ 无此属性 | 建议名 `OwningApp` |
| `find('Control')` | ⚠️ 0 个 | 类名表（1117 风格）与对象遍历的类名不同源 |
| `find('Indicator')` | ❌ 1092 | TRef Traverse 拒绝 |
| `ref.Panel`（原生 COM 动态属性） | ❌ `PyIDispatch` 无动态属性 | 必须走 `Invoke(DISPID)`，不能靠 `getattr` |

> 一句话：**2026 把对象属性按 `FP.` / `BD.` / `Mods.` 前缀分层了**，R1–R41 里所有“旧名直取”的写法在 26 上都要加映射表。
> 这不是坏消息——它恰好说明属性表可以**按版本枚举后自动生成**，而不是硬编码。

## 4. 三件工具实测

### 4.1 AIXML → VI（写）

```
validate: 0.4 s   controls 3 + indicator 1 + nodes 2   wires routed: 5 / left generic: 0
convert : 0.2 s   4 459 B
```

### 4.2 VI → AIXML（读回，8 行）

```xml
<VI _name="Demo_y_eq_kx_plus_b.vi" description="...">
  <Control _name="X" type="double" uid="30" value="5" outputs="value:30.value" />
  <Control _name="K" type="double" uid="31" value="2" outputs="value:31.value" />
  <Control _name="B" type="double" uid="32" value="3" outputs="value:32.value" />
  <Indicator _name="Y" type="double" uid="33" inputs="value:35.x+y" />
  <Node _name="Multiply" uid="34" outputs="x*y:34.x*y" inputs="y:31.value,x:30.value" />
  <Node _name="Add"      uid="35" outputs="x+y:35.x+y" inputs="y:32.value,x:34.x*y" />
</VI>
```

### 4.3 2018 上的就地修改（已闭环）

打开 → 读标签 → 加指示器 `Y2` → 加 `Add` → 3 根 `Connect Wire` → `save` → `run`：
`X=5,K=2,B=3 → Y=13, Y2=26`（Y2 = Y + Y）。

### 4.4 lvproj 文本增删（不用 GUI）

```
python lvproj_edit.py <proj.lvproj> --self-test
XML 可解析: 是 | Item 总数=451 | 其中 VI=405
XML 可解析: 是 | Item 总数=452 | 其中 VI=406
XML 可解析: 是 | Item 总数=451 | 其中 VI=405
往返: before=(451, 405) mid=(452, 406) after=(451, 405) -> PASS
```

真实工程 `产品测控软件.lvproj`：87 511 B、451 个 Item、405 个 VI。
条目结构就是 `<Item Name="x.vi" Type="VI" URL="../x.vi" />`，所以增删是**文本操作**：
可批量、可 diff、可回滚、可进 CI——这比 GUI 点击彻底，也与“工程必须手工维护”（R3 结论）不矛盾：
手工维护的是**语义**，格式本身完全可以程序写。

### 4.5 纯 AIXML 四面往返（不经过 Scripting）——实跑 PASS

在 8 行样例上**手改两行**（加 `Y2` 指示器 + 一个 `Add` 节点，`Y2 = X + K`），再走 `validate → convert`：

```
validate_v2 : 0.4 s   5 个面板对象 + 3 个节点   wires routed: 6, left generic: 0
convert_v2  : 0.2 s   4 623 B（v1 为 4 459 B）
2026 打开   : nodes = 3（v1 为 2）—— 新增节点确实落进 VI
2026 实跑   : X=5, K=2, B=3 → Y=13.0, Y2=7.0   → VERDICT: PASS
```

这条链**没有任何 Scripting 参与**：VI → AIXML（读回）→ 改声明 → AIXML → VI（重生成）→ 跑值。
它证明“改 VI”可以不靠 IDE：**改的是声明，不是图。**

## 5. 边界（本轮没能闭环的）

1. **AIXML 产物回不到 2018**：composer 写 2020+ 格式，2018 报 `0x465 文件版本比当前 LabVIEW 版本新`。所以“AIXML 写 + 2018 改”跨版本不可组合；要么全程 2026，要么全程 2018。
2. **2026 的就地编辑**：属性读取本身可用（`Name/Path/Panel/Diagram/ConnectorPane` 全 OK，且 `run` 能跑出 `Y=13, Y2=7`），但有两个坑：
   (a) **顺序敏感**：先 `find`/`traverse` 再 `prop_get`，后者全部报 1026；
   (b) 改图依赖的 worker 参数名（`SetControlValue('p', …)`）在 26 上对不上，`traverse Indicator` 报 1092。
   `IDispatch` 类型信息能拿到（`GetTypeInfoCount=1`、`cFuncs=228`），但 `GetNames` 全为空，无法自动枚举属性名——映射表仍需逐项探测（本轮已列 10 项）。
3. **lvproj 增删未做“LabVIEW 打开验证”**：自测只保证 XML 合法与条目计数正确；工程结构语义（例如加到哪个 Folder、是否需要 `<Property>`）仍由人决定。

## 6. 复现

```powershell
# 2026 会话（三处补丁已在 tools/lv2026_session.py 里封装）
$env:LVPATCH_RELAX_HOME="1"
python lv2026_session.py probe
python lv2026_session.py open <某个.vi>        # 打印 Panel/Diagram/nodes

# AIXML 双向（需 labview-mcp）
python -I mcp_drive.py LabVIEWMCP.exe calls_roundtrip.json

# 工程增删（不需要 LabVIEW）
python tools/lvproj_edit.py <proj.lvproj> --self-test
python tools/lvproj_edit.py <proj.lvproj> --add "上位机程序" --url "../新VI.vi"
python tools/lvproj_edit.py <proj.lvproj> --remove "新VI.vi"
```

## 7. 交付物

- `tools/lvproj_edit.py`：lvproj 增删/列出自测工具
- `tools/lv2026_session.py`：2026 适配会话（白名单 + 安装校验放宽 + locale 映射）与属性探针
- `examples/roundtrip/aixml_roundtrip.xml`：8 行 AIXML 样例（由真实 VI 反导）
