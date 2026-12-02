# 35 — Round 35：VI Snippet 的 PNG 代码深潜 + 依赖闭包打包（整工程装进一个 PNG）

> 标注惯例：【实测】= 本机一手测量数据；【经验】= 通用工程结论；【外部】= 官方/权威资料。
> 环境：LabVIEW 2026 26.3.1f1 中文版 + LabVIEWMCP 2.3.1（pylabview/ActiveX 路线）。
> 场景：一个真实 PXIe 测控工程改造；本轮产物在
> `examples/snippet-pro/`（工具）+ 工作区 `VI_Snippet输出/`（实测 PNG）。

LabVIEW 2009 起原生支持 **VI Snippet**：把框图存成 PNG，拖回框图还原成代码。
本轮做了三件事：(1) 从权威资料 + 用户实测确认 `niVI` chunk 格式；
(2) 用 Python 自己构造/解析 `niVI`，实现**整 VI ↔ PNG 字节级无损**；
(3) 新增自定义 `viDP` chunk 打包**递归依赖闭包**——解决官方 snippet "不含子VI、拖入满屏 `?`" 的硬限制，
并把整个 117 文件工程装进一个 PNG。

---

## 1. 官方 VI Snippet 的格式与边界【外部 + 实测】

### 1.1 权威资料结论

- NI 文档：Edit → Create Snippet from Selection 存 PNG；拖到框图导入。
- LabVIEW Wiki：代码存在 PNG 的 **`niVI`** chunk，内容是
  "a filestream representing a VI"（一个完整 VI 的字节流）。
- chunk 名大小写有语义：`n`=ancillary、`i`=private、`V`=reserved(必须大写)、
  `I`=unsafe-to-copy —— 图像编辑软件改图时会删掉该 chunk（防恶意 snippet）。
- **硬限制**：只含选中的代码片段，**不含子VI**（子VI 必须在目标机器存在，否则断链）。

### 1.2 本轮实测

- `--palette "Create Snippet"` → 无匹配（1666 个 palette VI 里没有）——
  【实测】Create Snippet 是**纯 GUI 菜单操作，没有 VI Server / palette 接口**，无法脚本调用。
- 用户把 `采集控制_snippet.png` 拖入 LabVIEW：代码框架（Message Case、Acquire、Logging 帧）
  完整还原，但**满屏 `?`**——正是官方"不含子VI"限制的直接体现。

---

## 2. 自己构造 niVI：整 VI ↔ PNG 字节级无损【实测】

`vi_snippet.py` 实现了 PNG chunk 的读写（纯标准库，struct + zlib.crc32）：

```python
def make_chunk(ct, data):
    return (struct.pack('>I', len(data)) + ct + data
            + struct.pack('>I', zlib.crc32(ct + data) & 0xffffffff))
```

`niVI` chunk 插在 **IEND 之前**；CRC 对 `type+data` 计算；data 直接是 `.vi` 文件字节流。

验证链：
1. 把 `RT_Core_Lite.vi`（5796B）嵌进 PNG → chunk CRC=OK、VI 头 `RSRC`
2. `unpack` 出来的 .vi 与原文件**字节完全一致**（diff=0）
3. 【实测】从 PNG 提取的 VI 在 LabVIEW ActiveX 里实跑：
   Sample Limit=7 → Samples Taken=7
4. 【实测·用户】生成的 `采集控制_snippet.png` 被用户拖入 LabVIEW，代码成功还原——
   **证明自己构造的 niVI chunk 与官方格式兼容**

> 【经验】PNG ancillary chunk 是"把 LabVIEW 对象塞进通用图片格式"的可靠容器：
> 标准图像软件照常显示，LabVIEW 认 chunk 里的代码。

---

## 3. 依赖闭包：解决 `?` 断链【实测】

### 3.1 依赖发现方法

【实测】LabVIEW 把子VI名存成 **GBK/UTF-8 明文**在 VI 二进制里，可直接正则扫：

```python
PAT = re.compile(rb'[\x20-\x7e\x80-\xff]{2,80}\.(vi|ctl|llb|lvlib)', re.I)
```

递归闭包：建工程内文件索引 → 扫每个 VI 的引用名 → 命中索引的入队 → 直到收敛。
`采集控制.vi` 的结果：**41 个文件、7 层深**：

| 层 | 关键依赖 |
|---|---|
| 1 | `AI任务批量配置.vi`、`AI批量采集.vi`、`AI批量滤波.vi`、`03.Dequeue/Enqueue Message.vi`、`Formula.llb`、`系统支持.llb`、`共享变量库.lvlib`、`01.All Message Queues.ctl` |
| 2-3 | `AI任务配置.vi`、`Action Config Ini.vi`、`01.Message Cluster.ctl` |
| 4-7 | `Read SysConfig Ini.vi`、`Str To DBL.vi`、`Obtain File Path/Absolute/Relative Path.vi` |

另有 120 个"未解析"名字：NI 内置（DAQmx、Error Cluster）和 LLB 内部 VI——
目标机器的 LabVIEW 安装里本来就有，**不需要打包**。
【经验】这是"系统依赖 vs 工程依赖"的分界线：只打包工程内文件。

### 3.2 viDP chunk：把依赖装进同一个 PNG

自定义 **`viDP`** chunk（ancillary），data 是一个 zip：所有依赖 VI 按相对工程根的路径存放，
加 `_MANIFEST.txt` 清单。`vi_snippet_pro.py` 提供：

```bash
python vi_snippet_pro.py deps <主VI> <工程根>          # 列依赖闭包
python vi_snippet_pro.py packdeps <封面.png> <主VI> <工程根> <输出.png>
python vi_snippet_pro.py restore <png> <目标目录>       # 释放依赖
python vi_snippet_pro.py inspect <png>                  # 列 chunk + CRC
```

### 3.3 断链恢复实证【实测】

`采集控制_完整依赖_snippet.png`（1.1MB）：

| 项 | 结果 |
|---|---|
| chunks | IHDR + 7×IDAT + niVI(134936B) + viDP(919938B) + IEND，CRC 全 OK |
| niVI 提取 | 与主 VI 字节一致 |
| viDP restore | 释放 41 文件，按原目录结构 |
| LabVIEW 打开 | No Error |
| 框图渲染 | 12 帧（与原 VI 一致），**`?` 全部消失** |

恢复前后同帧对比：
- 前：`?AI?`、`?公式解析?`、`<Write AI & DI & Symmet>`?、`?Read Buffer?`
- 后：`AI` + 子VI图标、`公式解析` 子VI、`<Write AI & DI & Symmet>` 完整图标、`Read Buffer` 子VI

---

## 4. 扩展探索【实测】

### 4.1 整工程打包

把整个下位机工程（117 文件，含配置 CSV/INI、两个 LLB、rtexe）zip 后塞进 `viDP`：
`下位机整工程_snippet.png` = **3,526,377B**（viDP 3,484,719B + niVI 21,606B + 图）。
restore 释放 117 文件，目录结构完整。
【经验】一个 PNG 可以同时是"主程序入口"（拖入读代码）和"整个工程的发行包"（restore 取全部文件）。

### 4.2 tEXt 元数据 chunk

PNG 标准 `tEXt` chunk（keyword\0text）可放人可读说明，资源管理器预览就能看到：
```
Title\0VI Snippet Pro: TCP Send.vi
MainVI: drag this PNG onto a LabVIEW block diagram
viDP: 24 dependency files - run "vi_snippet_pro.py restore" to extract
```
`packdeps` 现在自动写这个 chunk。

### 4.3 修复：无 manifest 的 zip

整工程包没有 `_MANIFEST.txt`（它是全目录 zip，不是依赖 zip），
`restore` 原来硬读 manifest 会 KeyError。已改为可选：无清单时提示
"整工程包，已按原目录结构释放"。

### 4.4 多 niVI chunk（未验证）

PNG 规范允许同名多 chunk，但 LabVIEW 拖入时取哪个未测。
【经验】不要依赖多主 VI——一个 PNG 一个入口 VI，其余文件走 viDP。

---

## 5. 能力边界与工程用法

| 能 | 不能 |
|---|---|
| 任意 VI ↔ PNG 字节级无损 | 让 snippet 自动带子VI（官方也不行，本方案靠 viDP + restore） |
| 递归依赖闭包打包/恢复 | 打包 NI 内置 VI（DAQmx 等，目标机器自带） |
| 整个工程塞进一个 PNG | 替代 Git（这是分发格式，不是版本控制） |
| tEXt 人可读元数据 | 跨 LabVIEW 版本保证（VI 是特定版本保存的） |
| 真框图当封面（所见即所得） | 配置 CSV/INI 自动加载（运行时数据要单独放，整工程包除外） |

**分发工作流**：
```
A: packdeps → 一个 PNG（主代码 + 全依赖/整工程）
B: 拖 PNG 到框图看代码 → restore 释放依赖 → 按目录结构摆放 → 编译运行
```

**注意**：
- 共享变量的网络绑定配置需在目标机重新部署
- 不要用图像编辑器保存（会删 niVI/viDP，官方限制同样适用）
- 依赖要放在 LabVIEW 搜索路径里（一般是主 VI 的相对目录结构）

---

## 6. 复用清单

| 文件 | 用途 |
|---|---|
| `examples/snippet-pro/vi_snippet.py` | 基础 niVI 工具：inspect/pack/unpack/make |
| `examples/snippet-pro/vi_snippet_pro.py` | 依赖工具：deps/packdeps/restore/inspect |
| `examples/snippet-pro/README.md` | 用法与实测记录 |
| 工作区 `VI_Snippet输出/*.png` | 实测样例（含整工程包） |

诊断口诀：**拖入后看到 `?` → 跑 `deps` 查闭包 → `packdeps` 重打 → `restore` 补齐**。
