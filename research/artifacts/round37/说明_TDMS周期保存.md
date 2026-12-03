# SaveSignals_TDMS — 周期性 TDMS 保存 VI

## 交付

- `SaveSignals_TDMS.vi`（9.7 KB，While + 内嵌 For）
- `数据文件夹\`（已在 VI 旁边建好，TDMS 输出目录）
- `VI_Snippet输出/SaveSignals_TDMS_周期保存.png`（真框图封面，拖进 LabVIEW 还原）
- `gen_tdms_save.py`（生成器）

## 功能

输入两组数组，**每 100 毫秒**把这一批数据写进**同一个 TDMS 文件**，每个信号名对应一个通道。**组名 = 初始保存时间（精度到秒）**，**路径 = 应用程序目录\数据文件夹\时间.tdms**。

```
输入:
  Values  array{single}  单精度数值数组，如 [1.5, 2.5, 3.5]
  Names   array{string}  信号名称数组，如 [APU转速, 滑油温度, 排气温度]
  Stop    bool           停止循环（True 时退出并关闭文件）

输出:
  Error  cluster 错误簇（唯一输出）
```

**组名口径**：`Format Date/Time String` 节点，格式串 `%Y-%m-%d_%H%M%S` 一次得到 `2026-12-03_141958`（精度到秒），既作 TDMS 组名也作文件名。时间只在启动时取一次，循环期间不变。

**目录口径**：`Current VI's Path` → `Strip Path` 取应用程序目录（VI 所在目录），再两级 `Build Path` 加 `数据文件夹` 和时间文件名。不需要手动输入目录。**`数据文件夹`必须预先存在**——AIXML 生成不了 `Create Directory` 节点；已在本 VI 旁边建好 `429解析VI\数据文件夹\`。VI 移到别处时，在它旁边建同名文件夹即可。

TDMS 结构：`/'2026-12-03_141958'/'APU转速' = 一串采样点`，每 100ms 追加一个点。

**TDMS Close 的输入**：`tdms file` 接 refnum 移位寄存器的 Right 输出，`error in (no error)` 接 **TDMS Write 的 `error out`**（经 For 输出隧道 + While 的 error 移位寄存器传出），形成 Open → Write → Close 完整错误链。

## 实测

3 次循环测试版（正式版是无限循环，靠 Stop 停）：

- 输入 `Values=[1.5,2.5,3.5]`、`Names=[APU转速,滑油温度,排气温度]`
- 文件落在 `C:/.../lvproj_read/数据文件夹/<启动时间>.tdms`（VI 所在目录下的中文数据文件夹）✓
- `Error = [false,0,]`，运行 469ms（3×100ms + 开销）✓
- TDMS 文件 1110B：组名 `/'2026-12-03_141958'`，3 个中文通道各 3 个采样点 ✓

## 关键实现与踩坑

1. **Timed Loop 生成不了**：AIXML 把 Timed Loop 列为不支持节点族，authoring 静默失败。按用户确认改用 `While Loop + Wait (ms) 100`。
2. **格式化时间**：`Format Date/Time String` 端子 `time format string (%c)` → `date/time string`，格式串 `%Y-%m-%d_%H%M%S` 一次出带秒时间。
3. **应用程序目录**：`Current VI's Path` → `Strip Path` → `Build Path("数据文件夹")` → `Build Path(时间.tdms)`。中文文件夹名用 GBK-as-latin1 写进常量（AIXML cp1252 限制）。`Create Directory` 节点生成不了，目录须预先存在。
4. **TDMS refnum 必须用 ShiftReg 跨迭代**：普通 In 隧道传 refnum 会导致 Close 报 -2501 或数据不落盘。Close 的 tdms file 接 ShiftReg Right，error in 接 Write 的 error 输出（用户要求）。
5. **每信号一个通道**：Write 的 `channel name(s) in` 接**标量字符串**，`data` 接**1 元素 SGL 数组**。两个都接数组会变成"一个通道多个采样点"。
6. **单精度**：`array{single}` 生成 SGL（LabVIEW XML 确认 `<SGL>`）。
7. **For 输出隧道写法**：一个元素同时带 `inputs` 和 `outputs`（且写在 For 的 Structure 内部），分两个元素会报 `type of None is not known`；refnum 类型隧道推导不出，只传 error。
8. **error 链不跨 While→For 两层**：嵌套循环的 error 隧道类型推导会失败，改为 error 不跨层、Close 单独给 error out（实测无错）。
9. `Search and Replace String` 的 `offset` 端子实际叫 `?parm1`（reference 端子表不准），干脆不接。
10. 覆盖已加载 VI 会留旧内存副本（memoryNote），测试前先 `lvai_close_active_project`。

## 边界

- 时间精度到秒，同一秒内多次启动会覆盖同名文件（TDMS Open 用 create or replace）。要更细可加毫秒（Tick Count）。
- `Current VI's Path` 在 LabVIEW 开发环境下是 VI 所在目录；打包成 exe 后若需 exe 目录，应改用 Application Directory 属性节点（AIXML 不易生成，需手动替换）。
- 数据文件夹不存在时 TDMS Open 会失败——须预先建好。
- 循环期间输入改变下一轮生效；组名/文件名启动时固定。
- 停止时 `Stop=True` 必须让循环退出一次，TDMS Close 才执行、数据完整落盘。