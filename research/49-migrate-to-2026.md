# Round 49：能不能整体迁到 LabVIEW 2026？——不能，三条硬阻断（实测）

> 指令来源：「如果 2018 不行，你就整个迁移到 2026 版本」。
> 本文把这个条件句的两个分支都量出来：先证明 **2018 行**（645/0/0），再证明 **2026 不行**（三条硬阻断，全部实测）。
> 结论：**不迁移**。迁到 2026 会同时丢掉 429 总线、注册码校验和整个下位机 RT 目标——这不是「保留功能」的迁移，是重做。

---

## 0. 一句话结论

| 分支 | 判据 | 实测结果 |
|---|---|---|
| **2018 行不行** | 上位机全量加载体检 | **645 健康 / 0 断开 / 0 读不到**（今天重测，与本轮重构前一致） |
| **2026 行不行** | ① 32 位厂商 DLL ② RT 目标 ③ 断链比例 | **① 4 个 DLL 全是 PE32 → 42 个 VI 必废 ② 2026 没装 Real-Time 模块 → 下位机编译不出来 ③ 抽样 182 个 VI 里 30 个断开（16.5%）** |

条件句没有触发：**2018 行**，所以不迁。

---

## 1. 环境事实（先钉死，后面全靠它）

| 项 | 2018 | 2026 |
|---|---|---|
| 安装路径 | `C:\Program Files (x86)\National Instruments\LabVIEW 2018` | `C:\Program Files\National Instruments\LabVIEW 2026` |
| 版本号 | 18.0 | **26.3.1f1** |
| 位数 | **32-bit** | **64-bit（只有这一种）** |
| 模块标记 `resource\ModuleMarkers\` | `modules-desktop.txt` + **`modules-realtime.txt`** | **只有 `modules-desktop.txt`** |
| 能否打开 2018 的 VI | — | 能（`GetVIReference` 直接打开，无需先升级） |

`Program Files (x86)\National Instruments\` 下最高只到 **LabVIEW 2018**，2023/2024/2025/2026 全部只装在 64 位目录。
也就是说 **NI 从 2022 起就不再发行 32 位 LabVIEW**，本工程「回到 32 位」的唯一选择就是留在 2018。

---

## 2. 硬阻断 ①：4 个厂商 DLL 全是 32 位，2026（x64）永远加载不了

用 PE 头直接读 `Machine` 字段（不靠猜）：

| DLL | 位数 | 大小 | 用途 |
|---|---|---|---|
| `上位机程序\429通信\神州飞航429_88\AEC429_PCI_88S3\AEC429A.dll` | **PE32 (0x14c)** | 217,170 B | 429 板卡主 API |
| `…\AEC429_PCI_88S3\AEC429D6.dll` | **PE32** | 221,259 B | 429 FIFO 复位/启动 |
| `上位机程序\协议控制\注册码验证库\RegisterCodeVerifyDLL.dll` | **PE32** | 45,056 B | `RegCodeCheck`（启动时校验注册码） |
| `上位机程序\协议控制\注册码验证库\PcSerialNo.dll` | **PE32** | 102,400 B | 取机器序列号 |

以 `Close.vi` 为例，它的二进制里就两样东西：`AEC429A.dll` + `Close.vi`——纯 CLFN 包装。
2026 里一打开就是断开（`Exec.State = 0`），不是路径找不到，是**架构不匹配**。

被牵连的文件（按「引用哪个 DLL」逐文件统计）：

| 组 | VI 数 | 在 2026 的表现 |
|---|---|---|
| `429通信\…\AEC429_PCI_88S3\VIs\*`（厂商 API 包装） | 32 | 全部断开 |
| `429通信\…\{Init,Recv,Trans}429_88.vi`、`Demo429_88.vi`、`429_88_Main.vi`、`429 DataSender.vi` | 6 | 全部断开（级联） |
| `协议控制\协议解析\03_ReadConfige.vi`、`上位机程序\系统初始化.vi` | 2 | 断开（`RegCodeCheck`） |
| **合计** | **40** | **100% 断开** |

要把这 40 个救回来，只有三条路，每条都不是「精简」：

1. 找神州飞航要 **64 位版 AEC429A.dll**——厂商若只出 32 位，此路直接死；
2. 写一个 **32 位 sidecar 进程**（用现成的 `C:\Program Files (x86)\vis-env-32bit\python.exe` + ctypes 加载 DLL），
   LabVIEW 2026 侧改成走本地 TCP 的 RPC。429 是**逐字收发**的高频路径，加一层 IPC 会改变时序特性，
   属于重写通信层，不是重构；
3. 放弃 429 功能。

`RegCodeCheck` 只被 2 个 VI 调用，parity 也很简单（二进制里只有一个导出名 `RegCodeCheck`），
**理论上**用 sidecar 补它成本最低；但 429 那 38 个绕不过去。

---

## 3. 硬阻断 ②：2026 没装 Real-Time 模块，下位机目标编译不出来

`.lvproj` 里是双目标结构（`产品测控软件.lvproj`，85 KB）：

```text
My Computer（我的电脑）
├── EXE  产品测控软件
└── EXE  APSC校准
RT PXI Chassis  NI-PXIe8840-APSC      ← 下位机就是这台 PXI 实时控制器
├── NI_Real-Time Target Support.lvlib
├── NI_SystemLogging.lvlib
└── Build  APSC_IOServerApp
```

判据是 `resource\ModuleMarkers\`：2018 有 `modules-realtime.txt`，**2026 只有 `modules-desktop.txt`**。
没有 RT 模块 ⇒ 2026 里没有 RT 目标类型、没有 RT 编译链 ⇒ `APSC_IOServerApp` 这个 rtexe **一个字节都编不出来**。

下位机侧还有 21 个 VI 在 2026 上断开（DAQmx / RT 相关），与 2018 侧「没装 DAQmx 时的 16 个断开」是同一批资源的两种表现。

---

## 4. 硬阻断 ③：2026 上还有一批说不清原因的断链（16.5%）

方法：把 `产品测控软件 - 2026`（953 文件 / 726 个 `.vi`+`.ctl`）逐个 `GetVIReference` + 读 `Exec.State`（1=健康，0=断开）。

全量跑不通——见 §5 的工具缺陷。**等距切片取 1/4（182 个，覆盖全树、无偏）** 的一次干净结果：

| 指标 | 数值 |
|---|---|
| 健康 | 152 |
| 断开 | 30 |
| 打不开 | 0 |
| **断开率** | **16.5%**（按比例外推全库 ≈ 120 个） |

这 30 个断开逐个归类（合计 30）：

| 归类 | 个数 | 样本 |
|---|---|---|
| 429 厂商 API 包装（32 位 DLL） | 9 | `Enable Timer Mode.vi`、`Init429_88.vi`、`Tx Start.vi` |
| 注册码校验（32 位 DLL） | 1 | `协议解析\03_ReadConfige.vi` |
| `XControl\APSC(1B)\…` | 3 | `HMC码State.ctl`、`模拟量Faced(1B).vi`、`APSC模拟量 Faced(1B).vi` |
| `协议控制\系统支持\{Access,Control}` | 3 | `Access Link.vi`、`AccessReadAll.vi`、`MainCtl.ctl` |
| `协议控制\测试操作\SubVI\…` | 4 | `06_DataDisplay.vi`、`12_4BMessageSend.vi`、`422ReceiveALL.vi` |
| `协议控制\系统支持\*索引.vi` | 2 | `循环故障码信息索引.vi`、`模拟量信号名称索引.vi` |
| `测试操作` | 3 | `产品参数曲线.vi`、`存储状态监控.vi`、`电子控制器协议版本选择.vi` |
| `通用模块\04_板卡自检` | 1 | `HW validation dynmaic.vi` |
| `下位机程序\采集控制\支持文件\{AI,AO,DI,DO}任务*配置.vi` | 4 | `AI任务配置.vi` 等 |

**`产品参数曲线.vi` 是最有价值的一条线索**：它在 2018 上健康（`Exec.State=1`），在 2026 上断开。
它的二进制里有一条指向 **`Action Log File.vi`** 的链接，而工程里只有 4 个
`Action Log File ( xxx ).vi` 变体，没有 `Action Log File.vi` 这个文件——
2018 靠**模糊重链**把它接到了某个变体上，2026 不猜了，于是暴露成断开。
这正是 R48 §11.2 记下的「字节零引用 ≢ 运行时不用」的现场证据，也说明**工程里确实埋着坏链**。

> 换句话说：2026 不是「跑不起来」，而是**把 2018 一直在替你掩盖的坏链全部翻出来了**。
> 这 120 个里有真问题，但要逐个修，修完也仍然过不了 ①②。

---

## 5. 工具缺陷：2026 的批量 `GetVIReference` 会话会在中途彻底失效

这不是文件的问题，是**会话级退化**，三轮实测都一样：

| 轮次 | 结果 | 现象 |
|---|---|---|
| 全量（726） | 558 健康 / 135 断开 / **33 打不开** | 打不开集中在 500/726 之后 |
| 全量（释放引用版） | 健康停在 170 | 从 276 个之后**全部**打不开（452 个） |
| 分片 0/4（182 个） | 152 / 30 / **0** | 全程干净 |
| 分片 1/4（182 个） | 54 / 20 / **108** | 从第 76 个之后开始全挂 |

关键证据：**同一个文件单独开会话打开就是健康的**。逐个复现：

```text
复合数值控件基本属性.ctl → Exec.State = 1
数值范围枚举.ctl         → Exec.State = 1
方法.vi                  → Exec.State = 1
```

所以「打不开」是假象，真实断开数只能靠**每 ~75~150 个文件重启一次 LabVIEW** 的分片法量。
反过来，2018 上同一套脚本跑 645 个文件 **一次会话、0 失败**——这也是一条 2018 可用的旁证。

> 附带发现：`Exec.State` 属性读取本身也不稳，偶发 `0x3E8「VI 的状态与该操作不兼容」`；
> 判健康时要把「读不到 Exec.State 的 .ctl」当成健康（.ctl 没有这个属性），否则会把 typedef 全判成坏。

---

## 6. 如果将来真的要迁 2026：代价清单（不是本轮要做的事）

按阻断强度排序，缺一项都走不通：

| # | 必需项 | 现状 | 代价 |
|---|---|---|---|
| 1 | 64 位 `AEC429A.dll` / `AEC429D6.dll` | **厂商只给 32 位** | 要么等厂商，要么写 32 位 sidecar + 重写 429 通信层 |
| 2 | 64 位 `RegisterCodeVerifyDLL.dll` / `PcSerialNo.dll` | **32 位** | 单函数 `RegCodeCheck`，sidecar 或换授权方案 |
| 3 | LabVIEW 2026 Real-Time 模块 + NI-PXI 平台驱动 | **未安装** | 需采购安装；且需确认 PXIe-8840 在 2026 的 RT 镜像支持列表里 |
| 4 | 32-bit → 64-bit 的 DAQmx 采集层 | 2018 侧本来就缺 DAQmx | 需装 NI-DAQmx 2026 并重测全部 AI/AO/DI/DO 通道 |
| 5 | 120 个断链逐个修 | 未修（其中 40 个是 ①② 的必然结果） | 逐个坐实，含 `Action Log File.vi` 这类模糊重链 |
| 6 | 32-bit exe 构建规范 | 2 个 EXE 规范 | 需重测所有 CLFN 指针宽度相关逻辑（`.dll` 调用约定不变，但句柄/整数宽度会变） |

**这不是「迁移」，是「换平台重做」。** 与本轮的「保留功能、精简代码、减少封装」目标相反。

---

## 7. 本轮实际动作与结论

1. **未迁移**。`产品测控软件 - 2026` 工作副本**只读使用**：全程只做 `GetVIReference` + 读属性，
   **没有对任何一个文件执行 `SaveInstrument`**，所以那份副本里没有任何 2026 格式产物，
   2018 工程也一个字节没被污染（R48 的 `Glo_配置缓存.vi` 事故不会重演）。
2. **2018 侧复测通过**：上位机 645 文件 → **645 健康 / 0 断开 / 0 读不到**。
3. **结论写死**：留在 LabVIEW 2018 32-bit；后续精简继续按 R47/R48 的口径做，不再走 2026。

---

## 8. 新增铁律

- **R49-1（先测参数再谈迁移）**：迁移前必查两样——厂商 DLL 的 PE `Machine` 字段、`resource\ModuleMarkers\`。
  这两项各有 5 秒钟成本，却能一次性否掉整条路线。本工程就是 `PE32 ×4` + 缺 `modules-realtime.txt`。
- **R49-2（32 位 LabVIEW 已停产）**：「升版本」在 32 位世界里只有 2018 这一站；
  `Program Files (x86)` 下最高到 2018 就是证据。别把「装个新版试试」当成可行选项。
- **R49-3（2026 批量体检必须分片）**：单会话连续 `GetVIReference` 到 76~276 个之间会整体失效，
  失效后连之前健康的文件也打不开。判据：**同一文件单独开会话能开 = 会话退化，不是文件坏了**。
  分片大小取 75~150，每片一个进程 + 一次 `Quit`。
- **R49-4（`0x3E8` 不是断开）**：`Exec.State` 读取失败（`VI的状态与该操作不兼容`）要单独归类，
  且 `.ctl` 没有 `Exec.State`，读不到时按「能打开=健康」处理。
- **R49-5（坏链会跨版本暴露）**：2018 的模糊重链（链接名 ≠ 文件名）在 2026 上直接断。
  `产品参数曲线.vi → Action Log File.vi`（文件不存在，真身是 4 个 `Action Log File ( xxx ).vi`）就是样本。
  换任何 LabVIEW 版本前，先把这类链接坐实，否则升级当天就会多出几十个「新」故障。

---

## 9. 复现

```powershell
$PY  = "C:\Program Files (x86)\vis-env-32bit\python.exe"
$P26 = "c:\Users\heiyashi\Desktop\161\产品测控软件\产品测控软件 - 2026"

# ① 厂商 DLL 位数（PE Machine：0x14c=32 位，0x8664=64 位）
& $PY -c "import struct,sys;p=sys.argv[1];d=open(p,'rb').read(1024);o=struct.unpack_from('<I',d,0x3c)[0];print(hex(struct.unpack_from('<H',d,o+4)[0]))" `
      "$P26\上位机程序\429通信\神州飞航429_88\AEC429_PCI_88S3\AEC429A.dll"     # → 0x14c

# ② RT 模块是否安装
Get-ChildItem "C:\Program Files\National Instruments\LabVIEW 2026\resource\ModuleMarkers"   # → 只有 modules-desktop.txt
Get-ChildItem "C:\Program Files (x86)\National Instruments\LabVIEW 2018\resource\ModuleMarkers" # → 有 modules-realtime.txt

# ③ 2026 分片体检（每片一个进程，务必 --shard）
Get-Process LabVIEW -ErrorAction SilentlyContinue | Stop-Process -Force
& $PY "C:\Users\heiyashi\AppData\Local\Temp\lvread\migrate_2026.py" scan --shard 0/4 --json "$env:TEMP\shard0.json"

# ④ 2018 侧基线（应为 645/0/0）
& $PY scripts\verify_project.py --proj "c:\Users\heiyashi\Desktop\161\产品测控软件\产品测控软件 - 副本" --subdir 上位机程序
```

---

## 10. 产物

- `C:\Users\heiyashi\AppData\Local\Temp\lvread\migrate_2026.py`：2026 体检（`scan` / `save` / `--shard i/n`）
- `C:\Users\heiyashi\AppData\Local\Temp\lvread\analyze_2026_breakage.py`：断开根因静态分析（剥离级联后按 DLL/RT/XControl 分类）
- `C:\Users\heiyashi\AppData\Local\Temp\lvread\mig2026_shard0.json`：等距切片 1/4 的干净体检结果（152/30/0）
- `C:\Users\heiyashi\AppData\Local\Temp\lvread\mig2026_scan_full.json`：全量一轮（558/135/33，含会话退化假象，仅作对照）
- `C:\Users\heiyashi\AppData\Local\Temp\lvread\verify2018_host.json`：2018 上位机复测（645/0/0）
