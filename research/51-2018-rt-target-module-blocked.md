# 51 · 2018 侧 RT 目标同样立不起来：Real-Time 模块安装被 NI 26.5 挡下 + 585 个 VI 零拓扑规范化

日期：2026-12-15　环境：LabVIEW 2018 (x86, 18.0) 与 NI 平台组件 2026 Q3（26.50.49xxx）并存；同一台机还装有 2016/2017/2018/2023/2024/2025/2026 七套 LabVIEW

## 结论速览

1. 工程里的 `NI-PXIe8840-APSC` 在 **LabVIEW 2018 里也加载不了**（黄色感叹号，点开报「不支持的项 / 未安装必需的模块…」），并不是只有 2026 不行。
2. 根因不是 VI 损坏、不是重构、不是驱动缺失，而是 **NI LabVIEW 2018 Real-Time 模块的安装被本机 NI 26.5 平台组件拒绝**：
   安装器原文「**无法安装 · NI LabVIEW 2018 Real-Time模块（与已安装的产品不兼容）**」，且要求再提供「National Instruments 设备驱动程序」。
3. 落点证据是注册表：`...\LabVIEW\18.0\AddOns` 下 `Real-Time` 项的 `Version` 与 `Path` **都是空串**，而 `Database Connectivity Toolkit` 是 `18.0.0` + 有 Path。
   ⇒ LabVIEW 认为「没装 Real-Time 模块」⇒ `Type="RT PXI Chassis"` 这一项不可加载。
4. 同轮把工程 **585 个 VI** 做了只动布局的框图规范化（12 次提交），门禁是「对象/节点/控件/连线/端子计数相等 + 节点与控件多重集完全一致」，未通过即丢弃重载。

## 现象

`产品测控软件.lvproj` 打开后项目树：

```
产品测控软件.lvproj
├─ 我的电脑
│  ├─ 上位机程序        ← 正常，可展开到 429通信/协议控制/测试操作/设备驱动/通用模块/采集控制
│  ├─ 依赖关系
│  └─ 程序生成规范
└─ ⚠ NI-PXIe8840-APSC   ← 黄色感叹号，无子项
```

点击该目标：

```
不支持的项
LabVIEW当前无法加载所选件。未安装必需的模块、驱动程序或插件或软件许可已过期。
关于所需软件，请咨询该库或所在项目的销售商。如需帮助，请联系 NI。
```

注意 `下位机程序` 这个 Folder **在 lvproj 里位于 RT 目标之下**（目标行 388，Folder 行 471），
所以目标立不起来 ⇒ 整个下位机子树都看不见，这也是「工程打不开」的真实含义（上位机侧一直正常）。

## 关键证据链

| 项 | 实测值 | 含义 |
|---|---|---|
| lvproj 目标行 | `<Item Name="NI-PXIe8840-APSC" Type="RT PXI Chassis">`，`CCSymbols=OS,PharLap;CPU,x86;TARGET_TYPE,RT;` | 需要 Real-Time + PharLap 目标支持 |
| 安装器 | 「无法安装 · NI LabVIEW 2018 Real-Time模块（与已安装的产品不兼容）」 | 模块根本没落地 |
| `AddOns\Real-Time` | `Version=''  Path=''` | LabVIEW 侧注册为空 |
| 对照 `AddOns\Database Connectivity Toolkit` | `18.0.0`，`Path=C:\Program Files (x86)\National Instruments\LabVIEW 2018\` | 正常注册长这样 |
| 已装 RT 包 | 80+ 个，均 `18.00.49152`，含 `Real-Time Pharlap LabVIEW`、`LV Support for PXI`、`Real-Time License` | 安装记录在，但模块未注册 |
| `vi.lib\real-time` | 只有 `nbfifo.dll` | 无 RT 的 VI 库 |
| `Targets\NI\RT` | 只有 `menus`，无 `TargetInfo.ini`、无 vi.lib | 无目标定义 |
| `resource\Framework\Providers\lvrealtime-core` | 仅 2 个文件（对比 `lvrio` 544 / `Builds` 2040） | 目标提供程序残缺 |
| 2026 侧 | `Targets\NI\RT` 目录不存在，R49 已记 `ModuleMarkers` 无 realtime | 与 R49 结论一致 |
| 挡路的新组件 | `NI Controller Driver 26.5`、`NI Atomic PXIe Peripheral Module Driver 26.5.0`、`NI-DAQmx 26.5.0`、`NI Authentication 26.5` 等 | NI 安装器的「新组件不可被旧模块覆盖」策略 |

## 排除项（都实测过，别再重试）

- **不是重构改坏的**：`产品测控软件.lvproj` 与桌面旧副本 `Compare-Object` **零差异**；`上位机程序\共享变量.lvlib` 两份 SHA256 完全一致；12 次提交只碰 `.vi`，没有任何提交动过 `.lvproj` / `.lvlib` / `.ctl`。
- **不是共享变量库**：`共享变量.lvlib` 在树里正常挂在 `上位机程序` 下、无标记；DSC 2018 确实装了（`vi.lib\lvdsc`、`NI LabVIEW 2018 DSC Module 18.0.196`）。早先那次「不支持的项」是点 RT 目标时弹的，不是库的问题。
- **不是 VI 损坏**：下位机 53 个 VI 能单独打开并规范化；`reload_check` 抽样全部 `exec=true / broken=0`。
- **不是 DAQmx 导致目标不可加载**：DAQmx 缺失只影响 `采集控制` 里节点的解析，不影响目标本身能否加载。
- **网段不是加载失败的原因**：本机 `192.168.1.35 / 192.168.1.4`，目标别名 `192.168.0.201`，ping 不通 —— 这只影响「在线/部署」，不会把可加载的目标变成「不支持的项」。
- **COM 兜底不可用**：`Application.OpenProject` 调用后 LabVIEW 进程直接消失（`0x800706BE RPC 失败`），改在不含 RT 目标的副本上同样崩，说明这条路不能用来做工程级体检。

## 三条路

1. **不装 RT（最省事）**：把 `NI-PXIe8840-APSC` 从 lvproj 移除，工程只剩 `我的电脑`，打开无任何标记；下位机代码仍在磁盘，用「文件 → 打开」维护。
2. **装 RT（代价大）**：先卸 26.5 那一代 NI 平台组件（Controller Driver / PXI Platform Services / DAQmx 26.5 …），再装 2018 Real-Time 模块与 2018 版驱动 —— 会打断 2023~2026 那几套 LabVIEW 的驱动可用性。
3. **升级工程**：转 2026 + 新版 Real-Time；但 2026 不支持 PharLap 目标，需改成 NI Linux RT，且 R49 已证明本工程 32 位厂商 DLL 在 64 位 LabVIEW 上不可用 —— 不划算。

## 同轮产物：585 个 VI 的零拓扑规范化

判据（每次都跑，任一条不满足就丢弃重载、不落盘）：

- 改动前后 `对象数 / 节点数 / 控件数 / 连线段数 / 端子数` 全等；
- 节点多重集、控件多重集**逐项完全一致**（类型 + 名称 + 位置以外的属性）；
- 结构指纹一致才 `SaveInstrument`，否则 `reload` 丢弃。

结果（12 次提交，`main` 分支）：

| 范围 | 落盘 | 说明 |
|---|---|---|
| 下位机 `测试操作` 子树 | 53 | 拓扑零变更 |
| 上位机 `通用模块` | 30 | 2 个全局变量 VI 不可遍历，跳过 |
| 上位机 `设备驱动` | 45 | |
| 上位机 `采集控制` | 14 | 其余 12 个依赖 DAQmx/429，冻结 |
| 上位机 `协议控制` | 191 | 2 个 VI 被 LabVIEW 自身 1073 拒绝 CleanUp，保持原样 |
| 上位机 `测试操作` | 243 | 中途会话掉线两次，靠 checkpoint + 重连续跑 |
| 上位机 `429通信` + 根目录 | 10 | |
| 试点 | 3 | 零调用方 VI |

跳过清单（刻意不动）：82 个上位机 VI（DAQmx / AEC429 / VISA / LV2G / PXI 依赖）、5 个全局变量 VI、
2 个 `1073` 拒绝 CleanUp 的 VI、下位机 `MainVI.vi`（本机 1026/1040 加载不出来）、17 个下位机 `采集控制` VI。

## 规则沉淀

- **R51-1**：项目树里某个目标/库报「不支持的项」时，先去 `HKLM\SOFTWARE\WOW6432Node\National Instruments\LabVIEW\<ver>\AddOns` 看该模块的 `Version`/`Path` 是否为空 —— 空 = 模块未注册，装包记录再多也不算装。
- **R51-2**：同一台机上并存多代 NI 组件时，**旧模块装不上是新组件挡的**，安装器会明说「与已安装的产品不兼容」，这时不要再去凑驱动。
- **R51-3**：工程「打不开」先分清层级 —— 上位机在 `我的电脑` 下、下位机在 RT 目标下，目标立不起来时表现就是「整个工程打不开」，实际只挂了一个子树。
- **R51-4**：批量重存 VI 的正确门禁是结构计数与多重集，**不是** `Wire.Is Broken?` / `Exec.State` —— 后者在缺驱动的机器上全是假阳性。

## 下轮接续

- 方向 A 优先：把"能否加载"变成离线可判定问题（读 lvproj + AddOns + Targets + vi.lib），不再依赖 IDE 观察。
- 方向 C 备选：若确认不再需要 PharLap 目标，直接在 lvproj 里移除目标并验证 VI 守恒（本工程下位机 17 个 DAQmx VI 仍会因缺 DAQmx API 而无法编译，属另一问题）。
- 环境侧若要(i)恢复 2018 RT 目标：需先卸 26.5 平台组件；或(ii)彻底放弃 RT：把下位机改为「我的电脑」下的普通代码维护。
