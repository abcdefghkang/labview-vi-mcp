# Round 48：「封装收敛」的可行边界——再退 19 个 VI，并把 `.llb` 里的整条产品分支判死

> 对象：`产品测控软件 - 副本`（LabVIEW 2018 32-bit，上位机 + PXI RT 双目标）
> 上一轮（R47）把死代码从 728 压到 659，并留下三个「下一轮靶子」。本轮做两件事：
> ① 用更硬的口径把零引用收敛到**不动点**（再退 19 个）；② 把 `.llb` 内部封装一次性体检完，
> 结论是**还剩 7 个死成员（整个 "(The)" 产品分支），但 2018 上没有任何脚本能删 llb 成员**。
>
> 结果：**640 个 `.vi`（本轮 −19，累计 −88 / −12.1%）**；上位机 666 个文件体检 **0 断开 / 0 读不到**；
> 下位机 66 健康 / 16 断开（= 缺 DAQmx 的基线，无回归）。

---

## 1. 本轮结果

| 项 | 数值 |
|---|---|
| VI 数 | 728 → 659（R47）→ **640**（本轮 −19） |
| typedef（`.ctl`） | 108 → **86**（本轮 −22，补上了 R47 只扫 `.vi` 的缺口） |
| 工程文件数 / 体积 | 993 → **953** 个 / 73.92 MB（VI 占 19.11 MB） |
| 上位机体检 | **645 健康 / 0 断开 / 0 读不到**（含剩余 65 个 `.ctl`） |
| 下位机体检 | 65 健康 / 16 断开（全部 DAQmx/RT 相关；R47 基线 18，删后 16） |
| 零引用扫描 | `.vi` 按 R47 口径 **0 个**；**修正过度豁免后为 114 个候选 / 2.45 MB（见 §11，本轮故意不删）**；`.ctl` 22 个（已清） |
| 归档批次 | `batch6_lv2026污染`(1) / `batch7_级联`(16) / `batch8_同名副本`(2) / `batch9_零引用typedef`(22) |

---

## 2. 三个新口径（本轮最值钱的部分）

### 2.1 「裸名 + 后续字节」二次确认

R47 的口径是搜 `主名.vi`。本轮发现它在两种常见命名下会给出**假命中**，进而放过真死代码：

| 现象 | 例子 | 只搜 `X.vi` 的结论 |
|---|---|---|
| 同前缀的更长名字 | `Access Read.vi` vs `Access Read ALL.vi` | 以为 `Access Read.vi` 在用 |
| 同前缀的 typedef | `读取电压电流.vi` vs `Ctrl_程控电源GEN40-19_读取电压电流.ctl` | 以为 VI 在用 |
| 同前缀的参数名 | `设置电压电流.vi`（残留仅为控件**标签文本**） | 同上 |

所以定罪要多一步：搜**裸名**（不带扩展名），把每个出现位置后面 8 个字节打出来看，
只有当**所有**出现位置的后续字节都不是 `.vi` 时，才能判死。实测输出形如

```text
access read | gbk | ...\03_ReadConfige.vi   | 后续=b' all.vi\x00'     ← 是 Access Read ALL.vi
读取电压电流 | gbk | ...\VI_28V程控电源控制_1.vi | 后续=b'.ctl'          ← 是 typedef
设置电压电流 | gbk | ...\VI_28V程控电源控制_1.vi | 后续=b'\xb2\xce\xca\xfd...' ← 是 GBK 标签文本
```

这一层把 16 个候选里 15 个一次定死。第 16 个是 `Login.vi`：裸名在 `.llb` 里有命中，
跟到上下文一看是 `adodb._connection_login` 这个 **ADODB 属性名**，不是 VI 链接 → 同样定死。

### 2.2 `.lvproj` 不是引用证据，也不会被归档弄成悬空

`产品测控软件.lvproj` 里两个目录条目是

```xml
<Item Name="上位机程序" Type="Folder" URL="../上位机程序">
    <Property Name="NI.DISK" Type="Bool">true</Property>
</Item>
```

`NI.DISK=true` 表示**磁盘文件夹自动展开**，工程树里的 VI 不是逐条列出来的：440 个条目中只有 2 个本地 URL（就是这两个文件夹），
其余全是 `&lt;vilib&gt;` 依赖项。推论有两条：
1. 归档 VI **不会**在工程里留下悬空条目（无需改 `.lvproj`）；
2. 反过来，`.lvproj` 里出现某 VI 也**不能**当作「有人在用」。

### 2.3 `.llb` 成员体检（`scripts/llb_audit.py`）

`.llb` 里所有成员住在同一个二进制文件里，**按文件**做字节扫描无法区分「A 成员调用 B 成员」。
做法是把成员导出成独立 `.vi`（本轮用既有导出快照 `llb_vi/`），然后逐成员扫其它成员名——
这一步同时覆盖子 VI 调用边**和** typedef（`.ctl`）依赖边，比只看 AIXML 的 `<Call target>` 完整。

判定链：外部引用（工程内除该 llb 之外的全部文件，四种编码）+ 内部依赖图 → 从 24 个「有外部引用的成员」
做 BFS，走不到的就是死成员。

---

## 3. typedef 补扫：22 个零引用（R47 只扫了 `.vi`）

`find_unreferenced.py` 只收 `.vi`，于是 `.ctl` 一直是盲区。本轮补扫 108 个 typedef：
判据同样是「四种编码 × 全文件类型（`.vi`/`.ctl`/`.xctl`/`.lvlib`/`.lvproj`/`.llb`）× 内容小写」零命中，
同时把 `名字.vi` 也算命中（有的 typedef 会被同名的 VI 语境带上）。结果 **22 个零引用 / 127 KB**，
集中在三处：`测试操作\支持文件\All Signal\UsrDefCtr_*`（7 个）、`CTL(Program)`（6 个）、`协议操作\CTL`（4 个）。

归档后上位机 **645 健康 / 0 断开**、下位机回到 65/16 —— 与基线一致，说明这 22 个确实是孤儿。
（`Bool[01].ctl` / `Bool[02].ctl` 各 14 KB，名字带方括号，扫描用的是字面字节，不受正则影响。）

---

## 4. `.llb` 死成员：整条 "(The)" 产品分支

`上位机程序\系统支持.llb` 共 46 个成员、1.9 MB，其中 7 个成员在工程里**没有任何外部引用**，
且彼此只被自己这一族调用（数据见 `data/llb_members.csv`）：

| 死成员 | 大小 | 外部引用 | 内部调用者 |
|---|---|---|---|
| `Lv2g TestResource(The).vi` | 119.9 KB | 0 | `Action Data(The)` / `Fun Global(The)` |
| `Action Data(The).vi` | 48.5 KB | 0 | 无（本族入口） |
| `Action Database(THE).vi` | 39.6 KB | 0 | `Board Type Sifted(THE)` / `Lv2g TestResource(The)` |
| `Fun Global(The).vi` | 34.1 KB | 0 | `Action Data(The)` |
| `Lv2g Board Resource(THE).vi` | 33.9 KB | 0 | `Fun Global(The)` / `Obtain Signal Index(The)` |
| `Board Type Sifted(THE).vi` | 29.3 KB | 0 | `Lv2g Board Resource(THE)` |
| `Obtain Signal Index(The).vi` | 22.9 KB | 0 | `Lv2g TestResource(The)` |
| **合计** | **328.3 KB** | | |

裸名扫描的补充证据：这 7 个名字在**整个工程里只出现在 `系统支持.llb` 这一个文件内**，
也就是说除了 llb 内部的互相链接，没有任何外部文件能按名打开它们（动态加载也做不到）。

> 也就是说：4 型号变体（Acq / APSC / Dev / **The**）里，`The` 这一整套是**孤儿分支**。
> 这是本轮唯一找到的「成体系的封装冗余」，其余 3 个变体都在役。

### 4.1 为什么脚本删不掉它们（本轮实测，不是猜测）

| 尝试 | 结果 |
|---|---|
| VI Scripting 删除 llb 成员 | **没有这个 API**（VI Server 无 llb 对象模型） |
| `GetVIReference('系统支持.llb\Action Data States.vi')` | `0x7 文件未找到` |
| `GetVIReference('系统支持.llb/Action Data States.vi')` | 同上 |
| `SaveInstrument(成员, '新.llb\成员.vi')`（想「重建 llb」） | 同样卡在 GetVIReference，新 llb 未生成 |

所以 **`2018 + Scripting` 组合下「重建 llb」这条路本轮被封**。R47 里说的「改 Call 节点 target 没有可靠写法」
之外，现在多一条：**llb 成员本身连打开都做不到**。

### 4.2 给人的操作（5 步，约 1 分钟）

1. LabVIEW → `Tools ▸ LLB Manager`，打开 `上位机程序\系统支持.llb`；
2. 多选上面 7 个成员（`Action Data(The)`、`Action Database(THE)`、`Board Type Sifted(THE)`、
   `Fun Global(The)`、`Lv2g Board Resource(THE)`、`Lv2g TestResource(The)`、`Obtain Signal Index(The)`）；
3. `Delete`（LLB Manager 是**立即写盘**，先做第 4 步备份）；
4. 备份：把整个 `系统支持.llb` 复制到 `_精简归档_20261213\batch9_llb\`（含 sha256）；
5. 验收：

```powershell
& $PY scripts\verify_project.py --proj $PROJ --subdir 上位机程序
# 期望：健康 666 / 断开 0 / 读不到 0
& $PY scripts\llb_audit.py --extracted <重新导出的成员目录>
# 期望：成员 39，死成员 0
```

> 风险与回滚：如果将来要上「The」型号，把备份的 llb 还原回去即可（llb 是单一文件，回滚成本一次复制）。
> 在还原之前，**任何引用 `(The)` 成员的旧版本程序都会断链**——但当前工程里一处引用都没有。

---

## 5. 阶段 2 其余靶子：为什么不自动改（量化）

| 靶子 | 规模 | 为什么本轮不动 |
|---|---|---|
| 4 型号变体合并（Acq/APSC/Dev/The → 1 个 + 型号枚举） | 7 族 × 4 份 = 28 个成员 / 1.33 MB，外部引用文件 58 个 | 合并 = 改 connector pane + 改 58 处外部 Call target。**这是改功能语义**（型号从「编译期选 VI」变成「运行期传参」），违反「保留功能」；且改 Call target 无可靠脚本写法 |
| 上下位机同名副本 | **49 对**，RT 侧 963 KB | 两个目标是独立编译单元（上位机 exe / RT rtexe），删掉 RT 那份会直接断 RT 构建 |
| 编号流水线 `01_…15_` + `TMDS 01_…07_` | **23 个 / 2.09 MB** | 中间层靠 case 结构 + 名字装配衔接，摊平要重接 TDMS 通道与队列句柄，属于重写而非精简 |
| XControl | 17 个 / 369 个成员 VI | 本轮实测：**17 个全部有外部引用，0 个可删**（R47 的「容器成员必须整体豁免」得到实测确认） |
| 空目录 / 悬空工程条目 | 0 | R47 已清空目录；`.lvproj` 是 `NI.DISK` 自动展开，不会悬空 |

**结论：能机械做的「删」已经到不动点；剩下每一项都必须改框图，而改框图在 2018 上没有安全路径（见 §5）。**

---

## 6. AIXML 路线在 2018 工程上不可用（关键否决证据）

R47 建议的下一步是「用 AIXML 重新生成调用者框图，把被调 VI 的 body 摊平进去」。本轮把这条路彻底否掉：

1. **AIXML 产物回不到 2018**（R42 实测）：composer 写的是 2020+ 格式，2018 打开报
   `0x465 文件版本比当前 LabVIEW 版本新`。
2. **本工程必须留在 2018**：上位机是 32-bit 2018 exe，下位机是 2018 RT 目标（`rtexe`），
   升到 2026 会同时废掉两边的运行/编译环境。
3. **现场事故已经发生过一次**：`上位机程序\通用模块\01_系统支持\配置全局\Glo_配置缓存.vi`
   被更早的会话用 LV2026 存过，2018 至今打不开（`0x465`）。本轮确认它同时是**零引用**，
   已归档到 `batch6_lv2026污染`——工程里那个「读不到 1 个」的体检项就此清零。

所以「AIXML 摊平」只能在 2026 上做，而 2026 产物 2018 打不开 ⇒ **对 2018 工程不可用**。
这条要写死，避免下一轮再走一遍。

---

## 7. 体积构成（诚实记录，本轮不动）

73.92 MB 里 VI 只占 19.11 MB，`.ctl` 0.73 MB，`.llb` 4.12 MB。剩下的大头：

| 类型 | 体积 | 判断 |
|---|---|---|
| `.mdb` × 2 | 12.27 MB | 运行时 Access 配置库，**在用** |
| `.rar` × 1 | 10.98 MB | 工程内的压缩包，来源不明，**不动** |
| `.exe` × 2 | 9.33 MB | 已编译交付物，**不动** |
| `.doc` × 2 | 6.97 MB | 文档，**不动** |
| `.rtexe` × 2 | 3.72 MB | RT 构建产物，**不动** |
| `.ncb` / `.aps` / `.svn-base`×69 | 1.83 MB | VS/SVN 残留，删了不影响功能，但**不属于「精简代码」**，留给用户决定 |

> 「精简」这件事在代码侧的天花板：VI 19.11 MB 已经退掉 88 个，剩下的删除项都要求改框图。

---

## 8. 新增铁律

- **R48-1（前缀陷阱）**：`A.vi`、`A B.vi`、`A.ctl` 共存时，只搜 `A.vi` 会误判「A.vi 在用」。
  必须做「裸名 + 后续 8 字节」判定，全部出现位置都不是 `.vi` 才可判死。
- **R48-2（`.lvproj` 不是证据）**：`NI.DISK=true` 的磁盘文件夹条目既不能当引用证据，
  也不会因为归档而悬空。别在 `.lvproj` 上做无用功。
- **R48-3（llb 要拆开看）**：llb 内所有成员同居一个二进制文件，文件级扫描无法定位「谁调谁」；
  必须先导出成独立 `.vi` 再建图，且要同时覆盖 `.vi` 调用与 `.ctl` typedef 依赖。
- **R48-4（2018 禁用 AIXML 生成）**：AIXML 产物是 2020+ 格式，2018 报 `0x465`。
  2018 工程上不许用 AIXML 生成/改写 VI；`Glo_配置缓存.vi` 就是现场事故。
- **R48-5（llb 成员不可脚本化）**：2018 上 `GetVIReference` 打不开 llb 成员（`0x7`），
  因此「把成员另存进新 llb 来重建」这条路也走不通。llb 删成员只能在 LLB Manager 里人手做。
- **R48-6（同侧基线）**：RT 侧 16 个断开是「没装 DAQmx」的基线；把 16 当回归会白干一轮。

---

## 9. 复现

```powershell
$PY   = "C:\Program Files (x86)\vis-env-32bit\python.exe"
$PROJ = "c:\Users\heiyashi\Desktop\161\产品测控软件\产品测控软件 - 副本"
$ARC  = "c:\Users\heiyashi\Desktop\161\产品测控软件\_精简归档_20261213"

# 1) 零引用 → 不动点（反复跑到 0 个为止）
& $PY scripts\find_unreferenced.py --proj $PROJ

# 2) 裸名 + 后续字节二次确认（对第 1 步的每个候选）
& $PY scripts\llb_audit.py --llb 上位机程序\系统支持.llb --extracted <导出目录>
#    （裸名确认本轮用的是临时脚本；口径见 §2.1，可按 8 字节上下文肉眼判读）

# 3) 归档（--force 仅在已完成 §2.1 判定后使用）
& $PY scripts\archive_dead.py --plan <plan.csv> --proj $PROJ --archive "$ARC\batchN" --cats A2_死代码候选 --force

# 4) 双侧体检
& $PY scripts\verify_project.py --proj $PROJ --subdir 上位机程序   # 期望 666/0/0
& $PY scripts\verify_project.py --proj $PROJ --subdir 下位机程序   # 期望 66/16/0（DAQmx 基线）
```

回滚：`python scripts\restore.py --proj $PROJ --manifest $ARC\batch7_级联\manifest.csv`

---

## 10. 产物

- `scripts/llb_audit.py`：llb 成员体检（外部引用 + 内部依赖 + 可达性）
- `data/llb_members.csv`：46 个成员的外部引用数、内部调用者/依赖、判定
- `data/unreferenced.csv`：**114 行**（见 §11：豁免规则修正后暴露的候选，本轮**故意不删**）
- 归档：`batch6_lv2026污染`(1)、`batch7_级联`(16)、`batch8_同名副本`(2)、`batch9_零引用typedef`(22)（各带 `manifest.csv` + sha256）

---

## 11. 追加发现：`find_unreferenced.py` 的豁免规则掩盖了 114 个候选（2.45 MB，本轮不删）

### 11.1 缺陷

R47 的第一条容器豁免是「沿**祖先目录**找 `.xctl`，命中就豁免整个 VI」。实际写法是

```python
for i in range(1, len(parts)):
    if any(e.endswith('.xctl') for e in os.listdir(祖先目录)):
        protected.add(stem); break
```

`上位机程序\测试操作\支持文件\` 这一层恰好放着一个 `复合数值显示.xctl`，于是**它下面的全部 200 多个 VI 都被豁免了**——
这就是「零引用收敛到 0」这个漂亮数字的真相：不是没有候选，而是被规则挡住了。

修正后（只按「VI 自己所在目录里的 .xctl」且主名有前缀关系才豁免）重跑：

```text
工程内 .vi 640，待查主名 589，保护 47（原 382），命中 469
无引用 VI 114 个，合计 2.5 MB
```

分布：

| 目录 | 个数 | 体积 |
|---|---|---|
| `测试操作\支持文件\协议操作` | 37 | 789.7 KB |
| `测试操作\支持文件\子面板(Program)\支持文件` | 23 | 334.0 KB |
| `测试操作\支持文件\General(Mode)`（上下位机各一份） | 17 | 385.7 KB |
| `CSV文件生成器(APSC)` | 4 | 164.1 KB |
| `分系统实验(Program)` | 4 | 119.8 KB |
| `Log File` | 3 | 96.8 KB |
| 其余 15 个目录 | 26 | ≈ 590 KB |

### 11.2 为什么这一批**不删**

它们的字节证据和已删的 19 个一样（四种编码 × 全文件类型零命中），但多了一条反证线索：

`上位机程序\测试操作\产品参数曲线.vi` 的字节里有一条指向 **`Action Log File.vi`** 的链接
（`Action Log File` + `.vi` + 链接标签 `pth`），而当前工程里**没有任何文件叫 `Action Log File.vi`**，
只有 4 个 `Action Log File ( xxx ).vi` 变体。可是这个 VI 的 `Exec.State` 体检是 **1（健康）**。

也就是说：本工程里存在**名字对不上、但 LabVIEW 仍能把它重链到某个变体**的情况。
在这种语义下，「字节里没有这个名字」就不再等于「运行时不会被调用」。
加上这 114 个里成组出现 4 变体（`Generate CSV File(AI/AO/DI/DO)`、`Action Log File (...)`、`Sys Msg VIs` 与 `Sys Msg VIs(Mode)`），
与 llb 里 4 型号变体的模式一致，**误删的代价是某个型号/模式的功能静默消失**，而加载体检抓不到（它本来就不是静态链接）。

所以本轮把结论停在「候选」：`data/unreferenced.csv` 保留 114 行，不做归档。

### 11.3 收尾办法（给人，或给下一轮）

1. 在**真机**上把软件按每种型号 / 每种模式各跑一遍主要功能；
2. 跑的同时用 VI Server 取 `Application.Open VIs`（或 `Exec.State` 轮询）记录「实际被载入的 VI 集合」；
3. 与这 114 个做差集，差集里剩下的才是真死代码；
4. 删除仍按 `batch` 归档 + 双侧体检。

> 这一步必须有人参与，因为判据是「运行时到底加载了谁」，不是「字节里有没有名字」。

### 11.4 铁律补充

- **R48-7**：容器豁免只能按「VI 自己所在目录」判定，**不能沿祖先目录**；一个 `.xctl` 放在公共目录会把整棵子树豁免掉。
- **R48-8**：字节零引用 ≢ 运行时不用。本工程存在「链接名与文件名对不上、LabVIEW 模糊重链」的现象（`Action Log File.vi` → 4 个变体之一），
  且该调用方体检健康。凡成组变体（4 型号 / 4 信号类型 / (Mode) 双份），删除前必须补运行时证据。
