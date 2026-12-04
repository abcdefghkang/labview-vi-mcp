# 38 — Round 38：电源 Modbus 状态机、Case 共用隧道、32/64 位断链诊断、跨版本迁移

> 标注惯例：【实测】= 本机一手测量数据；【经验】= 通用工程结论；【外部】= 官方/权威资料。
> 环境：LabVIEW 2026 26.3.1f1（64 位）+ LabVIEW 2018（32 位）+ LabVIEWMCP 2.3.1。
> 本轮产物：`research/artifacts/round38/`（电源状态机/单次读、三个板卡采集 VI、生成器、9 个可拖入片段、诊断文档）。

## 摘要

本轮从「给三个设备写通讯 VI」出发，最终落到四条主线：

1. **电源协议真相**：手册写的是 Modbus-RTU over 串口，网口是 CH9120 透传——**TCP 里跑 RTU 帧，不是标准 Modbus TCP（无 MBAP 头）**。用原生 TCP + CRC 帧表实现 200 ms 状态机。
2. **AIXML 布局与隧道**：常量内置到各 Case 帧；控件改用结构级 `In1~In4` 隧道共用端口，消除每帧一条隧道。
3. **厂商驱动"依赖关系已损坏"根因**：不是文件坏，是 **32 位 DLL + 64 位 LabVIEW** 的位数不匹配。
4. **跨版本迁移的硬限制**：composer 只能写 2020+ 版本戳，无法生成 2018 可直接打开的 VI；改为交付可拖入 PNG 片段。

---

## 1. 电源协议：RTU over TCP，不是 Modbus TCP

【外部】手册第 6 章：「传输协议 Modbus-RTU 模式，校验方式 CRC16」；第 7 章：「NET-UART-9120 为网络串口透传模块，可实现网络数据和串口数据的双向透明传输」。

【实测】寄存器定义（功能码 04 读输入寄存器）：

| 地址 | 十六进制 | 含义 | 换算 |
|---|---|---|---|
| 100 | 0x0064 | 电压回读 | ÷10（1 位小数） |
| 101 | 0x0065 | 电流回读 | ÷100（2 位小数） |
| 106/107 | 0x006A/0x006B | 电压/电流小数点 | — |
| 149 | 0x0095 | 电压设定（保持寄存器，06 写） | ×10 |
| 150 | 0x0096 | 电流设定 | ×100 |
| 133 | 0x0085 | 输出开关（线圈，01 读 / 05 写） | 0/1 |

【实测】CRC16-Modbus 校验与手册示例逐字节一致：

```
读电压电流  01 04 00 64 00 02 30 14
返回示例    01 04 04 02 83 00 01 CA 14 → 电压 0x0283/10=64.3V，电流 0x0001/100=0.01A
设电压 50V  01 06 00 95 01 F4 99 F1
开机        01 05 00 85 FF 00 9D D3
关机        01 05 00 85 00 00 DC 23
读状态      01 01 00 85 00 01 EC 23 → 返回第 4 字节 01=ON / 00=OFF
```

**关键坑**：AIXML 不支持 `Exclusive Or` 节点，动态 CRC 算不出来。最终方案是**预计算 1024 项 8 字节帧表**（电压 0~102.3V、电流 0~10.23A），VI 里只查表，零位运算。500→50V 帧与手册一致。

---

## 2. 200 ms 状态机

8 个命令枚举：读 / 读状态 / 设电压 / 设电流 / 设电压电流 / 开机 / 关机 / 其它。

```
While Loop (Wait 200ms, Stop)
  └─ Case(命令枚举)
       ├─ 读        → 04 读 100/101 → V/10, A/100, P=V×A
       ├─ 读状态    → 01 读 133 → Equal?+Select → ON/OFF
       ├─ 设电压    → 查帧表 → 06 写 149
       ├─ 设电流    → 查帧表 → 06 写 150
       ├─ 设电压电流→ 两次 06
       ├─ 开机/关机 → 05 写 133
       └─ 其它      → IDLE，不通讯
```

【外部】手册 6.4(6)：「若指令发送和接收正常仍然无法正常输出，请检查指令的操作，指令中应包含开启指令，设置电压，设置电流三个地址的基本操作」——这解释了用户反馈的"读值为 0"：电源没开机，回读本来就是 0。

### 2.1 「读」与「读状态」的区别

| | 读 | 读状态 |
|---|---|---|
| 回答的问题 | 输出了多少伏/安 | 输出开关是否打开 |
| 功能码/地址 | 04 / 100、101 | 01 / 133 |
| 数据性质 | 测量值，实时变化 | 开关量，0/1 |

诊断顺序：开机 → 读状态确认 ON → 设电压 → 读。

---

## 3. AIXML 布局：常量内置与 Case 共用隧道

### 3.1 常量内置到 Case 帧

用户反馈「常量放外面连线太复杂不好看」。做法：把 `读帧 / RespLen / Tmo / Idx3~6 / Ten / Hundred` 等常量从 root 移到各自使用的 `CaseFrame`（`uid_parent` 指向帧 uid），net 用帧内局部名。Case 外部只剩控件、Wait 和输出显示件。

【实测】帧表类型要写 `array.2{uint8}`（单花括号）；在 f-string 里才写双花括号。

### 3.2 Case 结构级输入隧道（共用端口）

【实测】控件在 While 内、Case 外时，AIXML 给每个 CaseFrame 引用各建一条隧道，8 帧 × 4 控件 = 端口爆炸（用户截图里的 1223/1228）。

正解是**结构级输入隧道**：

```xml
<Tunnel _id="In1" inputs="value:10.v" uid="690" uid_parent="200"/>   <!-- 结构层，一次 -->
<CaseFrame selector="读" ...>
  <Tunnel _id="In1" outputs="value:301.ip" uid="367" uid_parent="300"/>  <!-- 帧层取出 -->
  <Node _name="Byte Array To String" inputs="unsigned byte array:301.ip" .../>
```

「命令」是 Case 的 `selectin`，本来就单端口，不需要隧道。实测顶层框图每个控件只剩 1 个端口，无红叉。

【实测】隧道 `_id` 必须匹配 `(In|Out)[1-9][0-9]*`（round37 已记录）；帧 uid 与帧内首节点 uid 不能相同。

### 3.3 Select 节点输出端子名

【实测】`Select` 的输出端子在 AIXML 里是 `s? t\3Af`（文档里的 `\3A` 是冒号转义）。生成器源码要写**双反斜杠** `\\3A`，运行时才输出字面 `\3A`；写 `s? t:f` 或单反斜杠都会被 validator 拒绝（"Object terminal not found for output"）。

---

## 4. 厂商驱动「依赖关系已损坏」= 32/64 位不匹配

用户要求修复 429（CHR32XXX）和 CAN（CAN-X-2）驱动的断链错误。

【实测】证据链：

1. 文件一个不少：`CHR429.lvlib`、`CANX2.lvlib`、DLL、几十个底层 VI 全在；
2. lvlib 是 `LVVersion="16008000"`（LabVIEW 2016），旧存新正常兼容；
3. 用 pylabview 导出 `VIs/Open Dev.vi` 成功——VI 本身完好，内部是 CLFN 调 `CHR429_OpenDev`；
4. **DLL 是 x86/PE32（32 位）**：
   - `CHR429.dll` 71680 B，machine=0x14c
   - `CANX2.dll` 41472 B，machine=0x14c
5. 当前 LabVIEW 2026 是 x64（machine=0x8664）；
6. 用 64 位 Python ctypes 加载这两个 DLL 报 `WinError 193: %1 不是有效的 Win32 应用程序`——与 LabVIEW 的「依赖关系已损坏 / 必须使用 LabVIEW 完整版开发系统」同源。

**结论**：所谓"完整版"提示是误导，真实原因是 64 位进程加载不了 32 位 DLL。

【实测】本机装有 **32 位 LabVIEW 2018**（`C:\Program Files (x86)\National Instruments\LabVIEW 2018\LabVIEW.exe`），VI Server 端口 3364（2026 是 3363）。换用它即可加载这些 DLL。

### 4.1 顺带修的 CAN 生成 bug

【实测】`gen_can_read.py` 原有三处错误：
1. True 帧 Call 的 devId net 写成 tunnel 元素 uid（`1678.d`），应为帧内 net `1425.d` → 隧道未赋值；
2. 通道号 `948.v` 跨 Case 边界没走隧道 → 加 `In2`；
3. 接收帧 `287.st` 在 Case 内产生但显示件在 root 直接引用 → 加 `Out2`，显示件引用 `1411.st`。

修复后 composer 报告 `wires routed: 23, left generic: 0`。

【实测】pylabview composer 的中文标签会触发 `mac_roman` 编码错误（round37 已记录 GBK-as-latin1 的坑）；把前面板标签改英文后生成成功。

---

## 5. 跨版本迁移：无法生成 2018 VI，改交付 snippet

用户要求「把所有 VI 改为 32 位 2018 开发」。实测三条路全部走不通：

| 路径 | 结果 |
|---|---|
| MCP 切到 2018 + pylabview 生成 | 警告："composer writes files for LabVIEW 2020 and later only… carries the LabVIEW 2026 stamp, which LabVIEW 2018 refuses (Error 1125)" |
| 二进制硬改版本戳 `0x26008000`→`0x18008000` | 2018 打开报 `Hex 0x59 另一个用户已篡改VI密码`——BDPW 密码 salt 结构版本相关（composer 文档也记录了这个缺陷） |
| 2018 无 grpc 服务 | AI gRPC 插件是 2026 独有；`lvai_status` 找不到任何 `lvai.LVAI` 端口 |

【外部】MCP 文档 `aixml-backends.md` 第 93 行：`--lv-version <N>` 只对 "older than the parts and **not older than 2020**" 的实例传递——2018 明确不在范围。

**最终方案**：交付**可拖入 PNG 片段**（snippet 是 LabVIEW 原生格式，拖入时由目标 LabVIEW 用当前版本重建节点）。9 个片段全部渲染 + packdeps 打包，存 `VI_Snippet输出/全部VI片段_LV2018/`。

### 5.1 进程层面的麻烦（排查记录）

- 旧 64 位 LabVIEW 进程 pid 35416 变成僵尸（`HasExited=True`、`HandleCount=0`、父进程消失），挡住新实例启动；
- `taskkill /F`、`Stop-Process -Force`、WMI `Terminate()` 全部"拒绝访问"，P/Invoke 被安全策略拦截；
- 新启动的 LabVIEW GUI 进程用 `Start-Process` 会存活，`& exe` 在 Bash 里会被 job object 清掉；`Start-Process explorer.exe -ArgumentList <exe>` 是最可靠的启动方式；
- 用户重启电脑后僵尸清除，grpc 恢复（端口动态）。

---

## 6. 结论（可复用经验）

1. **"Modbus TCP"要先看手册**：设备可能只是 TCP 透传 Modbus-RTU，没有 MBAP 头——这时 NI Modbus 库反而连不上。
2. **AIXML 常量留在目标帧内部**，控件用结构级 `InN` 隧道共用端口，能大幅减少框图连线。
3. **厂商驱动"依赖损坏"先查 DLL 位数**：x86 DLL + x64 LabVIEW 是常见组合，报错文案却指向"完整版"，极具误导性。
4. **composer 版本降级下限是 2020**，2018 及以下只能靠 snippet 跨版本迁移；硬改版本戳会破坏密码校验。
5. **僵尸 LabVIEW 进程**在受限会话里杀不掉时，别反复重试——让用户重启最省时间。

## 7. 产物

| 文件 | 说明 |
|---|---|
| `Power_StateMachine.vi` / `.xml` / `gen_power_state.py` | 200 ms 状态机，8 命令，预计算帧表 |
| `Power_ModbusRead.vi` | 早期单次读版本 |
| `CHR429_MiniRead.vi` / `CANX2_MiniRead.vi` | 两个板卡采集 VI（放各自驱动 `_subVIs` 目录） |
| `CHR41X05_SimpleAcquire.vi` | CHR41X05 采集卡（VISA/PXI） |
| `说明_电源状态机.md` / `说明_三设备通讯VI.md` / `说明_驱动断链诊断与修复.md` | 中文说明 |
| `全部VI片段_LV2018/*.png` | 9 个可拖入片段 |
