# 三个设备通讯 VI — 最简取值版

## 总览

| 设备 | VI | 位置 | 输入（可选） | 输出 |
|---|---|---|---|---|
| ARINC429 板卡 | `CHR429_MiniRead.vi` | `硬件资料(1)/.../CHR32XXX/Labview/VIs/_subVIs/` | 板卡号、接收通道、波特率 | 接收数据（U32 数组）、接收数量 |
| CAN-X-2 板卡 | `CANX2_MiniRead.vi` | `硬件资料(1)/.../CAN-X-2.../Demo/LabView/VIs/_subVIs/` | 板卡号、通道号、波特率码 | 接收帧（簇）、帧数量 |
| RU 直流电源 | `Power_ModbusRead.vi` | `硬件通讯VI/` | IP 地址、端口 | 电压、电流、错误 |

三个 VI 都按"默认配置、取一次值"设计，关键参数作为输入可选。

---

## 1. ARINC429 板卡（CHR32XXX）

调用链（来自官方示例 `CHR32XXX-EX.vi`）：

```
CHR492_Card_Init → CHR429_Channel_Init → CHR429_RxInit
→ CHR429_Rx_Start → Wait(10ms) → CHR429_Read → CHR429_Card_Close
```

默认配置：正常模式、字格式1、32 位数据、无校验、无中断。

**重要**：这台机器上的 LabVIEW 无法打开厂商原始示例（报"必须使用 LabVIEW 完整版开发系统"），所以生成的 VI 在本机无法验证可执行性。VI 文件已生成，在该卡的完整版开发环境里应能正常链接运行。

## 2. CAN-X-2 板卡

调用链（来自官方示例 `CAN-X-2_Test.vi`）：

```
CANX2_Card_Init → CANX2_CAN_Init → CANX2_Rx_cfg
→ Wait(10ms) → CANX2_Rx_FrmCnt → 若>0: CANX2_ReadFrm → CANX2_Card_Close
```

默认配置：无滤波、AccCode 全 0、AccMask 全 FF。

同样受本机 LabVIEW 版本限制，无法在本机验证运行。

## 3. RU 直流电源（Modbus-RTU over TCP）

> **本次升级**：新增 `Power_StateMachine.vi` —— 200ms 循环状态机，支持采集电压/电流/功率 + 设定电压/电流（恒压模式）。详见 `说明_电源状态机.md`。

**关键发现**：手册写的是 Modbus-RTU over RS-232/485，网口是 CH9120 串口透传模块——**TCP 里跑 RTU 帧，不是标准 Modbus TCP（无 MBAP 头）**。

- 请求帧（固定）：`01 04 00 64 00 02 30 14`（读电压+电流，从站 1，CRC 已算好）
- 返回帧：`01 04 04 [Vhi Vlo] [Ahi Alo] crc crc`
- 电压 = 整数 / 10，电流 = 整数 / 100
- 输入 IP（默认 192.168.0.10）、端口（默认 5000，需按 CH9120 实际配置填）
- 已验证：`execState=1`，无断链，框图渲染正常。

寄存器参考（手册第 6.3 节）：
- 输入寄存器 100(0x64) 电压回读、101(0x65) 电流回读
- 106(0x6A) 电压小数点、107(0x6B) 电流小数点
- 保持寄存器 149(0x95) 电压设定、150(0x96) 电流设定

---

## 复现

```bash
cd 硬件通讯VI
python gen_429_read.py     # 429（AIXML 源）
python gen_can_read.py     # CAN（AIXML 源）
python gen_power_read.py   # 电源
```

429/CAN 的 VI 生成时用 grpc backend（中文端子名只有 grpc 能正确读），且必须放在各自驱动 VI 同目录。

## 环境限制说明

本机 LabVIEW 打开两个厂商示例都报 `eBad`，错误详情："必须使用 LabVIEW 完整版开发系统才可以解决该错误"，并列出多条 `CHR429.lvlib` / `CANX2.lvlib` 的"断开的依赖关系"。这是厂商驱动库与本机 LabVIEW 版本不匹配，不是生成 VI 的问题。要实际运行，请在装了完整版 LabVIEW 且装好厂商驱动的机器上使用。
