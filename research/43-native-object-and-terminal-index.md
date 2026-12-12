# Round 43 · 原生对象与端子索引（Scripting 的“字典”）

> 用户的问题：AIXML 有一堆做不到的事，那就把 Scripting 方向补硬。
> 补硬的第一步不是写更多调用，而是先把**可用的东西有哪些**变成一张表——名字、ID、端子、归属。
> 本轮导出两份 1117 行的对象表与一份端子实测表，并量到一条关键结论：
> **对象层跨版本零差异，属性层与端子层才是版本/语言的分裂点。**

---

## 0. 一句话

LabVIEW 的原生对象表（名字 + `primResID`）在 2018 与 2026 之间**逐项完全一致（1117/1117，0 差异）**；
真正会变的是**属性名**（26 的 `FP.*`/`BD.*`）与**端子名的本地化**（中文版 `Property Node` 的端子叫「属性」）。
所以 Scripting 的索引应该分三张表：对象表（稳定）、属性表（按版本）、端子表（按语言×版本）。

## 1. 对象索引怎么来的

`lvscript` 内部靠一个 Ring 常量拿 `New VI Object` 的原生风格表（`name -> primResID`）。
把它整表导出即可，无需逐个试错：

```python
styles = s._native_styles()          # {name: primResID}
```

导出结果：

| 版本 | 行数 | 与另一版差异 |
|---|---|---|
| LabVIEW 2018 (x86, 中文) | 1117 | — |
| LabVIEW 2026 (x64, 中文) | 1117 | **0**：无新增、无缺失、无 ID 变化 |

分类分布（两版完全相同）：

| 分类 | 数量 | 说明 |
|---|---|---|
| other | 435 | 大量 DAQmx/VISA/CAN 常量与专用节点 |
| panel | 163 | 控件/指示器/图表/表格类 |
| file-io | 127 | 文件、TDMS、配置、XML/JSON |
| numeric | 106 | 算术/比较/取整 |
| io-device | 102 | DAQmx / VISA / CAN / Modbus 入口 |
| array-cluster | 80 | 数组与簇操作 |
| function/refnum | 51 | 引用、类、变体 |
| structure | 49 | 循环/条件/事件/公式/顺序 |
| string | 4 | 字符串（大部分被上面归类抢占，见注） |

> 注：分类是关键字启发式，**权威字段是 `name` 与 `primResID`**。
> `primResID` 与 AIXML 的 `<Node>` 用的是同一套 ID（`Add=1050`、`Multiply=1052`），所以这张表对两条路线通用。

## 2. 端子实测（43 个常用对象）

对常用对象逐个放置并读端子，样本（完整见 `data/native_terminals_common.csv`）：

| 对象 | 端子（按返回顺序） |
|---|---|
| `Multiply` | `x*y` / `y` / `x` |
| `Subtract` | `x-y` / `y` / `x` |
| `Divide` | `x/y` / `y` / `x` |
| `Quotient & Remainder` | `x-y*floor(x/y)` / `floor(x/y)` / `y` / `x` |
| `Select` | `s?t:f` / `f` / `t` / `s` |
| `Greater?` | `x > y?` / `y` / `x` |
| `Not` | `.not. x?` / `x` |
| `And` | `x .and. y?` / `y` / `x` |
| `String Length` | `length` / `string` |
| `Concatenate Strings` | `concatenated string` / `string` |
| `Number To Decimal String` | `decimal integer string` / `width (-)` / `number` |
| `To More Specific Class` | `specific class reference` / `error out` / `target class` / `reference` / `error in` |
| `Property Node` | `reference` / `reference out` / `error in (no error)` / `error out` / **`属性`** |
| `Invoke Node` | `reference` / `reference out` / `error in (no error)` / `error out` / **`方法`** |

## 3. 三个必须知道的坑（本轮实测）

1. **控件的端子不走 `Node.Terminals[]`**
   `s._terminals(控件)` 报 1058。控件要用 `s.prop_get('Control', 'Terminal', ref)`——这是唯一正确入口，
   也是 `Connect Wire` 的源/目标。
2. **结构没有 `terminals`**
   `While Loop #1`、`Formula Node` 返回空；`Case Structure` 返回一个空名；
   `Event Structure` 只给 `Event Registration Refnum`。结构要走 `Tunnels` / `Frames`，不能用端子表连线。
3. **端子名会被本地化**
   中文版 2018 里 `Property Node` 的第 5 个端子叫 **`属性`**，`Invoke Node` 叫 **`方法`**。
   所以端子表必须记录“语言 + 版本”，英文名不能假设通用——这正是 AIXML 铁律里“终端名必须查、不能猜”的物理原因。

## 4. 对两条路线的意义

| 用途 | 这张表怎么用 |
|---|---|
| Scripting | `new_object(owner, name)` 的名字合法性、`_terminals` 的键名、`Control.Terminal` 的存在性 |
| AIXML | `<Node _name="X">` 对应 `primResID`；多版本生成可复用同一 ID |
| 跨版本 | 对象层无需分支；只在**属性表**做 18/26 映射（`Panel`/`FP.Title`/`Mods.BlockDiagram`） |
| 跨语言 | 端子表按语言分列，中文版把 `属性`/`方法` 映射回 `Properties[]`/`Methods[]` |

## 5. 复现

```powershell
# 对象表（2018 用 32 位 python；2026 用 64 位 python + 打过补丁的 lvscript）
python lvobj_index.py --tools <lvscript目录> --lv 2018 --out data/native_objects_2018.csv
python lvobj_index.py --tools <lvscript目录> --lv 2026 --out data/native_objects_2026.csv

# 端子表
python lvterm_index.py            # 输出 data/native_terminals_common.csv
```

## 6. 交付物

- `data/native_objects_2018.csv` / `data/native_objects_2026.csv`：1117 行，`primResID,name,category`
- `data/native_terminals_common.csv`：43 行常用对象的端子实测（含失败项与原因）
- `tools/lvobj_index.py`、`tools/lvterm_index.py`

## 7. 下一步（把索引变成生成器的输入）

1. 属性表：按 18/26 各导一份（26 已确认 `FP.*`/`BD.*` 分层，`GetNames` 不可用，需逐项探测）。
2. 端子表扩展到 163 个面板控件 + 49 个结构（结构改走 Tunnels/Frames）。
3. 用这三张表驱动 `build_*` 生成器：名字来自对象表、连线键来自端子表、属性来自属性表——**不再手写字符串**。
