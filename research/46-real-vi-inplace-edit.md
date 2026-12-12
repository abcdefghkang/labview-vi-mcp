# Round 46 · 真实 VI 就地修改：能力边界与尺寸天花板

> 目标：不再“从零重建面板”，而是在**真实工程 VI 的副本上就地改**，验证改完能落盘、能重开、不损坏。
> 样本：`上位机程序/测试操作/系统校准(APSC).vi`（708 486 B，84 个前面板控件，94 个嵌套结构）。
> 结论：**面板可改、框图可加节点与连线、保存后重开有效**；但**控件尺寸在 2018 上不可控**，这是天花板。

---

## 1. 能力矩阵（全部在真实 VI 副本上实测）

| # | 操作 | 结果 | 证据 |
|---|---|---|---|
| 1 | 读全量控件（类名/标签/矩形） | ✅ 84 个 | `dump_real_panel.py` |
| 2 | 移动控件 | ✅ (816,538)→(900,640) | 重开复读一致 |
| 3 | 改 **Label** 文本 | ✅ | 但界面不显示（见 §3） |
| 4 | 改 **Caption** 文本 | ⚠️ 部分 | `退出` 写成功但重开读回 False |
| 5 | 改标签颜色 | ✅ `TextColors=[200]` | 无报错 |
| 6 | 新增控件 | ✅ | 控件数 84→85 |
| 7 | 删除对象 | ⚠️ 1055 | 部分对象不可删（终端、结构成员） |
| 8 | 框图上加 `Add` 节点 | ✅ (200,700) | 端子 `x+y / y / x` |
| 9 | 连 3 根线 | ✅ | 线数 1354 保持 |
| 10 | 保存 | ✅ 708 486 → 589 605 B | 见 §4 |
| 11 | 重开验证 | ✅ 85 控件、新标签在、旧标签消失 | 两次独立会话 |
| 12 | 清空整个框图后重建 | ❌ 1055 + 1026 | 见 §5 |

## 2. 五个关键 API（照抄即可）

```python
# 控件集合（target=0 前面板，1 框图）
refs = s.find(vi_path, 'Control', 0)

# 三个属性分属不同对象，不能混
label  = s.prop_get('Text', 'Text', s.prop_get('Control', 'Label',   ref))
caption= s.prop_get('Text', 'Text', s.prop_get('Control', 'Caption', ref))
rect   = s.prop_get('Control', 'Bounds Rect', ref)      # (l, t, r, b)

# 连线
s.method('Terminal', 'Connect Wire', dest_term, **{'Wire Source': src_term, 'Auto Route? (F)': True})

# 加节点
node = s.new_object(s.diagram(path), 'Add', (200, 700))
```

## 3. Label 不等于界面上看到的文字
- 界面显示 **Caption**（若 Caption Visible），否则显示 **Label**。
- `Control.Caption Visible` 属性**不存在**（报 `no such property`），所以无法用脚本切换。
- 因此“改文字”要**先判定这个控件当前显示的是哪个**：读 Caption 文本，若非空且与界面一致就改 Caption，否则改 Label。
- 实测 `退出` 的 Caption 改写后重开读回 False → 该 VI 里按钮显示的可能仍是 Label，需要按控件逐个判定。

## 4. 保存会改变文件体积
708 486 B → 589 605 B（−119 KB）。LabVIEW 保存时重写资源块、清理旧版残留。
**不影响**：控件数、标签、位置、连线数（1354）、节点数（733）。
**注意**：只改副本，原件不要覆盖。

## 5. 事件驱动的顶层 VI 不能被“清空重建”
`系统校准(APSC).vi` 有 **94 个嵌套结构**。尝试 `find('Structure')` 后批量删除：
```
删除失败: LabVIEW error 1055 (Delete_18.vi 中的调用节点)
后续 traverse: 1026（VI 引用失效）
保存: 0x402 VI 引用无效
```
原因：这些结构互相引用、部分成员不可独立删除；删坏后 VI 引用失效，保存必然失败。
**正确做法**：逐个结构定位后小步修改，绝不清空重建。

## 6. 尺寸天花板（2018）
| 尝试 | 结果 |
|---|---|
| `Control.Bounds` / `Bounds Rect` / `Size` 写入 | error 1（只读） |
| `Control.Size:Width/Height` | 仅 `String` / `Table` 有 |
| `Numeric.Height` | error 1 |
| `new_object(..., bounds=(w,h))` | **只对宽度生效**；classic 数字控件高度固定 54 |
| `Numeric.Text Width`（2018） | no such property（2026 上存在） |

结论：**宽度可控（`String/Table` 用 `Size:*`，2026 上 `Boolean/Graph/String/Slide` 用 `Width/Height`），高度不可控**。

## 7. 真值 vs 启发式：不要再信 `10_前面板几何/*.json`
| 项 | 启发式 manifest | Scripting 真值 |
|---|---|---|
| 控件数 | 51 | **84** |
| 标签可匹配 | 37/51 | — |
| 坐标一致 | **6/37（16%）** | — |

负坐标（如 `信号量选择` 的 −105,36）是 **Cluster 内子控件的相对坐标**，必须“先建容器再放子控件”，平铺到面板上必然重叠。

## 8. 复现脚本
- `tools/dump_real_panel.py` —— 读真值（类名/标签/矩形）→ JSON
- `tools/edit_apsc_demo.py` —— 加 Add + 新增指示器 + 连线 + 改标签 + 保存 + 重开验证
- `tools/edit_apsc_pretty.py` —— classic 风格 + 对齐位置 + 宽度反解
- `tools/rebuild_panel4.py` —— 用真值 + `bounds` 重建（84→74 可放置，位置 68/74，宽 30/74，高 0/74）

## 9. 对“重构这个项目”的直接含义
1. **不要重建面板**：以原 VI 为底就地改，界面天然 100% 保真。
2. **不要清空复杂 VI 的框图**：按结构小步改。
3. **要精简封装**：删子 VI 调用、合并层级，必须在**每个调用点**确认没人引用后再删，且删完立即验证可加载。
4. **尺寸不可控**：任何“新做界面”的需求，要么照抄原控件（复制而非新建），要么换栈（C#/WPF）实现。
