# Round 45 · 用真实工程几何重建一个主面板（calib，51 元素）

> 用户要求：“拿真实数据给我搞出来一个看看”。
> 取原工程 `10_前面板几何/calib_manifest.json`（校准面板，51 个元素），用 VI Scripting 按原始像素坐标重建，
> 再逐控件回读比对。结论很干脆：**位置 49/49 零误差，尺寸 0/49——Scripting 不能写尺寸**。

---

## 0. 结果

| 指标 | 结果 | 说明 |
|---|---|---|
| 元素总数 | 51 | stdString 16 / stdBool 15 / stdClust 6 / stdNum 6 / indArr 2 / stdGraph 2 / table 2 / slide 1 / tab 1 |
| 放置成功 | **49 / 51** | 失败 2 个是数组指示器（无对应 style） |
| 位置零误差（x,y） | **49 / 49** | 逐控件读 `Bounds Rect` 比对，完全一致 |
| 尺寸零误差（w,h） | **0 / 49** | 2018 无任何可写尺寸属性 |
| 产物 | `Rebuild_calib.vi` 14 905 B | 可直接在 LabVIEW 2018 打开看 |

## 1. style 映射（实测可用）

| manifest cls | 实际 style 名 | 备注 |
|---|---|---|
| stdNum | `Numeric Control (modern)` | 方向未知，统一按输入控件 |
| stdString | `String Control (modern)` | |
| stdBool | `Push Button` | 也可能是 LED，需按文本/属性区分 |
| stdClust | `Cluster (modern)` | |
| stdGraph | `Waveform Graph (modern)` | |
| tableControl | `Table (modern)` | |
| tabControl | `Tab Control (modern)` | |
| stdSlide | `Slide Switch` | manifest 里是“进度条”，语义接近 |
| indArr | — | 数组指示器没有直接 style，需“数组壳 + 内部指示器”两步 |

## 2. 三条硬结论（都是本轮踩出来的）

1. **`Control.Position` 只接受 2 元组**
   传 `(x, y, r, b)` 不报错，但控件会被**重置到 (0,0)** 并恢复默认尺寸——这是最隐蔽的坑。
2. **尺寸不可写**
   `Control.Size` 不存在（close names 只有 `Style`），`Bounds` / `Bounds Rect` / `Style` 写入全报 error 1。
   回读没问题（`Bounds Rect` 返回 `(l,t,r,b)`，`Bounds` 返回 `(w,h)`），就是不能写。
3. **因此“像素级重建”必须两条腿**
   Scripting 负责**定位**（49/49 零误差），尺寸交给 **FPHb/XML 文件级编辑**（R34 已验证可改面板几何）。
   单靠 Scripting 只能得到“位置对、尺寸是默认值”的面板。

## 3. 复现

```powershell
python tools/rebuild_panel.py        # 51 元素 → Rebuild_calib.vi + panel_rebuild_calib.csv
python tools/gen_panel_preview.py    # 生成叠加对比图（原始虚线 / 重建实线）
```

`panel_rebuild_calib.csv` 每行含：`cls,label,x,y,w,h,style,placed,got,err`，
其中 `err` 形如 `位置x,位置y|尺寸w,尺寸h`，可直接看出哪一维对不上。

## 4. 交付物

- `data/panel_rebuild_calib.csv`：51 行逐元素结果
- `examples/rebuild/Rebuild_calib.vi`：重建出的面板
- `tools/rebuild_panel.py`、`tools/gen_panel_preview.py`、`tools/probe_bounds.py`

## 5. 下一步

1. 尺寸补齐：把 `Bounds Rect` 的四个值写成 FPHb XML 的对应字段，做“Scripting 定位 + XML 改尺寸”的合并流程。
2. 数组指示器：用“Array 容器 + 内部 Numeric Indicator”两步建，补上本轮 2 个缺口。
3. stdBool 语义：按 `text` 与 FPHb 的 `partID` 区分按钮/LED/开关，避免全建成 `Push Button`。
