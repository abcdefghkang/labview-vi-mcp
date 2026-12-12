# -*- coding: utf-8 -*-
"""把重建结果画成对比图：原始几何框 vs 重建后实际框（位置对齐、尺寸差异可见）。"""
import csv
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')
CSV = r'C:\Users\heiyashi\AppData\Local\Temp\lvread\objidx\panel_rebuild_calib.csv'
OUT = r'C:\Users\heiyashi\Desktop\161\产品测控软件\calib面板重建对比.html'


def main():
    rows = list(csv.DictReader(io.open(CSV, encoding='utf-8-sig')))
    xs, ys = [], []
    for r in rows:
        xs += [int(r['x']), int(r['x']) + int(r['w'])]
        ys += [int(r['y']), int(r['y']) + int(r['h'])]
    minx, miny = min(xs) - 20, min(ys) - 20
    maxx, maxy = max(xs) + 20, max(ys) + 20
    W, H = maxx - minx, maxy - miny

    def rects(which):
        out = []
        for r in rows:
            if not r['placed']:
                continue
            x, y, w, h = int(r['x']), int(r['y']), int(r['w']), int(r['h'])
            if which == 'actual' and r['got']:
                l, t, rr, b = (int(v) for v in r['got'].split(','))
                x, y, w, h = l, t, rr - l, b - t
            color = '#4ea1ff' if which == 'orig' else '#39d3a0'
            dash = ' stroke-dasharray="4 3"' if which == 'orig' else ''
            label = (r['label'] or '')[:14]
            out.append(
                '<rect x="%d" y="%d" width="%d" height="%d" rx="2" fill="none" '
                'stroke="%s" stroke-width="1.2"%s/>'
                '<text x="%d" y="%d" font-size="9" fill="%s">%s</text>' % (
                    x - minx, y - miny, max(1, w), max(1, h), color, dash,
                    x - minx + 2, y - miny + 10, color, label))
        return '\n'.join(out)

    html = '''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>calib 面板重建对比</title>
<style>
body{margin:0;background:#0f1216;color:#dbe3ec;font:14px/1.7 -apple-system,"Microsoft YaHei",sans-serif}
main{max-width:1200px;margin:0 auto;padding:32px 36px 80px}
h1{font-size:22px;margin:0 0 4px}.sub{color:#8b9bb0;font-size:13px}
h2{font-size:16px;margin:30px 0 6px;padding-left:10px;border-left:3px solid #4ea1ff}
table{width:100%;border-collapse:collapse;margin:10px 0;font-size:12.6px;background:#1a2029}
th,td{border:1px solid #26303c;padding:5px 9px}th{background:#1e2632;text-align:left}
.ok{color:#39d3a0;font-weight:600}.bad{color:#ff6b7a;font-weight:600}
.box{background:#12171d;border:1px solid #26303c;border-radius:8px;padding:8px;overflow:auto}
.legend{font-size:12.4px;color:#8b9bb0;margin:6px 0}
.k{display:inline-block;width:10px;height:10px;border:1px solid;margin-right:5px;vertical-align:middle}
</style></head><body><main>
<h1>calib 面板重建对比（真实工程 → Scripting 重建）</h1>
<div class="sub">数据源：原工程还原_数据/10_前面板几何/calib_manifest.json（51 个元素）｜重建：LabVIEW 2018 VI Scripting</div>
<h2>结果</h2>
<table><tr><th>指标</th><th>结果</th><th>说明</th></tr>
<tr><td>元素总数</td><td>51</td><td>stdString 16 / stdBool 15 / stdClust 6 / stdNum 6 / indArr 2 / stdGraph 2 / table 2 / slide 1 / tab 1</td></tr>
<tr><td>放置成功</td><td class="ok">49 / 51</td><td>失败的 2 个是数组指示器（找不到对应 style）</td></tr>
<tr><td>位置零误差（x,y）</td><td class="ok">49 / 49</td><td>逐控件比对 Bounds Rect，完全一致</td></tr>
<tr><td>尺寸零误差（w,h）</td><td class="bad">0 / 49</td><td><b>2018 的 Scripting 不能写尺寸</b>（Bounds/Size/Style 均不可写），只能保持新建默认尺寸</td></tr>
</table>
<div class="legend"><span class="k" style="border-color:#4ea1ff;border-style:dashed"></span>原始几何（虚线）　
<span class="k" style="border-color:#39d3a0"></span>重建后实际（实线）　位置完全重合，尺寸差异直接可见</div>
<h2>叠加图</h2>
<div class="box"><svg width="@@W@@" height="@@H@@" viewBox="0 0 @@W@@ @@H@@">
<rect x="0" y="0" width="@@W@@" height="@@H@@" fill="#0b0f14"/>
@@ORIG@@
@@ACT@@
</svg></div>
<h2>结论</h2>
<ul>
<li><b>位置可以像素级复刻</b>：51 个元素里能映射的 49 个，坐标零误差。</li>
<li><b>尺寸不行</b>：2018 的 VI Scripting 没有可写的尺寸属性（<code>Control.Size</code> 不存在，<code>Bounds</code>/<code>Bounds Rect</code>/<code>Style</code> 写入报 error 1）。</li>
<li>因此“像素级重建面板”要两条腿：<b>Scripting 定位置</b> + <b>FPHb/XML 文件级改尺寸</b>（R34 已验证可行）。</li>
</ul>
</main></body></html>'''
    html = (html.replace('@@W@@', str(W)).replace('@@H@@', str(H))
            .replace('@@ORIG@@', rects('orig')).replace('@@ACT@@', rects('actual')))

    io.open(OUT, 'w', encoding='utf-8').write(html)
    print('written', OUT, len(html), 'bytes; canvas %dx%d; rows=%d' % (W, H, len(rows)))


if __name__ == '__main__':
    main()
