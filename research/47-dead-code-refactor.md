# Round 47：真实工程「保留功能、精简代码」——死代码的判决链与 69 个 VI 的退场

> 对象：`产品测控软件 - 副本`（LabVIEW 2018 32-bit，上位机 + PXI RT 双目标，原 728 个 `.vi` + 6 个 `.llb`）
> 目标：**保留功能、精简代码、减少封装**。本轮只做「删」——且只用能复现的证据删。
> 结果：**659 个 `.vi`（−69，−9.5%），上位机 674 个 VI 加载体检 0 断开**；排除 3 个空目录。

---

## 1. 为什么不能靠调用图判死

导出的 `02_调用关系.csv` 有 1454 条调用点，但其中 **930 条没有路径、104 个被调名在工程里找不到对应文件**——它们指向 `系统支持.llb`、`GENser.llb`、`AEC429D6.lvlib` 和 `vi.lib`。按名字贪心匹配后：

| 判据 | 结论 | 可信度 |
|---|---|---|
| 0 入度（名字边 + 路径边） | 430 / 728 个 VI | ❌ 明显偏高，工程不可能 59% 是死代码 |
| 从事件驱动顶层做可达性 BFS | 452 个不可达 | ❌ 同上，llb 成员调进来的边全丢了 |
| AIXML 里的 `<Call target=...>` 重建 | 648 / 836 个 0 入度 | ❌ AIXML 对工程 VI 的 target 大量是 `?` |

更致命的是：这个工程**真的按名字动态加载 VI**。`系统校准(APSC).vi` 里就是

```text
Build Path(name or relative path ← 常量"功能选择.vi", base path ← Strip Path)
  → Open VI Reference → Property Node(Execution.State) → Invoke(Run VI)
```

全工程扫出的「按名加载目标」一共 15 个（`功能选择.vi`、`MainUI.vi`、`登录.vi`、`用户管理.vi`、`产品参数监控.vi`、`产品参数曲线.vi`、`电子控制器协议版本选择.vi`、`采集控制.vi`、`关于.vi`、`编辑波形参数.vi`、`all signal debug.vi`、`diagram(mode).vi`、`自检`、`用户管理登录/用户管理` 等）。
所以「静态图说没人调」≠「真的没人用」。

**结论：调用图只能用来提出嫌疑人，不能定罪。**

## 2. 定罪链：三层证据，逐层收紧

### 第一层：字节级引用扫描（`scripts/archive_dead.py`）

LabVIEW 一定会把目标 VI 的名字写进某个文件里——子 VI 链接路径、按名加载的字符串常量、`.lvproj` 条目、`.lvlib` 成员表、`.llb` 的名字表。于是判据是：

> 在**其余所有**工程文件（`.vi/.ctl/.lvproj/.lvlib/.xctl/.lvclass/.llb/.lvz/.rtm/.mnu/.ini`）的原始字节里，该 VI 的主名一次都不出现 ⇒ 没有任何东西能指向它。

四个编码都要试：`gbk` / `utf-8` / `latin-1` / `utf-16-le`（中文名在 2018 里是 GBK，`.lvproj` 是 UTF-8，`.lvlib` 名字表里有 UTF-16 片段）。匹配前把文件内容整体 `.lower()`——**GBK 双字节的高位字节不受 ASCII 小写化影响**，所以这一步安全。

### 第二层：全工程「谁都不引用」定点扫描（`scripts/find_unreferenced.py`）

第一层是逐候选检查；这一层反过来做：拿工程里**所有** `.vi` 的主名，去所有文件里做多模式匹配，一次算出「没有任何文件提到它」的集合。匹配模式是 `主名.vi`（带扩展名），避免 `main`、`login` 这种短词满屏误命中。

排除项（永远保留，不进候选）：

| 类别 | 数量 | 原因 |
|---|---|---|
| 事件驱动 VI | 42 | 顶层，天然 0 入度 |
| 打开即运行 VI | 见 `01_VI清单.csv` 列 | 会被用户直接运行 |
| XControl / `.lvclass` / `.lvlib` 成员 | 382 | 调用者是容器运行时，静态图上必然 0 入度 |
| 工程入口 | 3 | `MainVI.vi` / `系统初始化.vi` / `Start up VI.vi` |

### 第三层：LabVIEW 加载体检（`scripts/verify_project.py`）

逐个 `GetVIReference` + 读 `VI.Exec.State`：**健康且未运行 = 1，断开 = 0**（Round 23 实测口径）。
这是唯一能兜住「删多了」的关口——缺子 VI 会让调用者断开，而断开会在这里露出来。

## 3. 执行结果

| 批次 | 内容 | 归档数 | 体积 |
|---|---|---|---|
| `batch1_备份目录` | `协议控制\系统支持\Access_备份_20261212`（上一轮工作留下的手工备份，名字与在役副本重名，走 `--force`） | 6 | 129 KB |
| `batch2_host` | 上位机死代码 54 个（`422Receive(全)000`、`07_ReadData`、`09_APSC_Send_4B`、`采集控制\tcp*`、`LabSQL\Command` 大半、`板卡自检\支持子VI` 部分…） | 54 | 1.7 MB |
| `batch4_级联` | 第一轮删完后**新变成**无引用的 8 个（`网络控制` 死后，`网络协议解析.vi`(213 KB) 跟着没人调） | 8 | 0.3 MB |
| `batch5_级联` | 再一轮 1 个 | 1 | 0.02 MB |
| **合计** | | **69** | **≈2.1 MB** |

收敛过程：`728 → 659`，第 3 轮只剩 1 个，第 4 轮 0 个（不动点）。

同时删掉 3 个被搬空的目录：`协议控制\协议接收\支持文件`、`采集控制\调试程序`、`系统支持\Access_备份_20261212`。

### 加载体检（决定性证据）

```text
上位机程序：674 健康 / 0 断开 / 1 读不到
  └ 读不到 = 通用模块\01_系统支持\配置全局\Glo_配置缓存.vi
     "文件版本比当前LabVIEW版本新"（0x465）——这是更早一轮用 LV2026 保存留下的，与本次删改无关
下位机程序：22 断开 —— 全部 DAQmx/RT 相关，基线本来就是 18 断开（本机没装 DAQmx/RT 驱动）
```

**下位机一个字节都没动**：RT 目标在本机天然断开，`Exec.State` 无法区分「我删坏了」和「本来就没有 DAQmx」，所以这一侧不满足第三层证据，整侧退出本轮范围。

## 4. 两次翻车与修正（本轮最值钱的部分）

### 4.1 短名被阈值吃掉

第一版扫描有个 `len(pattern) >= 6` 的防噪阈值。`429GV.vi` 的主名是 `429gv`，**5 字节，被过滤掉了**，于是被判「无人引用」搬走。结果：

```text
429 DataHander.vi / 429 ParseASCII.vi / 429_88_Main.vi  → 断开
```

而 `429 DataHander.vi` 的字节里明明有 `429GV`（GBK）。
→ **阈值改成 3 字节**；还原全部候选重做。误命中只是「少删」，漏命中是「删坏」，这笔账不能省。

### 4.2 大小写敏感

更早的一版把候选主名 `.lower()` 后直接去搜原始字节，于是 `Login_Check.vi` 搜 `login_check` 搜不到 `Login_Check`（文件名大小写混排是常态）。
→ 改成**把文件内容整体小写后再搜小写模式**，一次解决。修完这一条，109 个 A2 候选里"仍被引用"的数量从 2 涨到 59——**其中 57 个是真的有引用，之前都差点被误删**。

### 4.3 下位机的伪基线

RT 侧第一次体检报 22 断开，看起来像是我删坏的。做法是**先全量还原，再测同一子树拿基线**：

```text
基线 18 断开 → 删后 16 断开（新增 0）
```

那 2 个差值是我搬走的 VI 自己本来就断。**任何"删后体检"都必须有"删前基线"，否则数字会骗人。**

## 5. 回滚

所有动作都是「移动」不是删除，`manifest.csv` 记了 `批次/原相对路径/归档相对路径/类别/理由/sha256/大小KB`：

```powershell
# 看某批搬了什么
python scripts/restore.py --proj "<工程根>" `
  --manifest "<归档根>\batch2_host\manifest.csv" --list

# 整批搬回去
python scripts/restore.py --proj "<工程根>" `
  --manifest "<归档根>\batch2_host\manifest.csv"
```

归档根在工程树**之外**（`<工程父目录>\_精简归档_20261213\`），避免 LabVIEW「查找缺失文件」把归档件自动找回来。

## 6. 还没动的「封装」（下一轮的靶子，都需要更强的验证手段）

| 现状 | 规模 | 为什么这轮不动 |
|---|---|---|
| `系统支持.llb` 里 `Action Data / Action Database / Fun Global / Lv2g TestResource / Board Type Sifted / Obtain Signal Index` 各有 **Acq / APSC / Dev / The 四份** | 46 个 llb 成员，1.9 MB | 四份是四个产品型号的分支，调用方按型号名硬链接；合并需要改所有调用点的 Call 节点引用，Scripting 改 Call 的 target 没有可靠写法 |
| 上位机 / 下位机各存一份同名通用 VI（`Str To DBL`、`Cache2D`、`Action Config Ini`…共 60 对） | 60 对 | 两个目标是独立编译单元，删掉 RT 那份会断 RT 构建 |
| XControl 成员 VI | 369 个 | 容器运行时调用，静态工具看不见，只能靠 LabVIEW 打开 `.xctl` 验证 |
| 编号流水线 `01_…09_`（`01_ReceiveDataSolve → 02_SaveData → … → 09_APSC_Send_4B`） | 9 个 | 中间靠 case + 名字装配，删中间层要重接 TDMS 通道 |

**建议的下一轮做法**：对「薄封装内联」不要用 Scripting 改框图（Round 44/46 已证明改连线可以、但删结构在事件驱动顶层会 1055），而是
① 先在副本上用 `archive_dead.py --cats B1_薄封装可内联` 确认它只有 1 个调用者；
② 用 AIXML 重新生成调用者的框图（Round 42 的路子），把被调 VI 的 body 摊平进去；
③ 生成后跑第三层体检 + 与原件做「同输入同输出」对拍。

## 7. 本轮铁律

- **R47-1**：调用图只能提嫌疑人。定罪必须有「字节级零引用」+「LabVIEW 加载 0 断开」两层，缺一层就不删。
- **R47-2**：字节扫描的短名阈值不得高于 3 字节；`429GV.vi` 就是被 6 字节阈值放走的。
- **R47-3**：名字匹配必须「文件内容小写 + 小写模式」，不能只把模式小写。
- **R47-4**：目标侧如果不能建立「删前基线」（RT 缺驱动），整侧退出，不要用「感觉没事」代替证据。
- **R47-5**：删除一律是移动到工程树之外的归档 + `manifest.csv`（含 sha256），先能回滚再动手。
- **R47-6**：XControl / `.lvclass` / `.lvlib` 成员在静态图上永远是 0 入度，必须按路径容器判定并整体豁免。

## 8. 复现

```powershell
$PY = "C:\Program Files (x86)\vis-env-32bit\python.exe"
$PROJ = "<工程根>"; $DATA = "<原工程还原_数据>"; $ARC = "<归档根>"

# 1) 出候选（调用图 + 动态按名加载 + 容器豁免）
& $PY scripts/plan_refactor.py --proj $PROJ --data $DATA

# 2) 全工程「谁都不引用」
& $PY scripts/find_unreferenced.py --proj $PROJ --data $DATA

# 3) 体检后归档（--dry-run 先看，--only-prefix 限定目标侧）
& $PY scripts/archive_dead.py --plan data/refactor_candidates.csv --proj $PROJ `
     --archive "$ARC\batch_x" --cats A2_死代码候选 --only-prefix 上位机程序 --dry-run

# 4) 加载体检（先测基线，再测删后）
& $PY scripts/verify_project.py --proj $PROJ --subdir 上位机程序
```
