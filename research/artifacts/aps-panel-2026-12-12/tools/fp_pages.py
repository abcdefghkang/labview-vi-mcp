# -*- coding: utf-8 -*-
"""按选项卡页导出控件（页内绝对坐标）。"""
import re, json, sys
import xml.etree.ElementTree as ET

def dec(t):
    if not t: return ''
    t=t.strip()
    if t.startswith('"') and t.endswith('"'): t=t[1:-1]
    if any('\u4e00'<=ch<='\u9fff' for ch in t): return t
    try: return t.encode('mac_roman').decode('gbk')
    except Exception: return t

def bounds(e):
    b=e.find('bounds')
    if b is None or not b.text: return None
    n=[int(x) for x in re.findall(r'-?\d+', b.text)]
    return n if len(n)==4 else None

def label_of(ddo):
    for te in ddo.iter('text'):
        if te.text and te.text.strip():
            s=dec(te.text)
            if s: return s
    return ''

def main(path,out):
    root=ET.parse(path).getroot()
    tabs=[e for e in root.iter() if e.get('class')=='tabControl']
    result=[]
    for ti,tc in enumerate(tabs):
        pages=[c for c in tc.iter() if c.get('class')=='page']
        for pi,pg in enumerate(pages):
            pb=bounds(pg)
            if not pb: continue
            pl,pt,pr,pbo=pb
            items=[]
            for e in pg.iter():
                if e.get('class')!='fPDCO': continue
                # 跳过属于更深层 page 的控件
                ddo=None
                for ch in e:
                    if ch.tag=='ddo': ddo=ch; break
                if ddo is None: continue
                bd=bounds(ddo)
                if not bd: continue
                l,t,r,b=bd
                al,at,ar,ab=pl+l, pt+t, pl+r, pt+b
                items.append(dict(cls=ddo.get('class'), label=label_of(ddo),
                                  x=at, y=al, w=ab-at, h=ar-al,
                                  raw=[al,at,ar,ab]))
            names=[c for c in pg.iter() if c.get('class')=='TabInfoItem']
            result.append(dict(tab=ti,page=pi,size=[pr-pl,pbo-pt],items=items))
    json.dump(result,open(out,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('tabs',len(tabs),'pages',len(result))
    for pg in result[:3]:
        print('page',pg['page'],'size',pg['size'],'controls',len(pg['items']))
        for it in pg['items'][:10]:
            print('  %-8s %4d %4d %4d %4d %s'%(it['cls'],it['x'],it['y'],it['w'],it['h'],it['label'][:24]))

if __name__=='__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv)>2 else 'pages.json')
