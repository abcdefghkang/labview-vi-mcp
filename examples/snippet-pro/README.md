# VI Snippet Pro — PNG 代码包 + 依赖闭包

把 LabVIEW 框图打包成 PNG（官方 VI Snippet 格式），并解决官方"不含子VI、拖入满屏 `?`"的限制。

详见 `research/35-vi-snippet-png-code-and-dependency-closure.md`。

## 两个脚本

### `vi_snippet.py` — 基础 niVI 工具

官方 VI Snippet 的 `niVI` chunk 就是一个完整 `.vi` 的字节流。本脚本直接读写这个 chunk：

```bash
python vi_snippet.py inspect <png>                       # 列出 PNG 所有 chunk（含 CRC 校验）
python vi_snippet.py pack <封面.png> <vi> <输出.png>      # 把 VI 嵌入 PNG
python vi_snippet.py unpack <png> <输出.vi>               # 从 PNG 提取 VI
python vi_snippet.py make <vi> <输出.png>                 # 生成占位封面 + 嵌入（需 PIL）
```

实测：unpack 出的 VI 与原文件字节一致；从 PNG 提取的 VI 在 LabVIEW 里可运行；
生成的 snippet PNG 被拖入 LabVIEW 后代码成功还原。

### `vi_snippet_pro.py` — 依赖闭包打包/恢复

新增 `viDP` chunk（自定义 ancillary），装一个 zip：主 VI 的递归依赖闭包。

```bash
python vi_snippet_pro.py deps <主VI> <工程根>             # 列依赖闭包（诊断 `?` 用）
python vi_snippet_pro.py packdeps <封面.png> <主VI> <工程根> <输出.png>
python vi_snippet_pro.py restore <png> <目标目录>         # 释放依赖
python vi_snippet_pro.py inspect <png>                    # 列 chunk（含 tEXt 元数据）
```

依赖发现原理：LabVIEW 把子VI名存成 GBK/UTF-8 明文在 VI 二进制里，正则扫描 + 递归闭包。
`采集控制.vi` 实测：41 文件、7 层。NI 内置 VI（DAQmx 等）不打包——目标机器自带。

## 实测证据

| 样例 | 内容 | 结果 |
|---|---|---|
| 单 VI snippet | RT_Core_Lite.vi（5796B） | PNG→VI 字节一致；LabVIEW 跑通（7→7） |
| 依赖包 snippet | 采集控制.vi + 41 依赖（1.1MB） | restore 后 LabVIEW 渲染 12 帧，`?` 全消失 |
| 整工程 snippet | 下位机 117 文件（3.5MB） | 一个 PNG 装下整个工程，restore 完整 |

## 边界

- 官方 snippet 不含子VI；本方案靠 `viDP` + `restore` 补齐，需保证依赖在 LabVIEW 搜索路径里
- 不要用图像编辑器保存 PNG（会删 `niVI`/`viDP` chunk，官方限制同样适用）
- 配置 CSV/INI 是运行时数据，不在依赖闭包里（整工程包除外）
- 共享变量网络绑定需在目标机重新部署
- 一个 PNG 一个入口 VI；多主 VI 未验证

## 诊断口诀

拖入后看到 `?` → `deps` 查闭包 → `packdeps` 重打 → `restore` 补齐。
