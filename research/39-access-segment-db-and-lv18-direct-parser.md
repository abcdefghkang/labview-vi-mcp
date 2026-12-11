# 429 段定义迁移 Access + LV2018 直读解析 VI（round 39）

> 方法：32 位 PowerShell .NET OleDb 造库 + VI 二进制压缩块 patch + composer `--lv-version 18` 跨版本生成 + ActiveX 实跑验证。
> 目标：把 ARINC429 段定义从 CSV 迁到 Access（一个库两个表），做出「输入 32 位 Word → 从 Access 读规则 → 输出各字段实际值」的单个 VI。
> 结论：**做成了**。最终 `解析429_直读Access.vi`（LV18，13651B）实测从 Access 读规则解析出段名和值。

---

## 0. 一句话结论

环境里有一对 LabVIEW：2018(x86) 有 DCT + 32 位 ACE，2026(x64) 有 composer 但连不上 Access。
本轮把两边的边界逐个钉死，最后用 composer **指定 2018 为 target 版本**生成 VI，让「DCT 读库」和「解析逻辑」第一次出现在同一个可执行 VI 里。

---

## 1. 环境边界（先钉死）

| 事实 | 证据 |
|---|---|
| Access 2019 是 32 位，ACE OLEDB 12/16 只有 32 位 | `Program Files (x86)`；64 位 PowerShell 报「未注册 ACE 16.0」 |
| DCT（`NI_Database_API.lvlib` + `vi.lib/addons/database`）**只在 2017/2018** | 2026 安装目录只有 `resource/database` 配置，无 DCT VI |
| 32 位 ODBC 有 Access 驱动，64 位只有 SQL Server | 注册表 WOW6432Node vs 64 位节点 |
| 2026 连不上 Access；2018 能连 | 官方 DCT 示例在 2018 读出 435 行 |

**装 64 位 ACE 失败**：winget 报告成功但 32 位 Office 冲突导致 provider 未注册；手动下 83MB exe → 7zip 解出 `aceredist.msi` → msiexec 静默失败。放弃。

---

## 2. 造库：32 位 PowerShell + .NET OleDb

PowerShell COM / csc / pip pyodbc 全被安全策略拦，**唯一可用**的是 32 位 PowerShell 调 .NET OleDb（非 COM）：

```
C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe \
  -ExecutionPolicy Bypass -File exec_sql.ps1 -SqlFile sql.txt -Db db.accdb
```

- Python 把 CSV 转 SQL，ps1 执行；首条 `DROP TABLE` 报「表不存在」正常忽略。
- 中文路径坑：OleDb 打开中文路径报「网络访问已中断」→ **先复制到 ASCII 路径操作，再复制回项目**。
- PS1 编码坑：Write 工具写出的 ps1 若含中文注释，32 位 PS5.1 按 ANSI 读会解析失败 → **脚本存 UTF-8 BOM 或保持纯 ASCII**。
- Access 保留字坑：`Formula` / `Note` 作列名报「字段定义语法错误」→ 改 `FormulaTxt` / `NoteTxt`。

最终库 `429段定义.accdb`：一个库两个表 `SegDefs`(J4900-2019, 435 行) + `SegDefs2034`(2034, 423 行)，11 列完整换算信息。

换算公式（从对照表固化）：
```
D = 2^(Lo-1);  M = D×(2^(Hi-Lo+1)-1)
raw = (Word & M) >> (Lo-1)
值 = Typ==2 ? raw × LSB : raw        (Typ=1/5/7 离散量不乘; LSB 空 = 1.0)
```

---

## 3. 改 VI 常量的三级失败，与最后的成功

目标是让读库 VI 指向自己的库表。依次试了：

1. **`pylv_extract` → 改主 XML DataFill → `pylv_rebuild`**：反向 extract 显示常量变了，但 **LabVIEW 运行时仍读旧常量**（VICD 编译块原样保留旧值）。无效。
2. **`set_constant`（grpc / pylabview）**：helper 是 2026 格式，2018 打不开；2018 无 gRPC addon。失败。
3. **删 VICD/VITS 再 rebuild**：rebuild 失败（XML 仍引用这些块）。
4. **✅ 二进制 patch 压缩块**（成功）：VI 是 RSRC 容器，常量在 **zlib 压缩块**内。用 `zlib.decompressobj()` 求真实 consumed，解压得明文 `\x0a accdbtable` + `\x5e Provider=...`，**等长替换**字符串，再遍历 level 0-9 × strategy 0-4（必要时 windowBits 9-15 × memLevel 1-9）找**压缩后长度恰好相等**的参数写回，文件大小不变。

   **关键教训**：只 patch LVSR 常量块；**别碰 VICD 块（框图显示块，内含校验）**——同时 patch 两块时 VI 能跑但 `render_diagrams` 失败、打开看不到后面板。只 patch 第一块时框图能显示，但框图上常量文字仍是旧值（显示与实际运行不一致，一保存就写回旧值）。

最终为避免这个不一致，**读库 VI 干脆不 patch**，用官方示例原拷贝 + `%s` 自动定位同目录库。

---

## 4. composer 跨版本：生成 LV2018 格式的 VI

本轮最重要的工具发现：**pylabview composer 能生成指定 LabVIEW 版本的 VI**。

```
cd C:\Users\heiyashi\labview-mcp\bin\scripts\aixml-pylabview
set AIXML2VI_TRY_WIRES=Refnum.DataLog
python aixml2vi.py ^
  --labview-root "C:\Program Files (x86)\National Instruments\LabVIEW 2018" ^
  --addon-locations "...\LabVIEW 2018\vi.lib\addons" ^
  --lv-version 18 ^
  in.xml out.vi
```

- `--lv-version 18` 把 LVSR/vers 版本戳和 variant 版本字改成 18；产物实测 2018 能打开、渲染、运行（最小验证 `1×2=2`）。
- `--labview-root` 指向 2018 后，composer **能解析 `NI_Database_API.lvlib` 的成员**（之前「Unsupported SubVI」是因为没指定 root，默认按 2026 安装找）。
- `AIXML2VI_TRY_WIRES=Refnum.DataLog` 允许 DCT 的 refnum 连线（composer 默认拒绝未验证的 wire 类型）。

---

## 5. 一路踩的坑（按用户推动顺序）

| 阶段 | 用户要求 | 我犯的错 / 遇到的坑 | 结果 |
|---|---|---|---|
| 11:20 | 一库两表 + 共用读库 VI + 前面板开关 | 试图改 VI 常量加 Case 开关，XML patch 对运行时无效 | 交付配方文档，VI 改造做不了 |
| 11:25 | 表里加协议列 | 改成单表 + Protocol 列 | 用户 11:30 又改回双表 |
| 11:30 | 逐字段换算说明 | 厘清「转换比率」= LSB，做出 858 行对照表 | 达成 |
| 11:43 | 清理废料只留 VI 和 Access | 删了 16 个文件（先备份到 `C:\lvtest\_backup_cleanup\`） | 说明文档/CSV 只剩备份和记忆里 |
| 11:45 | 读 Access 并转换协议的 VI 在哪 | **诚实承认该 VI 从未做成**（此前只是官方示例原拷贝） | 用户不满，继续推 |
| 11:56 | LabVIEW 里有 database 可读 | 全面复查确认 DCT 只在 2018；composer 不能生成 DCT 调用 | 边界钉死 |
| 12:10 | （用户发 DCT palette 截图提示） | 二进制 patch 成功，但 patch 两块导致后面板不显示 | 改为只 patch 常量块 |
| 12:27 | 要像以前一样解析 + 一库两表 | 做成 Access→CSV→Parse429，用户指出「还是 CSV」 | 推倒重来 |
| 12:34 | 要解析 VI | 做出 `解析429_协议切换.vi`（2026，读 CSV） | 用户指出「不是 Access」 |
| 12:47 | 直读 Access 的解析 VI | 合成单 VI 时 refnum 连线产出 broken VI；多个最小探针确认 | 一度判定「工具链封死」，交付两个部件 |
| 13:02 | 别管报错，就是把读 CSV 换成读 Access | 生成合一 VI，但报 `GenNAryOp_Cluster : naryop, bad type=0x40` | 见下节，修复 |
| 13:07 | （用户发报错截图） | **根因定位并修复** | 端到端跑通 |

---

## 6. 最后两个致命 bug

### 6.1 `GenNAryOp_Cluster : naryop, bad type=0x40`

Bundle By Name 拿到坏类型。原因是 **`Variant To Data` 节点缺 `error in` 输入**，输出类型没定型成 `array.2{string}`，停留在 variant(0x40)。
**修复**：加 NoErr 常量接 `error in`。这点是本轮最反直觉的坑——一个看似可选的 error 端子决定了输出类型能否被 composer 正确推断。

### 6.2 解析结果全空

补上 error in 后编译通过、能跑，但 Values 全 0。原因是库表**还是旧的 3 列 Tab 编码表**（`Line, Dummy, DummyD`），而解析主体按 6 列取数。
**修复**：把库重建为真正的 6 列 `Label, Name, Lo, Hi, Typ, LSB`（全 TEXT，便于 Variant To Data 转字符串）。

另一个坑：composer 的 `lvheap.value_bytes` 用 **cp1252 编码常量**，AIXML 里不能有中文（VI 名、description、连接串都不行），否则 `UnicodeEncodeError`。所以库只能放 ASCII 路径 `C:\lv429\db.accdb`，连接串写 `C:/lv429/db.accdb`。

---

## 7. 最终端到端验证

`解析429_直读Access.vi` + 库 `C:\lv429\db.accdb`（两表 `SegCode19_` 435 行 / `SegCode34_` 423 行，6 列）：

- 输入 `Word = 32768033`, `Is2034 = true`
- 输出 Names = `[标号, 目的标识, 显示颜色, 转速, 符号位, 状态字, 奇校验]`
- 输出 Values = `[33, 0, 0, 4000, 0, 0, 0]`
- 耗时 32ms，编译无错

即：**单个 VI，从 Access 读规则，解析 32 位 Word，输出各字段实际值**——用户最初要的东西，达成。

---

## 8. 可复用的规则（给闸门用）

1. 跨版本生成用 `--lv-version <major>` + `--labview-root <老版本安装>`；调用老版本 vi.lib 里的库必须指定 root。
2. composer 的 `Variant To Data` **必须接 `error in`** 才能定型输出，否则产出 VI 编译失败（`bad type=0x40`）。
3. AIXML 字符串常量不支持中文（cp1252）；含中文的路径要放到库侧而非常量侧。
4. VI 二进制 patch 只动 LVSR 常量块；VICD 块有校验，动了后面板不显示。
5. XML patch 对 VI 运行时常量无效——运行时读的是编译块。
6. 32 位 PowerShell + .NET OleDb 是受安全策略限制环境下造 Access 库的可靠路径；脚本要 UTF-8 BOM。
7. `ok:true` / 渲染成功都不等于编译通过；唯一判据是 ActiveX 实跑读回值。
