# 原工程 TCP 报文协议还原（round 38 后续研究）

> 方法：`LabVIEWMCP --pylv-extract` 底层解析 + pylabview AIXML 导出 + 框图实渲染三方对照。
> 目标工程：`某动力装置综合试验台（改造）4900-2008产品运转测控软件`。

## 1. 结论：完整报文格式

### 1.1 簇结构（`下位机程序\测试操作\支持文件\Bus Protocol VIs\01.TCP VIs\01.TCP Msg Cluster.ctl`）

```
Msg Cluster = {
  Head    : uint64   // 同步头
  Size    : uint32   // 长度
  SysTag  : uint8    // 系统标签
  CmdType : uint8    // 命令字（枚举，11 项）
  Data    : string   // 变长数据（Flattened String）
  Pariry 1: uint8    // 校验字节 1（原工程拼写如此，实为 Parity）
  Pariry 2: uint8    // 校验字节 2
}
```

### 1.2 同步头 Head

【实测·框图】`03.PackMsg[TCP].vi` 的 Head 常量在**框图上显示 `AA55EB90 AA55EB90`**（十六进制）。

```
Head = AA 55 EB 90 AA 55 EB 90   （8 字节小端写入）
     = 0xAA55EB90AA55EB90
     = 12273975366033730448
```

`AA55` 与 `EB90` 都是经典通信同步字——这是双同步头设计。

**重要陷阱**：pylabview AIXML 导出把该常量写成 `1223975366033730448`（`0x10FC6F1C4A44EB90`），与框图不符。**大整数常量的 AIXML 导出不可信，以框图渲染为准**。

### 1.3 命令字 CmdType（11 项枚举）

| 值 | 名称 | 含义 |
|---|---|---|
| 0 | Register | 注册 |
| 1 | QueryDiskCapacity | 查询磁盘容量 |
| 2 | QueryBoardHealth | 查询板卡健康 |
| 3 | CtrlOut | 控制输出 |
| 4 | AcqCycle | 采集周期 |
| 5 | StartLog | 开始记录 |
| 6 | StopLog | 停止记录 |
| 7 | AddTag | 添加标签 |
| 8 | AICheck | 模拟量检查 |
| 9 | AOCheck | 输出量检查 |
| 10 | CleanDisk | 清理磁盘 |

### 1.4 Size 字段

【实测】`Size = Flatten(Head+SysTag+CmdType+Data) 的字符串长度 - 8`。

即：先把不含 Size/Parity 的簇 Flatten 成字符串，取长度减 8（Head 的 8 字节），转成 U32 后用 `Bundle By Name` 写回簇的 Size 字段，再整体 Flatten。

## 2. 校验算法（Pariry 1 / Pariry 2）

【实测】`03.PackMsg[TCP].vi` 框图：

1. 把带 Size 的簇整体 Flatten → `String To Byte Array`；
2. For 循环逐字节遍历（`mode=index`），两个移位寄存器分别累积：
   - **Pariry 1**：`Exclusive Or`（异或）累积——即逐字节 XOR 校验；
   - **Pariry 2**：`Add` 累积，配合 `Equal?` / `Expression Node (X-1)` / `Not` / `Increment` 等分支——是带位置权重的累加校验（类似求和或 CRC 变体）；
3. 两个结果用 `Bundle By Name` 写回簇的 `Pariry 1` / `Pariry 2`；
4. 最终 Flatten 成 `BinaryCode[Send]` 字符串输出。

【经验】两个校验字节 + 双同步头，是典型的工业自定义帧设计：Head 用于帧同步，Parity1 快速校验，Parity2 多重校验。

## 3. 接收侧（TCP Query.vi）

【实测】下位机 `TCP Query.vi` 的状态机：

```
Case(错误?) → No Error → While Loop
  └─ Case(消息名)
       ├─ Default        → "收到无效采集消息" 错误 + One Button Dialog
       ├─ "Initialize"   → 向 TCP Listen 队列发 "Receiving" 消息
       └─ "Receiving"    → 收包循环
```

关键参数（框图常量）：
- **接收超时 = 100 ms**
- **接收缓冲 = 8192 字节**
- 用 `02.Lv2g_TCP Rcv Buf.vi` 做缓冲管理，`Action` 枚举 `<Flush Buffer>` / `<Write Buffer>`
- 收到数据后 `Unflatten From String` 按同一簇结构反序列化
- 解包后打包成 `{Tcp, Msg}` 簇发往 **Answer** 队列

接收用的簇模板：`[43605, 0, 1, 3, , 0, 0]`（Head 是占位值，SysTag=1，CmdType=3=CtrlOut）。

## 4. 七线程消息队列（印证已有结论）

【实测】`TCP Query.vi` 的队列引用簇明确列出 7 个队列：

```
TCP Listen / TCP Send / TCP Receive / TCP Answer / TCP Query / DAQ / Log
```

这与 `原工程实现原理_完整解读.md` 第 3.1 节「下位机 7 线程消息状态机」完全吻合，是独立证据。

## 5. 上位机侧对应文件

```
上位机程序\采集控制\TCP Q&A.vi
上位机程序\采集控制\TCP Receive(The).vi
上位机程序\采集控制\TCP Send(The).vi
上位机程序\采集控制\支持文件\Bus Protocol VIs\01.TCP VIs\
    02.LV2G TCP Rceiv Buf(APSC/Acq/Dev/Q&A/The).vi
    03.LV2G TCP Connections(APSC/Acq/Dev/The).vi
    01.TCP Msg.CmdType.ctl / Status.ctl / SysTag.ctl
```

上下位机用**同一套** `01.TCP Msg Cluster.ctl` 结构（两侧目录各有一份），这是报文能互通的基础。

## 6. 编码陷阱（复现记录）

AIXML 导出时，原工程的中文标签是 **GBK 字节被当成 mac_roman 解码**后的乱码：

```
"¥ÌÅÛ ℗¼Î" → 应为 "采集控制"（部分字符超出 mac_roman 映射，无法完全还原）
```

文档记载的还原方法 `s.encode('mac_roman').decode('gbk')` 对部分标签会因字符越界失败。可靠的做法是**直接看框图渲染的 PNG**，中文能正确显示。

## 7. 方法学结论

1. **三方对照**：底层 RSRC 提取（结构）+ AIXML 导出（节点/连线）+ 框图渲染（数值/中文）缺一不可。
2. **大整数常量以框图为准**：pylabview 的 AIXML 导出把 Head `0xAA55EB90AA55EB90` 误写成 `0x10FC6F1C4A44EB90`。
3. **pylv-extract 很慢**：大 VI（如 PackMsg、TCP Query）单次约 90 秒；优先用 MCP 的 `convert_vi_to_aixml`（也需 80~90 秒，但直接给结构化结果）。
4. **`convert_vi_to_aixml` 对 ctl 无效**：簇定义要读 `01.TCP Msg Cluster.ctl` 的 FPHb XML（Label 列表），或从调用它的 VI 里的 `Msg Cluster` 常量类型串获取——后者更完整。

## 8. 尚未完成

- Parity 2 的精确算法（需要逐帧核对 For 循环内嵌套 Case 的布尔分支条件）；
- `SysTag` 的取值含义（`01.TCP Msg.SysTag.ctl`）；
- `01_ReceiveDataSolve.vi` 如何把 `Data` 字段映射到 429 信号字典；
- 用 `新协议_config.csv` 整理完整 APSC 信号字典（约 20+ 标签）。
