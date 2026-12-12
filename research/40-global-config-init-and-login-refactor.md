# 真实工程重构：全局配置初始化 + 登录独立化 + 交付收敛（round 40）

> 方法：以一套 699 VI 的工业测控工程（APS起动系统试验台）为对象，验证「AI 能否把历史遗留的
> 队列/直连数据库架构，重构成初始化一次读全 + 全局缓存 + 模块独立」。
> 工具链：LabVIEW 2018(x86) 实跑 + pylabview composer `--lv-version 18` 生成 + ActiveX helper 读值。
> 结论：**LabVIEW 侧做到了可运行的两入口 VI，但暴露了三条结构性死结；据此转向 C# 重写并跑通。**

---

## 0. 一句话结论

把「初始化读全部 INI/数据库到全局 → 登录等模块从全局取 → 值改变检测替代队列」这条架构，
在 LabVIEW 里**能做出来**，但要付三个代价：

1. **LV2 全局是多实例**：不同目录的 `Cache2D.vi` 是不同实例，数据不共享；跨目录重定位子 VI
   又受 composer 中文路径编码限制，统一单例走不通。
2. **子 VI 是裸名同目录绑定**：入口 VI 拷到隔离目录即断链，必须放回工程原目录。
3. **数据库 VI 依赖 vi.lib**：`AccessLink` 内部调 `NI_Database_API.lvlib`，composer 的 `tp=0`
   库链接在 2018 打不开，无法物理内联成单文件。

因此最终交付形态是「两个入口 VI（Init / Login）+ 支撑子 VI 留在工程目录」，而不是真正两个文件。
随后用 C# 重写同一架构，32 位 ACE 驱动直读 Access，无上述任一约束，**全流程跑通**。

---

## 1. 工程盘点（先搞清楚对象）

| 项 | 结果 |
|---|---|
| 规模 | 699 VI / 108 CTL / 6 LLB，工程完整不缺件 |
| 设备栈 | NI DAQmx（Dev5/6/7：AI 32ch、DI 12 端口、DO 4 端口）、ARINC429（神州飞航 AEC429-PCI-S3/88，原生 DLL）、TCP（RT 目标 192.168.0.200:6001）、串口（COM7/8，115200-8-2-1） |
| 原始架构 | 队列（Message Queue / Enqueue / Dequeue）+ LV2G TCP 缓冲 + 直连数据库 |
| 数据库 | `TestData.mdb`，11 张表：用户 2、运行命令 408、EVENT 128、HMC 故障 200×2、串口通道 12、串口消息 12、协议版本 1、信号解析 1869、循环故障 430、粘贴错误 42 |
| 配置 | `System Config.ini` 7 section × 12 列；AI/DI/AO/DO 信号 CSV（44/96/0/32 点） |
| 误判教训 | 用 `find -maxdepth 4` 漏掉 5 层以下 VI，误报「设备驱动缺失」——核查完整性不能限制深度 |

---

## 2. 全局缓存：LV2 全局 + 2D 表

用未初始化移位寄存器做 LV2 全局，键 → 2D 字符串表：

```
Glo_配置缓存2D.vi   接口 write? / key / value data(2D) / result data(2D)
Cache2D.vi          同上，部署在多个模块目录
```

- 写入实测：`INI_SECTION` / `INI_KEY` / `INI_VALUE_STRING` / `INI_VALUE_HEX` 四个 key，
  内容 7 行 × 12 列，APSC / 192.168.0.200 / 6001 / AI·DI·DO·Math 正则全部正确。
- `INI_VALUE_HEX` 含二进制字节，序列化工具报 `0x19 非法 XML 字符`——是工具限制，不是 VI 问题。
- **多实例是硬伤**：INI 模块和 DB 模块各用一份 `Cache2D`，互不共享；同一次顶层运行内共享，
  helper 单独运行即清空（VI 卸载）。

---

## 3. composer 2018 兼容的四条实测规则

| 规则 | 证据 |
|---|---|
| 必须 `--lv-version 18` | 默认生成 2026 戳（`0x26`），2018 报 `0x465` / `0x59`；18 生成 `0x18` 可开 |
| 中文字符串走 GBK 字节映射 | composer 用 cp1252/mac_roman，中文名直接写失败；`''.join(chr(b) for b in s.encode('gbk'))` 可写入 |
| 描述字段必须纯 ASCII | 中文描述触发 mac_roman 编码错误 |
| 路径常量写双反斜杠 | AIXML 里 `r"C:\\Users\\...\\SysConfig.ini"`，单反斜杠被当转义 |

补充：`refnum` 不能做前面板控件，只能在真实子 VI 端子间流动（配 `AIXML2VI_TRY_WIRES=Refnum.DataLog`）；
`Greater Or Equal?` 的拼写来自 `primitive-names-extra.tsv`，写错 primitive 名直接 broken。

---

## 4. 数据库初始化与登录：无 Case 数据流方案

链路：`AccessLink.vi` → `AccessReadAll.vi` → `01_用户管理` → 2D 字符串表 → `Cache2D` 的 `DB_USER_TABLE`。

登录校验 `Login_Check.vi` 刻意不用 Case（Case 隧道 uid 冲突 / 跨边界错误反复出现），改成纯数据流：

```
Search 1D Array → Index Array → Equal → And → Select
```

关键技巧：`Index Array` 对 -1 索引返回默认空串而不报错，所以可以无条件比较密码：
`found = idx >= 0`，`OK = found AND pwmatch`，`RowIndex = Select(OK, idx, -1)`。

端到端实测（`TwoEntryE2E.vi`，用 `Init.error out → Login.error in` 建立数据流顺序）：

| 输入 | 输出 |
|---|---|
| admin / 123 | OK=1, Row=1, 管理员 |
| test / 123 | OK=1, Row=0, 测试员 |
| admin / 错密码 | OK=0, Row=-1 |
| 全部 | error out 无错误 |

---

## 5. 交付收敛：从 13 个 VI 到 2 个入口

用户诉求：「咋有这么多 VI，能不能直接就两个，一个初始化，一个登录」。

最终交付：

| 文件 | 端子 |
|---|---|
| `Init.vi` | `error out` / `cache out`；读用户表写缓存 |
| `Login.vi` | `UserName` / `Password` / `error in` → `OK` / `RowIndex` / `Right` / `error out` |

error 端子透传配方（无需额外节点）：

```xml
<Control _name="error in" type="cluster{bool.status,int32.code,string.source}" outputs="value:6.err"/>
<Indicator _name="error out" type="cluster{bool.status,int32.code,string.source}" inputs="value:6.err"/>
```

**物理上无法只留两个文件**：`AccessLink` 内调 `NI_Database_API.lvlib`，composer 的 `tp=0` 库链接
在 2018 打不开（已复现死结）；子 VI 裸名同目录绑定，隔离即断链。所以支撑 VI 必须留在
`上位机程序\协议控制\系统支持\Access\`。`AccessLink` 按自身位置上溯三级拼 `资源配置\TestData.mdb`，
放错目录会报 ADO `0x80004005`。

---

## 6. 转向 C#：同一架构无约束跑通

LabVIEW 三条死结促使转向 C#。32 位 csc + ACE.OLEDB.12.0 直接读 `TestData.mdb` 全部 11 张表。

| 架构要求 | C# 实现 |
|---|---|
| 启动一次读全 | `InitModule.Run()`：1 INI + 11 DB 表 + 4 CSV → `App.*` + `VarBus` |
| 模块独立 | 登录 / 板卡监测 / 实时曲线 / 计量校准各自独立类 |
| 队列 → 全局变量 | `VarBus`：键值 + 版本号，`Changed(key, lastVersion)` 值改变检测 |
| 前面板可弃 | 纯代码手写 WinForms |

实测：初始化全绿（1869 行信号表等）；登录 5/5；GUI 构建 5/5；429 原生 DLL 函数已声明，
曲线用模拟采集写全局验证链路。关键环境结论：**必须 32 位**——64 位下 ACE 与 Jet 均未注册。

---

## 7. 新增铁律（建议并入 06-best-practices）

- **R40-1**：LV2 全局缓存跨目录 = 多实例；要单例必须先解决子 VI 跨目录重定位，别假设同名即同实例。
- **R40-2**：composer 生成的入口 VI 必须放回工程原目录才不断链；「交付两个文件」在 LabVIEW 里
  只能理解为两个入口，支撑 VI 不算。
- **R40-3**：依赖 vi.lib 的子 VI（`tp=0` 链接）不能物理内联，2018 必 broken；这类工程若要真正
  减封装，换语言比和 composer 硬碰更省。
- **R40-4**：`Index Array` 负索引返回默认值而非报错——可用来写无 Case 的存在性判断，避开隧道 uid 冲突。

---

## 8. 产物索引

- `research/40-global-config-init-and-login-refactor.md`（本文）
- `research/artifacts/round40/代码与设备连接汇报.html` —— 工程/设备/连接梳理
- `research/artifacts/round40/初始化与登录重构进度报告.html` —— 初始化与登录实测记录
- `research/artifacts/round40/交付_两个VI/` —— Init.vi / Login.vi / 说明.html
- `research/artifacts/round40/重构交付_VI_20261212/` —— 13 个中间 VI
- `research/artifacts/round40/CSharpRewrite/` —— C# 重写源码 + 交付说明（可运行 exe 不入库）

> 备注：本轮不是「AIXML 生成能力」的推进，而是「架构重构可行性」的边界探测。
> 它的价值在于把 LabVIEW 侧的三条结构性死结钉死，并给出换语言后的对照实证。
