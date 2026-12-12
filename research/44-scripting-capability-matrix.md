# Round 44 · Scripting 能力矩阵：30 项实测，29 PASS

> 用户要求：改前面板、添加模块、修改连线，全部试一遍。
> 本轮把三大方向拆成 30 个可判定项，在 LabVIEW 2018（32 位 + 中文）上逐项跑，
> 每项都留了 PASS/FAIL 与证据。结果：**29 PASS / 1 FAIL**，唯一的 FAIL 是属性时序限制，不是能力缺失。

---

## 0. 结论

| 方向 | 项数 | PASS | 说明 |
|---|---|---|---|
| 前面板 | 9 | 9 | 增删控件、标签、位置、颜色、字号、可见性、禁用、装饰 |
| 框图模块 | 8 | 8 | 运算/常量/While/Case/属性节点/调用节点，含常量赋值 |
| 连线 | 6 | 6 | 控件→节点、节点→节点、**一对多扇出**、节点→指示器、枚举、删除 |
| 窗格/持久化 | 7 | 6 | 整理、保存、运行读值均通；连接器窗格在编辑期读不到（1026） |

**运行证据**：干净 VI 里 `In1=5, K=2` → `Multiply` → 扇出相加 → **`Out1=20.0`**，一次跑通。

## 1. 五条关键 API（都是本轮实测出来的正确写法）

| 要做的事 | 正确写法 | 常见错法 |
|---|---|---|
| 改位置/尺寸 | `prop_set('Control','Position', ref, (200,40,300,120))` | `Control.Bounds`（不存在） |
| 改文字颜色 | `prop_set('Text','TextColors[]', label, [200])` | `Control.ForegroundColor`（不存在） |
| 改字号 | `prop_set('Text','Font Size', label, 18)` | `Control.Font`（不存在）；`Font.Size`（Font 是元组不是引用，1113） |
| 常量赋值 | 先用 `GObject.Class Name` 取真实类名，再 `prop_set(cls,'Value',ref,7.5)` | 猜 `Numeric Constant.Value`（1113）、`Numeric.Value`（1058） |
| 取控件端子 | `prop_get('Control','Terminal', ref)` | `Node.Terminals[]`（1058） |

常量真实类名：`DigitalNumericConstant` / `StringConstant` / `BooleanConstant`——**必须反查，不能猜**。

## 2. 连线能到什么程度

| 场景 | 结果 |
|---|---|
| 控件端子 → 节点输入 | ✅ `Connect Wire(dst, Wire Source=src)` |
| 节点输出 → 节点输入 | ✅ |
| 同一源接两个输入（扇出） | ✅ 自动分支；**两根视觉分支属于同一根 wire 对象**（所以 5 条视觉连接枚举出 4 根） |
| 节点输出 → 指示器端子 | ✅ |
| 枚举连线 | ✅ `find(vi,'Wire')` |
| 删除连线 | ✅ `remove([wire], clean_wires=False)`，4 → 3 根 |
| 跨结构隧道 | 本轮未单测（结构内放置需要 frame 引用） |

## 3. 两个坑（会让人误判“能力不行”）

1. **空结构会让 VI 断开**
   放一个 `While Loop #1` 或 `Case Structure` 而不接「条件/选择器」端子，`VI.Run` 报 `0x3EB 无法执行该 VI`。
   这不是 Scripting 失败，是 VI 本身不合法。做法：结构与运行验证分开两个 VI，或放结构后立刻补必需端子。
2. **连接器窗格在编辑期不可读**
   `VI.ConnectorPane` 在 VI 打开编辑时返回 `1026`；保存/关闭后再读才正常（2026 上同样规则）。
   所以“读窗格”要放在保存之后，或另开会话。

## 4. 仍未闭环的一项（诚实记录）

**常量作为连线源**：`Node.Terminals[]` 在中文版 2018 上取不到（属性被本地化为「接线端[]」，lvscript 的别名表缺这一条），
`DigitalNumericConstant.Terminals[]` 也为空。
本轮绕行方案：用输入控件代替常量（工程里等价）。
正解是给 lvscript 补一条别名 `Terminals[] → 接线端[]`——已定位到 `_member` 的 alias 路径，属于工具缺陷而非 LabVIEW 限制。

## 5. 复现

```powershell
Get-Process LabVIEW | ? { $_.Path -like '*LabVIEW 2018*' } | Stop-Process -Force
python tools\probe_scripting_matrix.py      # 30 项，输出 data/scripting_capability_matrix.csv
```

## 6. 交付物

- `data/scripting_capability_matrix.csv`：30 行，`area,item,result,detail`
- `tools/probe_scripting_matrix.py`：可复跑的矩阵脚本
- 生成的 `Matrix.vi`（含 7 类模块 + 4 根线）与 `MatrixRun.vi`（跑出 20.0）

## 7. 对生成器的意义

现在 `build_*` 可以放心用下面这套“动作词汇表”，不再靠猜：

```
panel : Numeric Control (modern) / Numeric Indicator (modern) / Flat Box
        Label→Text / Position / Visible / Disabled / TextColors[] / Font Size
blocks: Multiply / Add / While Loop #1 / Case Structure / Property Node / Invoke Node
        Numeric Constant(+DigitalNumericConstant.Value) / String Constant / False Constant
wires : Connect Wire(Wire Source=…)；扇出直接重复源；删除用 find('Wire')+remove
```
