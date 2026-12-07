# Round 33：429 协议解析从硬编码到 CSV 配置——隧道共用、VI 调用 VI、以及环境假象

> 日期：2026-12-07　在线：是　MCP：LabVIEWMCP **v2.3.1**（`5c9afb35`），LabVIEW **2026** 64-bit（gRPC）
> 上一轮：[32-mcp-upgrade-v2.3.1.md](32-mcp-upgrade-v2.3.1.md)
> 场景：真实工控项目（J4900-2019-A / 2034 两种 ARINC-429 协议）从"段定义硬编码进 Case 帧"改造成 CSV 驱动。

---

## 0. 一句话结论

**改造完成，但过程里最大的教训不是写法，是"把环境问题误判成写法问题"差点毁掉正确的 VI**：
一次 `Error 1018` 让同一份 XML 连续校验失败，用**已知通过过的 XML 复测也失败**才确认是
LabVIEW 服务状态坏（scratch VI 累积），重启即恢复——再花两小时改 XML 都是白费。
隧道共用的真正解法也不是逐个合并，而是**消掉制造隧道的结构（Case）和把常量本地化（For 内）**。

---

## 1. 交付形态（最终）

```
UpdateValuesFromVariant.vi          UpdateValuesFromVariant_2034.vi
   └─ Call Parse429.vi                 └─ Call Parse429.vi
      (内置 J4900 CSV 路径)               (内置 2034 CSV 路径)
   └─ Variant To Data → 按名刷新       └─ Variant To Data → 按名刷新
```

- `Parse429.vi`：**CSVPATH 是输入控件**（两协议共用一个解析 VI）
  `Word + CSVPATH → Decoded 变体(簇{Names:string[], Values:dbl[]})`
- 两个 Update VI：3 入 1 出（`Word + Names + PrevValues → Values`），**路径内置为常量**，
  调用方不用管路径。
- 段值算法：动态掩码 `D=2^(lo-1)`、`M=D×(2^width-1)` → `And` → `Quotient & Remainder`
  取 `floor(x/y)` → BNR 类型乘 LSB。

三者全部通过 `lvai_validate_aixml`（errorCode 0）并成功生成（12684 / 9311 / 9312 bytes）。

---

## 2. 研究成果（可复用写法）

### 2.1 二维数组类型与读表

- 2D 字符串数组类型写 `array.2{string}`，**不是** `array{array{string}}`。
- `Read Delimited Spreadsheet` 必须以 `Call` 写：
  ```
  <Call adapt="true" instance="Read Delimited Spreadsheet (string).vi"
        target="Read Delimited Spreadsheet.vi"
        inputs="file path (dialog if empty):...,delimiter (\\t):...,transpose? (F):..."
        outputs="all rows:..." />
  ```
  输出 `all rows` 是 2D 数组。
- 字符串数组常量的 `value` 按逗号字面分割——**元素不能含逗号**，否则被拆成多个元素。

### 2.2 隧道共用的三层解法（本轮核心）

用户反复要求"隧道穿越尽量共用一个点"。逐个合并是死路，正确的三层：

1. **消掉 Case**：For 里套 Case，帧内引用外层 net 会被 AIXML 自动建成一整列隧道。
   改用 `Select` 做条件过滤（`hit ? 新值 : 原值`）——Select 两端类型一致即可，
   全在 For 内，**不需要跨边界**。隧道从 9 个降到 3 个。
2. **常量本地化**：For 内用到的 root 常量（Zero/One/Two/Mask/LSB/Empty/F）必须在
   **For 内部重定义**（副本 uid 用 `i200..i207`），否则 LabVIEW 为每个跨边界引用建一个隧道。
   这是截图里"还有一整列隧道"的真正根因。
3. **入口数据打包**：For 的两个入口数据（Cfg 2D 数组 + Word）用 `Bundle By Name` +
   **带类型的种子簇**合成一个簇过一个隧道：
   ```xml
   <Constant _name="InSeed" type="cluster{array.2{string}.Cfg,int32.Word}"
             value="[[],0]" uid="480" uid_parent="root" .../>
   <Node _name="Bundle By Name" fields="Cfg,Word"
         inputs="Cfg:344.rows,Word:100.w,input cluster:480.seed" .../>
   <!-- For 只有 1 个 In 隧道 -->
   <Tunnel _id="In1" inputs="value:490.in" outputs="value:301.c" .../>
   <Node _name="Unbundle By Name" fields="Cfg,Word"
         inputs="input cluster:301.c" outputs="Cfg:310.cfg,Word:310.w" .../>
   ```
   **关键**：裸 `Bundle` 会报"簇 1 元素 / 数据源类型为空"——必须有种子簇给类型。
   实测从生成的 VI 反向导出 AIXML 确认：`For Loop uid=500 下只有 In1/Out1/Out2 共 3 个隧道`。

### 2.3 VI 里调用 VI（Call SubVI）

- AIXML **不能 Call 项目本地 VI**：`Error 53 / Unsupported SubVI: xxx.vi`。
- **能 Call `user.lib` 下的 VI**（按 bare name）：
  `C:\Program Files\National Instruments\LabVIEW 2026\user.lib\`
- 端子按**标签名**连接：`<Call target="Parse429.vi" inputs="Word:100.w,CSVPATH:103.p" outputs="Decoded:150.dec"/>`；
  端子名写错报 `Object terminal not found for input`。
- 顺序：先生成子 VI 并放进 user.lib，再生成调用方，否则调用方校验报 Unsupported SubVI。
- user.lib 是全局位置：改了项目里的子 VI 必须重新复制过去才生效。

### 2.4 移位寄存器与累积

```xml
<ShiftReg uid="410" uid_parent="400">
  <Left  inputs="value:102.pv" outputs="value:410.cur" uid="411" uid_parent="410"/>
  <Right inputs="value:426.next" outputs="value:400.done" uid="412" uid_parent="410"/>
</ShiftReg>
```
`<ShiftReg>` 本身无 inputs/outputs，线接在两个子元素上；
`Right.inputs` 的 net 名必须和循环内最后一个节点的 outputs **完全一致**，
写错报"移位寄存器从循环内部断开连接"。

### 2.5 中文路径

路径常量里的中文用 GBK 伪装写入 AIXML（`s.encode('gbk').decode('latin-1')`），
反斜杠在 value 里写 `\\`（4 个斜杠经 cp1252 写回成 2 个 → LabVIEW 路径 1 个）。
导出时中文显示为乱码是导出器的显示问题，VI 内部数据正确。

---

## 3. 错误清单（本轮踩的坑）

| 现象 | 真因 | 处置 |
|---|---|---|
| `Unsupported SubVI` | Call 项目本地 VI | 子 VI 放 user.lib |
| `Object terminal not found` | Call 端子名写错 | 按子 VI 控件标签名写 |
| `簇 1 元素 / 数据源类型为空` | 裸 Bundle/Unbundle 无种子簇 | 改用 Bundle By Name + 有类型种子簇 |
| `移位寄存器从循环内部断开连接` | Right.inputs net 名写错 | 与循环内最后节点 outputs 对齐 |
| `Error 42 / 1018 一般错误` | **LabVIEW 服务状态坏**（scratch VI 累积） | **拿已知通过过的 XML 复测**：也失败→重启 LabVIEW；别改 XML |
| `Error 1357 文件已在内存` | VI 被反复生成留在 IDE 内存 | 先生成到 `_new.vi` 再 cp 回正式名 |
| `Error 91 变体数据类型不兼容` | grpc `run_vi_as_top_level` 传 I32 字符串 | 走 ActiveX（pylabview）后端；或内置常量探针 |
| COM `comCallTimedOut` | ActiveX 会话被对话框卡死，连带 gRPC RPC 超时 | 等或重启；与 VI 正确性无关 |
| Case 帧内引用外层 net → 成列隧道 | AIXML 自动建隧道 | 消掉 Case 用 Select；常量移入 For |
| 两个 For 串联（Parse 输出→Update 输入）报 Index Array 类型错 | 隧道类型推断失败 | 用 Call 子 VI 绕开（各 VI 独立校验） |
| uid 以数字开头 | 符号 uid 必须字母/下划线开头 | `523i` → `c3` |
| `duplicateUid` 预检警告 | 两个元素同 uid（如控件和常量都 101） | LabVIEW 会静默重编号，导出对不上；改成唯一 |

---

## 4. 方法论（可迁移）

1. **两个 For 串联不行，就用 Call 分层**——AIXML 里跨 For 传数组的隧道类型推断不可靠，
   让每个 VI 独立校验、用 Call 传变体，反而稳。
2. **"隧道多"先问是不是结构造成的**：Case 帧引用外层 → 成列隧道；For 引用 root 常量 → 成列隧道。
   消除成因（Select / 本地化常量）比合并隧道有效得多。
3. **Error 1018 先证伪服务**：拿一个上次通过过的 XML 再跑一次。它也失败就是环境问题，
   重启 LabVIEW——这是本轮最贵的一课（差点为环境错误重写 XML）。
4. **验收分级**：AIXML 校验通过 → 生成成功 → 导出反向确认结构（数隧道、看路径）→ 实跑。
   本轮因 ActiveX 会话反复卡死，第 4 级多次只能靠 Python 复现逻辑，已在文档中如实标注。
5. **用户说"不要多一个 VI"时要逐字确认改哪个文件**：本轮三次理解偏差（合并成一个 VI /
   新建主 VI / 改错文件），最后明确是"改 `UpdateValuesFromVariant.vi` 本身，内部 Call 解析 VI"。

---

## 5. 产物

- `Parse429.vi`（通用解析，CSVPATH 输入）
- `UpdateValuesFromVariant.vi`（J4900，内置路径）
- `UpdateValuesFromVariant_2034.vi`（2034，内置路径）
- 两份 CSV 段定义：J4900 435 行/43 标号、2034 423 行/48 标号

均在用户本地项目（非本仓库）；本轮经验固化于本文与 `06-best-practices.md`。
