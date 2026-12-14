# 研究看板：AI 借助 MCP 开发 LabVIEW 程序

> 本文件是**滚动看板**，只回答三个问题：方向在哪、走到哪了、现在能/不能做什么。
> 每轮研究结束更新本文件与 `06-best-practices.md`，详细论证仍在 `20~24-*.md` 等单轮文档里。
> 最近更新：Round 51（2026-12-15，**2018 侧的 RT 目标也立不起来**：`NI-PXIe8840-APSC`（RT PXI Chassis / PharLap x86）在 2018 里同样报「不支持的项」，根因是 2018 Real-Time 模块**安装被 NI 26.5 平台组件拒绝**（`AddOns\Real-Time` 的 Version/Path 皆为空），见 [51-2018-rt-target-module-blocked.md](51-2018-rt-target-module-blocked.md)）；同一轮把工程 585 个 VI 做了零拓扑变更的框图规范化（12 次提交）。
>
> 上一轮：Round 49（2026-12-13，**能不能整体迁到 2026 → 不能**：读 PE 头证明 4 个厂商 DLL 全是 32 位（2026 只有 64 位）、`ModuleMarkers` 证明 2026 没装 Real-Time 模块（下位机 PXIe-8840 的 rtexe 编不出来）、等距切片证明 2026 上还有 16.5% 的 VI 断开；2018 侧复测 645/0/0，故**不迁移**，见 [49-migrate-to-2026.md](49-migrate-to-2026.md)）。上一轮 Round 48（封装收敛到不动点：640 个 VI + llb 里判死 "(The)" 整条产品分支，见 [48-encapsulation-convergence.md](48-encapsulation-convergence.md)）。

---

## 0. 命题与答案的一句话

**命题**：AI 能不能只靠 MCP over gRPC / ActiveX，从零写出可编译、可运行、可测试的复杂 LabVIEW
程序——含类、接口、事件、状态机、多 VI 工程？

**当前答案**：**能，但有一条极窄的正确路径**。窄在三个地方：

1. **写法是硬约束**：AIXML 有 15 条铁律 + 37 条上游 lint 规则，违反其中约 6 条时
   **不报错、照样跑、结果是错的**（静默失败）。
2. **验收必须脱离工具自述**：`ok:true` 不等于做成了，`execState 0` 不等于没做成，
   唯一的判据是读盘 + 实跑。
3. **环境本身会撒谎**：装了两个 LabVIEW 时 pylabview 认的是 2018；MCP 服务器被关掉时
   表现和"工具不存在"一模一样；`lvai_status` 的端口可能是死的。

这三条构成了整个研究的骨架：**先把"假的成功"和"真的失败"分开，再谈生成能力。**

---

## 1. 研究方向（四竖一横）

| 方向 | 问题 | 现状 |
|---|---|---|
| **A. 生成（synthesis）** | 一份需求文档 → AIXML → `.vi`，能到多复杂？ | 单 VI / 状态机 / 多 VI / 事件结构 / 面板移植 全线打通 |
| **B. 编辑（editing）** | 已有 VI 上改，而不是重生成 | 读侧坐标 → 写侧补丁 / bundle 深编 / `pylv_apply` 四级手段已定型 |
| **C. 面向对象（LVOOP）** | 类、接口、继承、override、动态派发 | 建链全通 + **类调用方端到端跑出值**（2018 工位）；派发绑定在编辑期完成，**运行时派发观测不到**（边界已钉死） |
| **D. 测试（verification）** | AI 写的东西谁来判对错 | **Caraya 全链打通（R22）**：generate_test → generate_runner → run_caraya_tests 读 JUnit，全程 pylabview；无框架自包含测试（R13）与负对照并用 |
| **E. 横向：闸门与工具化** | 把经验变成不依赖人记性的检查 | 16 条自研规则 + 上游 37 条 + 工程审计，全部离线可跑 |

横向这条是本研究最实的产出：**每一条踩过的坑，最终都要变成一条能在 2.5 秒内报出来的规则。**

---

## 2. 进度总表（Round 1–23）

| 轮 | 日期 | 在线 | 主题 | 一句话结论 | 提交 |
|---|---|---|---|---|---|
| 1 | 10-18 | 是 | 面板美化（HMI 复原） | 像素级验证闭环；10 条面板铁律 | `c56987c` |
| 2 | 10-18 | 否 | 单 VI 生成 | AIXML 两端（面板/程序）正交；终端名查不猜 | `10018bc` |
| 3 | 10-18 | 否 | 复杂程序 | ShiftReg 种子必须根级；多 VI 走 `loadedSubVIs`；`.lvproj` 要手写 | `10018bc` |
| 4 | 10-18 | 否 | 状态机 + `.ctl` + 读侧 | 状态类型必须内联枚举；终值必须经 SR；VI→AIXML 回导保真 | `d9e8fe0` |
| 5 | 10-19 | 否 | pylabview 编辑链 | uid 坐标系跨 AIXML/RSRC 共享；改动分四级 | `8607ddd` |
| 6 | 10-19 | 否 | retarget 根因 + 生成器 | 链接名 = 被调 VI **内部 Name**；单选项 Case 必坏 | `f9e5bf5` |
| 7 | 10-20 | 否 | typedef 竞态 + 上游追踪 | 双保存顺序错 = 库锁死且单看文件完好 | `1ed447d` |
| 8 | 10-20 | 否 | 五道闸门（上游汇总） | 分层生成 + 文件级验证 + 冷启动复核 | `f8703a1` |
| 9 | 10-21 | 否 | v2.2.0 能力差 + 铁律变代码 | 106→126 工具面；uid 基线是 4200 不是 100 | `3de9ffb` |
| 10 | 10-21 | 否 | 25 次冷构建语料普查 | 类阶段占 49% 成本；3 个测试失败全是负对照 | `356a4c9` |
| 11 | 10-22 | **是** | 首次在线实测 | 真实工具面 99 个/23 RPC；4 条属性规则由真机拒绝得出 | `21004e2` |
| 12 | 10-22 | 是 | 边界 / 事件超时 / 面板移植 | 线不能隐式穿结构边界；Event Timeout 端子无 AIXML 写法 | `f31f80a` |
| 13 | 10-23 | 是 | 连接器窗格 + 测试层 | **`conIdx` 才是"在不在位上"**，缺了静默空接 | `1b72a50` |
| 14 | 10-23 | 是 | LVOOP 全链 + 装错的螺丝 | pylabview 在这台机器上答的是 LabVIEW **2018** | `bbde2aa` |
| 15 | 10-26 | 是 | **2018 工位**：无 Nigel 的一天 | composer 写的 2026 戳 VI 被 2018 打开并跑对（versionWarning 被推翻）；类调用方端到端；**派发绑定在编辑期**，P15 钉死 | `3e1825a` |
| 16 | 10-26 | 是 | **gRPC 路线恢复**：2026-capable 工位 | 全链路 author→compile(grpc)→run(pylabview) 跑通（y=42）；三处新规则 LV017/018/019；遗留 p16 LVOOP 树验证为合法 2026 中文工程 | `0a5be93` |
| 17 | 10-27 | 是 | **gRPC 掉线也能跑**：pylabview-only 闭环 + 循环方言 | gRPC/Nigel 本会话未起，整条 AI→AIXML→compile(pylabview)→run(pylabview) 闭环照通；**LV020 循环边界规则落成**；首个真机跑通的"复杂程序"旗舰样例 `examples/complex-demo/Accumulator.vi`（四 shift register 累计 Sum/SumSq/Product，N=3/5 数值逐位吻合） | `b515485` |
| 18 | 10-28 | 是 | **HTML→VI 前面板移植 + 深度换肤** | 4 个 HTML 主界面移植为纯前面板 VI；bundle XML 换肤配方（坐标/颜色/字体/mojibake 中文管线）全钉死；**两条死路**（装饰件注入不渲染、克隆控件拒载）做实验排除；**绘图区黑底不在 XML 里**——自研 `helper_graph_style.vi` 运行时写 `Plot Area:Colors:BG Color` 解决；NI 校验器失效改走 pylabview 后端合成 | `39bc34d` |
| 19 | 10-28 | 是 | 单基座迭代法：图形控件内部几何 / `howGrow` / 验证工具的假象 | 控件写绝对坐标、零件写相对坐标；`howGrow`="加载时是否重算"；**自研打印助手导出 PNG 非 1:1**（量像素改用 PrintWindow 截真窗）；`scaleRect` 是轴位置的唯一杠杆 | `c9bf141` |
| 20 | 10-30 | 是 | **多 VI 编排（P6 关闭）+ 冷机无人值守闭环** | 顶层 Call ×2（迭代子 VI + 汇总子 VI）N=5/3 两点验证逐位吻合；**pylabview 对 Call 查磁盘不查 IDE 内存**（R6 的 `openVI:true` 前提属 gRPC 路线）；`ensure_labview` 自己拉起 LabVIEW；`scripts/mcp_call.py` 无 IDE 直驱（本轮 9 次调用全经它） | 本轮 |
| 21 | 10-30 | 是 | **三层嵌套多 VI 链 + batch 直驱定型** | 孙→子→顶（Call 在 While Loop 内，深度 2）N=3/4 两点逐位吻合（12/3、20/4），R20 配方原样适用**无新方言**；`mcp_call.py` batch 模式：一轮=一份 JSON 计划+一次运行，幂等可重放（复跑 5 s）；G0 `net-unconsumed` 首次实战命中 | 本轮 |
| 22 | 10-30 | 是 | **Caraya 装包 + 测试层全链打通（D 方向关闭）** | "缺件"被修正：MCP 侧工具齐全，缺的只是 Caraya 运行时；.vip 即 zip 手工装（`vipm-io/caraya` 2.0.0，728 文件，含一次路径返工）；正对照 tests=3 failures=0、负对照 failures=1 **指名被改用例**、恢复归零；判据全部来自磁盘 JUnit 报告 | 本轮 |
| 23 | 10-30 | 是 | **升级 labview-mcp v2.0.1→v2.3.1（P3 主体关闭）** | 零迁移升级：release zip 与安装布局同构，停进程→旧目录改名备份→解压→重打 resolve.py 补丁；**上游 v2.3.1 仍带 `labview_root()` first-hit bug**（208→657 行大改未修，P9 扩容）；114 工具面确认（layout_diagram(s)/error_list/dump_schema 在位）；R22 Caraya 套件重放全绿 | 本轮 |

**七次"环境/工具假象"结案**，这是最值得记住的部分——因为它们看起来都像工具缺功能：

| 症状 | 当时判断 | 真因 |
|---|---|---|
| 工具明明装了却调不到（R11） | MCP 版本旧 | 服务器在 UI 里被手动关了 |
| `generate_test` 报 `noTerminals`（R13） | 测试工具不支持 | 生成的 VI 没有连接器窗格（写侧从没设过 `conIdx`） |
| 建类报 `no Add Class.lvlib`（R14） | 工具缺能力 | pylabview 认错安装（2018 没有 AddClass/AddInterface） |
| convert 警告 "2018 refuses (Error 1125)"（R15） | 2018 打不开 2026 戳产物 | **静态版本比较的误判**：2018 经 VI Server 通道打开并运行了 2026 戳的 composer 产物（6×7=42 实测） |
| `run_vi_and_read_values(grpc)` 报 `helperAixmlInvalid`（R16） | run 工具坏了 | **gRPC 的 run helper 在中文 2026 下自身校验不过**（helper AIXML 损坏）；run 改走 `backend:"pylabview"` 即好（LV019） |
| `lvai_status` 报 "Could not find a port serving lvai.LVAI"（R17） | gRPC 全挂、工具全废 | **gRPC/Nigel AI 服务没起，但 LabVIEW.exe 在跑**；整条闭环改走 `backend:"pylabview"`（convert + run）照样通（R17 实证），这是掉线时的"逃生舱" |
| Caraya 测试一直"未通"（R13 判断缺件，此后各轮未装） | 工具链缺 Caraya 支持，需 VIPM 装包 | **MCP 侧三个 Caraya 工具一直在 99 工具面里**，缺的只是 vi.lib 里的运行时；.vip 即 zip，手工铺 728 个文件即通（R22），VIPM 根本不需要 |

---

## 3. 能力地图

### A. 已验证可交付（端到端跑过，且从文件侧复核过）

| 能力 | 证据 |
|---|---|
| 叶子 VI：数组 12 节点、簇（Bundle/Unbundle）、结构三件套、类型转换 | `artifacts/round6`、`14-*.md` |
| 状态机（状态表 → AIXML 生成器，帧×隧道全自动） | `artifacts/round6`、`gen_statemachine.py` |
| 多 VI + Call + 运行出值 | `artifacts/round5/6`，`Sum=12/Average=4` |
| 事件结构：帧与注册存活（含 Timeout 帧的存在） | `artifacts/round12`，3 个 EventSpec |
| 面板保留移植（supplied panel + 生成程序） | `artifacts/round12/out/Grafted Scaled.vi` |
| `.ctl` typedef + 描述符读回 | `artifacts/round4` |
| LVOOP：接口 + 接口方法 + 类 + 子类 + override + 4 访问器 | `artifacts/round14/lib/`，6179B 类文件 |
| **LVOOP 调用方端到端**：path 常量替身 → `swap_subvis` constantsJson → 类方法调用 → 实跑出值（`"Temp Sensor"` / 负对照 `"Sensor"`） | `artifacts/round15/p15/`，2018 工位 |
| 无框架自包含测试（正 `AllPass=true` / 负 `false`，误差 1） | `artifacts/round13` |
| `.lvproj` 容器手写 + 对账审计 | `artifacts/round14`，5 工程 0E/0W |
| **全链路 author→compile→run（gRPC 恢复后）**：AI 写 AIXML → NI 编译器出 .vi → 实跑读数（y=6×7=42）；run 走 pylabview 避开损坏的 gRPC helper | `artifacts/round16/scale-double-r16.aixml.xml` + `Scale Double R16.vi`，2026-capable 工位 |
| **全链路 pylabview-only 闭环（gRPC 掉线也能跑）**：`convert_aixml_to_vi(backend:"pylabview")` 写 .vi + `run_vi_and_read_values(backend:"pylabview")` 实跑；不依赖 NI 的 gRPC 服务 | `examples/complex-demo/Accumulator.vi` + `Accumulator.aixml.xml`，R17 |
| **复杂算法 VI（While Loop + 四 shift register + 条件终止）**：AI 写 AIXML 实跑出值 | `examples/complex-demo/`：N=3→Sum6/SumSq14/Product6；N=5→Sum15/SumSq55/Product120；循环方言 LV020 钉死 |
| **HTML→VI 前面板移植 + bundle 深度换肤**：4 个 HTML 主界面 → 纯前面板 VI；绘图区底色等引擎默认经 VI Server 属性运行时改写（渲染 PNG 像素级验证） | `examples/hmi-html-port/`（4 .vi）+ `artifacts/round18/`（换肤脚本、helper_fp_print、helper_graph_style + AIXML 源、渲染图），R18 |
| **多 VI 编排（顶层 Call ×2，P6）**：N 进 → 迭代子 VI（While Loop + 双 SR）→ 汇总子 VI（Divide）→ Sum/Count/Mean 出；int→DBL 提升穿越子 VI 边界与顶层窗格；N=5/3 两点与手算逐位吻合 | `examples/multi-vi-demo/`（3 AIXML + 3 .vi），R20 |
| **冷机无人值守闭环**：`lvai_ensure_labview` 自起 LabVIEW 2026（gRPC 仍死照跑）→ convert(pylabview) ×3 → run(pylabview) ×2 出值 | `artifacts/round20/`，R20 |
| **三层嵌套多 VI 链（Call in loop，深度 2）**：顶层 → 子（While Loop 内 Call 孙 VI 累加）→ 孙（纯乘法）；Sum 值共穿越 4 道窗格；N=3/4 两点与手算逐位吻合；R6/R20 配方原样适用，无新方言 | `examples/nested-multi-vi-demo/`（3 AIXML + 3 .vi），R21 |
| **Caraya 测试层全链（AI 写、AI 判）**：`generate_test`（placeholder 路线，期望常量自动标签）→ `generate_caraya_test_runner` → `run_caraya_tests` 读 JUnit；正 3/0、负 3/1（failing 指名 case）、恢复归零；全程 pylabview，一轮=一份 batch 计划 | `examples/caraya-demo/`（2 工具生成 .vi + JUnit 报告）+ `artifacts/round22/`，R22 |

### B. 有条件可用（有坑，按配方走才行）

| 能力 | 条件 |
|---|---|
| 任何要被 `Call` 的 VI | **必须手写 `conIdx`**，否则窗格不存在，Call 静默空接（LV014/LV015） |
| 方法源 VI | 同上是硬要求：`panePattern 4815` 救不了，缺 `conIdx` 死在 `no <cons> array` |
| 类链 | 顺序：interface（含全部方法）→ class（实现并覆盖）→ child → accessors；条目被冲掉先 `close_active_project` |
| 实现接口的类 | **不能缺 override**，否则整类 broken，而报错说的是"要用完整版 LabVIEW" |
| `exec_state` / `run_and_read` / `add_class_method` / `swap_subvis` | 一律显式 `backend:"pylabview"`；**2018 工位同样全绿**（compose 纯 Python + ActiveX） |
| 类调用方 | 预期 `execState 0` 中间态；换常量后**调用目标随常量类重定界**（编辑期绑定，沿数据流溯源，静态洗涤器拦不住） |
| 事件 Timeout 帧 | 帧建得出来，但超时端子无 AIXML 写法 ⇒ 永不触发（LV013） |
| 中文版环境 | 4 个 helper 文档被拒（`helperAixmlInvalid`）⇒ `signalsJson`、`connector_pane`、`graft(grpc)` 不可用 |
| DQMH 单个 request VI | 半成品，差两个库限定 SubVI 的解析目标 |

### C. 当前做不到（不是没试，是表达不出来）

- `.ctl` 作为 `type=`（任何拼写都被文法拒）
- 单选项枚举的 Case 结构（composer 写空隧道桩，`execState 0`）→ 单态机改走直线逻辑
- `Split Array` 节点（composer 不认，用 Array Subset / Delete From Array 替代）
- `timestamp` 字面量常量（**被静默丢弃**，convert 回 0、回导空串 ⇒ 闸门 G3.5 强制）
- 凭空创建 malleable VI；DQMH 完整模块；Actor Framework（未测）
- 没有任何 RPC 能创建 `.lvproj`（只能手写容器）
- **运行时动态派发**：类值唯一可 author 的来源是常量，而常量喂进来的动态调用**编辑期即绑定到最派生实现**（沿数据流溯源、穿越成员边界、与声明线类型无关）；运行期设定父类型窗格端子这条路，AIXML 写不出类端子、run 工具也没有类实例字面量。残路：IDE 手搭调用方，或等上游补类说明符常量语法（`To More Generic Class` 的 `target class`）

---

## 4. 度量数字（可直接引用）

| 指标 | 值 | 出处 |
|---|---|---|
| 真实工具面 | **114**（109 `lvai_*` + 5 `pylv_*`，v2.3.1，R23 升级后；升级前 v2.0.1 为 99/23 RPC） | `artifacts/round23/tool-surface-v231-114.json` |
| 上游冷构建语料 | 25 篇 / 4409 行 / 57 类 / 193 VI / 112 测试 | `artifacts/round10` |
| 语料里的测试失败 | 3 个，**全部是故意负对照**；23/25 跑了负对照 | `19-*.md` |
| 类阶段成本占比 | **49%**（且是失败集中的那一半）；typedef 仅 10% 且一次过 | `19-*.md` |
| 全库 AIXML 体检 | 75 份：30E / 278W / 59info（LV014 后）→ LV015 后 31E | `tools/audit_aixml.py` |
| `conIdx` 覆盖率 | **38 / 383 端子 = 9.9%** | `22-*.md` |
| 自研铁律 | 20 条（LV001–LV020）+ 上游 37 条，全部离线 | `tools/lvrule_check.py` |
| pylabview-only 闭环 | gRPC/Nigel 掉线时仍可 author→compile→run（只需 LabVIEW.exe 在跑） | `examples/complex-demo/`，R17 |
| 复杂算法 VI 实测 | Sum/SumSq/Product 在 N=3 与 N=5 下数值逐位吻合手工值 | `examples/complex-demo/Accumulator.vi` |
| 2018 工位闭环 | compose 0.5–1.5 s；类方法 20–50 s；swap 2–5 s；run 5–18 ms | `24-*.md` |
| 会话经济学 | 延迟占比 3.6~9.7 : 1，每轮中位 7.1 s，重启中位 30.75 s | `17-*.md` |
| 类父链接离线解析 | 468 个类，13 个"父类"其实是接口 | `artifacts/round11/lvclass-parents.json` |
| gRPC 权威接口面（dump_schema） | **23 RPC**（proto3，package lvai） | `artifacts/round16/dump_schema_summary.txt` |
| p16 继承扫描（per-tree） | 4 类 / 3 有父 / 父全为接口 / 0 未解析 | `artifacts/round16/p16-parent-scan.json` |
| 多 VI 编排实跑（R20） | Sum/Count/Mean 在 N=5（15/5/3.0）与 N=3（6/3/2.0）与手算逐位吻合；run 3 ms | `examples/multi-vi-demo/` |
| 冷启动→出值（R20） | ensure 45 s + convert 3.1 s（3 份）+ run 3 ms；全程无 IDE、无 Nigel | `29-*.md` |
| 嵌套链 batch 直驱（R21） | 2 计划 / 8 调用幂等可重放（首轮约 20 s、复跑约 5 s）；convert 0.6–1.0 s；run 2–3 ms；首轮 0E/1W → 补 Count 后 0E/0W | `artifacts/round21/` |
| Caraya 测试层（R22） | generate_test 108.5 s（首次，含 placeholder+retarget+渲染）；runner 19.0 s；跑一轮 6.3–6.6 s；set_constant 改期望 5.1–6.3 s；负对照+恢复 4 步约 24 s | `artifacts/round22/` |

---

## 5. 闸门现状（G0 → G5）

| 闸门 | 判据 | 手段 | 状态 |
|---|---|---|---|
| **G0** 离线预检 | 铁律全绿 | `python tools/audit_aixml.py --summary <f>`（2.5 s，0 RPC） | 已入日常 |
| **G1** 需求定稿 | 数据模型/端子表/用例写死 | 提示词模板 | 人肉 |
| **G2** 分层生成 | 叶子 → 类 → 编排 | `generate_vi` / `add_class_method` | 通 |
| **G3** 结构验证 | validate 只报 `Unsupported SubVI:` 才放行 → `execState 1` | `validate_aixml` / `generate_vi` | 通（grpc 需 pylabview 兜底） |
| **G3.5** 常量存活 | 常量 convert→回导后值不丢 | 自建往返探针 | 强制（`timestamp` 必死） |
| **G4** 文件级验证 | 读盘：描述符、`udClassDDO`、链接、`stdPath` | `pylv_extract` + grep `*_FPHb.xml` | 通 |
| **G5** 运行 + 冷启动 | 实跑数值 + 负对照 + 重建后重开 | `run_vi_and_read_values` | 通（测试层 Caraya 已通，R22） |

另有 `tools/lvproj_audit.py`：**唯一读 `.lvproj` 的闸门**，专抓"工具写进去的条目被 LabVIEW
的旧内存副本冲掉"这个形状（表象是 `classIndex:-1`，看起来像路径拼错）。

---

## 6. 未解问题与下一轮优先级

| 优先 | 事项 | 为什么排这里 |
|---|---|---|
| **P1** | IDE 手搭一个"父类型窗格端子"调用方给人/AI 读 | R15 钉死了边界：运行时派发需要"父类型线+子类型值"，而类值只能来自常量（编辑期绑定）。一个手工样本就能让 AI 照着 graft/改写 |
| **P2** ~~已关闭（R22）~~ | 装 Caraya → 再跑 `generate_test(pylabview)` | **R22 关闭**：.vip 即 zip 手工装（`vipm-io/caraya` 2.0.0，VIPM 不需要）；三级全通，正/负对照齐备，见 `examples/caraya-demo/` 与 `research/31-*.md`。`lvai_typedef_tree` 的 `fpsane.cpp(1140)` 崩溃本轮未触发，保持开放 |
| **P3** ~~已关闭（R23）~~ | 升级 labview-mcp ≥ v2.2.0 → `lvai_dump_schema` 逐条 diff | **R23 关闭升级主体**：v2.0.1→v2.3.1 零迁移完成，`resolve.py` 补丁已重打（上游仍带 first-hit bug，见 `research/32-*.md` §2）；**遗留**：`lvai_dump_schema` 名字级 diff 与 P4/P5 新工具首测推 Round 24 |
| **P4** | `lvai_layout_diagram` 首测 | **本机 v2.0.1 工具面无此工具**；**上游 v2.2.x 已交付**（自研布局引擎，2026-10-16 起内置于所有写入流程）——升级后即测，补 AI 产物"人看不懂"的最后一块 |
| **P5** | `lvai_error_list` 回诊 Round6/8 那些 `execState 0` 的档案 | **同上，v2.0.1 无此工具**；R17 改用"编译+运行真机验证"替代其部分意图（循环样本已验） |
| **P6** ~~已关闭（R20）~~ | 多 VI 版复杂程序：顶层 VI Call 一个迭代子 VI + 一个汇总子 VI | **R20 关闭**：`examples/multi-vi-demo/` 两点验证逐位吻合；R6 配方在 pylabview 路线细化为"**查磁盘、按顺序**"（`openVI:true` 属 gRPC 路线）。**R21 纵深**：嵌套 Call 链（Call 在 While Loop 内、被调方自身含 Call，深度 2）同配方照通，见 `examples/nested-multi-vi-demo/` |
| **P7** ~~已关闭（R22）~~ | 测试层判据脚本（读 JUnit `.xml`，`Broken ≠ Failed` 即 fail-fast） | **R22 关闭**：`lvai_run_caraya_tests` 自带 JUnit 判据（`ok` 只认本次运行所写、含至少一测、无 failure/error 的报告），`failing[].case` 指名失败用例、`kind` 区分 failure/error——脚本要做的判断工具已内置 |
| **P8** | 覆盖空白：字符串/路径节点、Network Streams、XControls | 后者 v2.2.0 + pylabview 才支持 |
| **P9** | 给上游报版本警告的误判（2018 经 VI Server 不拒开 2026 戳产物） | 我们改不了上游代码，但文档里的这句话正在把用户吓退 |
| **P10** | P1 的父类型调用方 / 运行时动态派发 | R20 网络调研：**上游 v2.3.1 仍无类端子语法**（类身份不编码进 AIXML 类型串，动态端子仅 `connection:"dynamic"` 标注）；等上游补类说明符常量语法 |

---

## 7. 当前环境（每轮开头核对）

| 项 | 值 |
|---|---|
| LabVIEW | **2026-capable（装 2015–2025 + 2026；pylabview 经 resolve.py 补丁认最高版本 = 2026）；2018 32-bit 也装着**；`LabVIEW.exe` 进程在跑（升级后 MCP 进程需 IDE 重连或由客户端拉起） |
| MCP server | **`LabVIEWMCP.exe` v2.3.1（`5c9afb35`，114 工具，R23 升级）**；旧 v2.0.1 整目录备份在 `labview-mcp.v2.0.1-bak\`（回滚=改名回来）；`resolve.py` R14 补丁已重打（`labview_root()` 取最高版本安装） |
| gRPC 服务 | R20 冷机起步：`lvai_status` 十一候选端口全不可用；`ensure_labview` 只把 IDE 拉起（服务随 Nigel 起，需人手动开）。**闭环不依赖它**——convert+run 走 `backend:"pylabview"` 照常通（R17/R20 双实证） |
| pylabview 安装解析 | **需本机补丁** `bin/scripts/aixml-pylabview/resolve.py`（两个 base 取最高版本；R23 在 v2.3.1 上重打，diff 存 `artifacts/round23/resolve-patch-r14.diff`），`resolve.py.orig-round14` 为上游原版备份 |
| 已知缺件 | ~~Caraya~~（**R22 已手工装通**：`vipm-io/caraya` 2.0.0，728 文件铺入 LabVIEW 2026 目录；配方见 `research/31-*.md` §1）。仍缺：`jki_rsc_toolkits_palette`（仅调色板图标，跑测试不需要） |
| 已知坏件 | 4 个 helper AIXML 被中文版拒收；`signalsJson` 在 pylabview 路线仍被拒；**gRPC run helper 在中文 2026 损坏**（LV019，run 走 pylabview 即可）；gRPC 路径须反斜杠（LV017）；pylabview 读侧中文乱码（LV018）；pylabview `versionWarning` 误报"2018 在跑"（cosmetic bug，忽略） |
| 死条目 | `mcp.json` 里 `labview-cli` 指向已删除的 `Desktop\新建文件夹 (3)\...`，建议在 UI 删除 |

**存活判据**（不要信 `lvai_status` 的缓存）：`tasklist` 有 `LabVIEW.exe` 即够 pylabview 路线跑；
要 author/compile 走 grpc 才需要 `lvai.LVAI` 端口 LISTENING（随 Nigel 起，需人手动开）。

---

## 8. 复现入口

```bash
# 0) 离线预检（永远先跑这个）
python tools/audit_aixml.py --summary research/artifacts/round13/conidx-probe-b.aixml.xml

# 1) 工程对账
python tools/lvproj_audit.py "research/artifacts/round14/Lvoop Demo.lvproj"

# 2) 冷构建语料普查（无需 LabVIEW，需上游 checkout）
python tools/cold_build_census.py <upstream>/bin/docs

# 3) 类父关系离线扫描
python tools/lvclass_parent_scan.py <dir> --json

# 4) 线上最小闭环（gRPC 在线时）
lvai_status → lvai_validate_aixml(backend:"grpc")
→ lvai_convert_aixml_to_vi(backend:"grpc", 反斜杠 viPath)   # LV017：路径必须反斜杠
→ lvai_convert_vi_to_aixml(backend:"grpc", 回读比对)          # LV018：中文工程回读用 grpc
→ lvai_run_vi_and_read_values(backend:"pylabview")            # LV019：gRPC run helper 损坏，run 走 pylabview

# 5) 2018 工位类调用方闭环（Round15 配方，详见 24-*.md §6）
generate_vi(path替身方法AIXML, backend:pylabview)
→ add_class_method(lvclassPath, methodsJson, projectPath, backend:pylabview)
→ generate_vi(调用方AIXML)            # 预期 failedAtStep:"convert"
→ swap_subvis(constantsJson:[{label,class}], backend:pylabview)
→ run_vi_and_read_values(backend:pylabview)   # 读出值

# 6) gRPC/Nigel 掉线也照样跑（pylabview-only 闭环，Round17 配方）
#    lvai_status 报 "Could not find a port serving lvai.LVAI" 时不要慌：
lvai_convert_aixml_to_vi(backend:"pylabview",           # pylabview 自带 composer 写 .vi，不调 NI 的 gRPC RPC
    aiXmlFilePath:"<repo>/examples/complex-demo/Accumulator.aixml.xml",
    viPath:"<repo>/examples/complex-demo/Accumulator.vi")   # 路径反斜杠（Windows）
lvai_run_vi_and_read_values(backend:"pylabview",         # 经 LabVIEW ActiveX 实跑，只需 LabVIEW.exe 在跑
    viPath:"<repo>/examples/complex-demo/Accumulator.vi", inputsJson:'{"N":"5"}')
#   → Sum=15, SumSq=55, Product=120, Done=true（循环方言见 LV020）
```

# 7) 多 VI 编排（Round20 配方，P6 已关闭；冷机无人值守）

```bash
# 0) 冷机起步：LabVIEW.exe 不在跑？先拉起（gRPC 不来也无妨，run 走 ActiveX）
lvai_ensure_labview(waitSeconds:45)     # startedByThisCall:true → LabVIEW 2026 起来了

# 1) 子 VI 先、调用方后——顺序是硬约束；openVI:true 在 pylabview 路线被接受且被忽略
#    （composer 对 Call 查磁盘不查 IDE 内存，R6 的 openVI 前提属 gRPC/NI 路线）
lvai_convert_aixml_to_vi(backend:"pylabview", aiXmlFilePath:"<repo>/examples/multi-vi-demo/Accumulate N.aixml.xml", viPath:"<repo>/examples/multi-vi-demo/Accumulate N.vi")
lvai_convert_aixml_to_vi(backend:"pylabview", aiXmlFilePath:"<repo>/examples/multi-vi-demo/Mean Of Pair.aixml.xml",  viPath:"<repo>/examples/multi-vi-demo/Mean Of Pair.vi")
lvai_convert_aixml_to_vi(backend:"pylabview", aiXmlFilePath:"<repo>/examples/multi-vi-demo/Multi VI Demo.aixml.xml", viPath:"<repo>/examples/multi-vi-demo/Multi VI Demo.vi")

# 2) 两点实跑验证
lvai_run_vi_and_read_values(backend:"pylabview", viPath:"<repo>/examples/multi-vi-demo/Multi VI Demo.vi", inputsJson:'{"N":"5"}')   # → Sum=15, Count=5, Mean=3.00000000000000
lvai_run_vi_and_read_values(backend:"pylabview", viPath:"<repo>/examples/multi-vi-demo/Multi VI Demo.vi", inputsJson:'{"N":"3"}')   # → Sum=6,  Count=3, Mean=2.00000000000000

# 3) 本会话 IDE 没挂载 lvai_* 工具？用 scripts/mcp_call.py 直驱（stdio JSON-RPC，纯标准库）：
python scripts/mcp_call.py --server "C:\path\LabVIEWMCP.exe" call lvai_status
python scripts/mcp_call.py --server "C:\path\LabVIEWMCP.exe" list --out tools.json
```

---

## 9. 这份研究的方法论（可迁移到别的工具链）

1. **先证伪环境，再证伪工具，最后才怀疑自己的写法。** 三次环境假象都是这个顺序救回来的。
2. **每个结论都要有两种证据**：工具自述 + 独立读数（读盘/实跑）。只有一种的，标"未验证"。
3. **坑先记录，再规则化。** 记在 `06-best-practices.md` 是给人看的，落到 `tools/lvrule_check.py`
   才是给下一轮的 AI 看的——它不会记得上一轮为什么不能用 `Split Array`。
4. **A/B 只改一个变量。** conIdx 四分支、panePattern 二分支、单态机 vs 状态机，都是这么定的。
5. **负对照是测试的一半。** 语料里 3 个失败全是故意的；自己写的测试第一个要写的是"应该失败的那个"。

---

## 10. Round 39 增补（2026-12-10）：跨版本生成 + Access 段定义库

新增 [39-access-segment-db-and-lv18-direct-parser.md](39-access-segment-db-and-lv18-direct-parser.md)：把 ARINC429 段定义从 CSV 迁到 Access，做出单 VI「输入 32 位 Word → 从 Access 读规则 → 输出实际值」。

三条可迁移的新规则：
1. **composer 可生成老版本 VI**：`--lv-version 18 --labview-root <2018 安装>`，产物实测 2018 可打开可运行；调用老版本 `vi.lib` 库必须指定 root。
2. **`Variant To Data` 必须接 `error in`**，否则输出类型不定型，下游 Bundle 报 `bad type=0x40` —— 一个看似可选的端子决定编译成败。
3. **VI 常量在 zlib 压缩块里**：XML patch 运行时无效，二进制等长 patch 才生效；且只动 LVSR 常量块，碰 VICD 后面板就没了。

这一轮用户连续 5 次推动（"还是 CSV"→"我要解析 VI"→"别管报错写出来"），每次都是把"我以为做成了"和"真做成了"之间的距离再压缩一点——正是上面方法论第 2 条的又一次现场演示。

---

## 11. Round 40（2026-12-12）：真实工程架构重构的可行性与死结

新增 [40-global-config-init-and-login-refactor.md](40-global-config-init-and-login-refactor.md)：对一套 699 VI 的工业测控工程验证「初始化读全 + 全局缓存 + 模块独立 + 值改变检测替代队列」，并给出 C# 重写的对照实证。

三条结构性死结（都是实测，不是推测）：
1. **LV2 全局跨目录 = 多实例**：同名 `Cache2D.vi` 在不同目录是不同实例，INI 与 DB 模块数据不共享；跨目录重定位又受 composer 中文路径编码限制，单例统一走不通。
2. **子 VI 裸名同目录绑定**：入口 VI 拷到隔离目录即断链；"交付两个 VI"只能是两个入口，支撑 VI 必须留工程原目录。
3. **vi.lib 依赖（`tp=0` 链接）在 2018 打不开**：`AccessLink` 内调 `NI_Database_API.lvlib`，无法物理内联成单文件。

对照结论：同样架构用 C# 重写（32 位 csc + ACE.OLEDB.12.0）无上述任一约束，初始化 11 表 + 4 CSV 全绿、登录 5/5、GUI 5/5。**R40-1..4 四条新铁律已写入单轮文档第 7 节**。

产物：`research/artifacts/round40/`（报告 3 份 + 两个入口 VI + 中间 VI 13 个 + C# 源码）。

---

## 12. Round 47（2026-12-13）：真实工程精简落地——69 个 VI 退场

新增 [47-dead-code-refactor.md](47-dead-code-refactor.md)：对 728 个 VI 的工业测控工程做「保留功能、精简代码」的第一阶段，结果是 659 个 VI、上位机 674 个 VI 加载体检 0 断开。

三条可迁移的新规则：
1. **调用图只能提嫌疑人**。本工程 1454 条调用点里 930 条没有路径、104 个名字在工程里不存在（都在 `.llb` / `.lvlib` / `vi.lib` 里），任何基于入度/可达性的死代码清单都会把 55%~60% 的 VI 误判成死的。而且它真的按名动态加载 VI（`Build Path(常量"功能选择.vi") → Open VI Reference → Run VI`）。
2. **定罪靠字节**：LabVIEW 一定把目标 VI 的名字写进某个文件（链接路径 / 字符串常量 / `.lvproj` / `.lvlib` / `.llb` 名字表）。四种编码 × 全部文件类型 × **文件内容小写化**后零命中，才算没人指向它。阈值不能高于 3 字节（`429GV.vi` 就是被 6 字节阈值放走的，删完三个 429 VI 立刻断开）。
3. **删后体检必须有删前基线**。RT 侧本机没有 DAQmx，天然 18 个断开；不做基线就会把「本来就断」记成「被我删坏」。基线不可得的目标侧，整侧退出。

产物：`scripts/` 六个脚本（出候选 / 零引用扫描 / 引用体检后归档 / 还原 / 加载体检），`data/refactor_candidates.csv`、`data/unreferenced.csv`；归档在工程树外的 `_精简归档_20261213\`，每批带 `manifest.csv`（sha256）可一键回滚。

---

## 13. Round 48（2026-12-13）：封装收敛的可行边界——640 个 VI + llb 里判死一整条产品分支

新增 [48-encapsulation-convergence.md](48-encapsulation-convergence.md)：把零引用收敛到**不动点**（VI 728 → 640，累计 −88 / −12.1%；typedef 108 → 86，−22），上位机 645 文件体检 **0 断开 / 0 读不到**，下位机 65 健康 / 16 断开（= 缺 DAQmx 基线）。

四条新规则：
1. **前缀陷阱**：`A.vi`、`A B.vi`、`A.ctl` 共存时，只搜 `A.vi` 会把 `Access Read.vi` / `读取电压电流.vi` / `设置电压电流.vi` 判成「在用」。必须搜裸名并打印**后续 8 字节**逐个判读，全部不是 `.vi` 才可判死。
2. **`.lvproj` 不是引用证据**：本工程用 `NI.DISK=true` 磁盘文件夹自动展开（440 条目里只有 2 个本地 URL = 两个文件夹），所以归档 VI 不会留悬空条目，`.lvproj` 里出现某 VI 也不能当作有人在用。
3. **llb 要拆开看**：成员同居一个二进制文件，文件级扫描无法定位「谁调谁」；导出成独立 `.vi` 后再建图，且必须同时覆盖 `.vi` 调用边与 `.ctl` typedef 边（只看 AIXML 的 `<Call target>` 会把 `Board Resource Cluster` 这类 typedef 误判成死成员）。
4. **2018 上 llb 成员不可脚本化**：`GetVIReference('x.llb\m.vi')` 与 `'x.llb/m.vi'` 都报 `0x7`，`SaveInstrument` 想「另存进新 llb 重建」也卡在同一处 —— 删 llb 成员只能在 LLB Manager 人手做。
5. **AIXML 摊平路线正式否决**：AIXML 产物是 2020+ 格式，2018 报 `0x465`；`Glo_配置缓存.vi` 就是上一轮用 LV2026 存过的事故现场（本轮确认零引用后归档）。

判死结论：`系统支持.llb` 46 个成员里 **7 个死成员 = 整个 "(The)" 产品分支（328 KB）**，外部引用 0，名字在整个工程里只出现在该 llb 内部；其余 3 个变体（Acq/APSC/Dev）都在役。数据见 `data/llb_members.csv`，删除的 5 步操作与验收命令见正文 §4.2。

另外补掉一个 R47 的盲区：`find_unreferenced.py` 只收 `.vi`，`.ctl` 从来没人扫过。本轮补扫 108 个 typedef，判死并归档 **22 个零引用 typedef（127 KB）**（`UsrDefCtr_*` 7 个、`CTL(Program)` 6 个、`协议操作\CTL` 4 个等），归档后两侧体检均无回归。

**还有一个必须记下的工具缺陷**：R47 的容器豁免是「沿祖先目录找 `.xctl`」，而 `测试操作\支持文件\` 这一层正好放着一个 `.xctl`，
于是整棵子树 200+ 个 VI 全被豁免，「零引用收敛到 0」其实是规则挡出来的。改成「只看 VI 自己所在目录」后重跑，
暴露出 **114 个候选 / 2.45 MB**（`协议操作` 37 个、`子面板(Program)\支持文件` 23 个、`General(Mode)` 17 个…）。
这批**本轮故意不删**：`产品参数曲线.vi` 字节里有一条指向 `Action Log File.vi` 的链接，而这个文件名在工程里不存在
（只有 4 个 `Action Log File ( xxx ).vi` 变体），该 VI 的 `Exec.State` 体检却是 1（健康）——
说明本工程存在「链接名对不上、LabVIEW 仍能模糊重链」的语义，字节零引用 ≢ 运行时不用。
收尾办法：真机按型号/模式全跑一遍，用 `Application.Open VIs` 记录实际载入集合，与 114 个做差集（见正文 §11）。

产物：`scripts/llb_audit.py`、`data/llb_members.csv`、`data/unreferenced.csv`（0 行 = 不动点）、归档 `batch6_lv2026污染` / `batch7_级联` / `batch8_同名副本` / `batch9_零引用typedef`。

---

## 14. Round 49（2026-12-13）：能不能整体迁到 2026？——不能（三条硬阻断，实测）

新增 [49-migrate-to-2026.md](49-migrate-to-2026.md)。指令是「如果 2018 不行就整体迁到 2026」，所以两个分支都量了：
**2018 行**（上位机 645 文件复测 **645 健康 / 0 断开 / 0 读不到**），**2026 不行**。

三条硬阻断，全部实测：

1. **4 个厂商 DLL 全是 32 位**。直接读 PE `Machine` 字段：`AEC429A.dll`、`AEC429D6.dll`、
   `RegisterCodeVerifyDLL.dll`、`PcSerialNo.dll` 全部 `0x14c (PE32)`；2026 只有 64 位。
   ⇒ 429 模块 38 个 VI + 引用 `RegCodeCheck` 的 2 个 VI，**40 个 100% 断开**，且没有「改个路径」的修法。
2. **2026 没装 Real-Time 模块**。判据 `resource\ModuleMarkers\`：2018 有 `modules-realtime.txt`，2026 只有 `modules-desktop.txt`。
   而 `.lvproj` 里下位机是 **`RT PXI Chassis  NI-PXIe8840-APSC`** 目标 + `APSC_IOServerApp` 构建规范
   ⇒ 2026 里这个 rtexe **一个字节都编不出来**。
3. **2026 上仍有 16.5% 的 VI 说不清原因地断开**。等距切片 1/4（182 个，覆盖全树）：152 健康 / 30 断开，
   其中 429 占 9、注册码 1、其余 20 分散在 XControl / 系统支持 / SubVI / 测试操作 / 下位机 DAQmx。
   根因样本就是 R48 埋的伏笔：`产品参数曲线.vi` 有一条指向**不存在的** `Action Log File.vi` 的链接，
   2018 靠模糊重链活着，2026 不猜了 → 断开。**2026 不是跑不起来，是把 2018 一直在替你掩盖的坏链全翻出来了。**

另外 `Program Files (x86)\National Instruments\` 下最高只到 LabVIEW 2018 —— **NI 从 2022 起不再发行 32 位 LabVIEW**，
「升个版本」在 32 位世界里没有下一站。

五条新规则（最值钱的是前两条，各有 5 秒成本却能一次否掉整条路线）：

1. **R49-1**：迁移前先读厂商 DLL 的 PE `Machine` + 看 `resource\ModuleMarkers\`。本工程 = `PE32 ×4` + 缺 `modules-realtime.txt`。
2. **R49-2**：32 位 LabVIEW 到 2018 为止，`Program Files (x86)` 下的最高版本就是证据。
3. **R49-3（2026 批量体检必须分片）**：单会话连续 `GetVIReference` 到 76~276 个之间会整体失效，失效后连之前健康的文件也打不开。
   判据：**同一文件单独开会话能开 ⇒ 会话退化，不是文件坏了**。分片 75~150 个/进程。
4. **R49-4**：`Exec.State` 偶发 `0x3E8「VI 的状态与该操作不兼容」`，要单列；`.ctl` 没有该属性，读不到时按「能打开=健康」处理。
5. **R49-5**：2018 的模糊重链（链接名 ≠ 文件名）换任何版本都会当天爆成「新故障」，升级前必须先坐实这类链接。

本轮**未迁移**，也**未写过任何文件到 2026 副本**（只做 `GetVIReference` + 读属性，没调用过 `SaveInstrument`），
所以那份 953 文件的 2026 工作副本保持原样，2018 工程零污染。

产物：`migrate_2026.py`（`scan` / `save` / `--shard i/n`）、`analyze_2026_breakage.py`（剥离级联后按 DLL/RT/XControl 分类的静态根因分析）、
`mig2026_shard0.json`（152/30/0）、`mig2026_scan_full.json`（558/135/33，含会话退化假象，仅作对照）、`verify2018_host.json`（645/0/0）。
