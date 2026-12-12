# -*- coding: utf-8 -*-
"""lvproj 条目编辑：不用 GUI，直接改 LabVIEW 工程的 XML（增/删/列）。

LabVIEW 工程文件（.lvproj）是纯 XML，条目形如：
    <Item Name="主程序.vi" Type="VI" URL="../主程序.vi" />
因此"往工程里加一个 VI / 删掉一个 VI"是文本操作，可批量、可 diff、可进 git，
比 GUI 点击更彻底（GUI 无法在 CI 里跑、无法批量、无法回滚）。

用法：
    python lvproj_edit.py <proj.lvproj> --list
    python lvproj_edit.py <proj.lvproj> --add "<父项 Name>" --url "../x/y.vi" [--name y.vi]
    python lvproj_edit.py <proj.lvproj> --remove "<Item Name>" [--type VI]
    python lvproj_edit.py <proj.lvproj> --self-test      # 在副本上做 add/remove 往返校验
"""
import argparse
import io
import os
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding='utf-8')


def load(path):
    with io.open(path, encoding='utf-8') as fh:
        return fh.read()


def save(path, text):
    with io.open(path, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text)


def list_items(text, types=None):
    root = ET.fromstring(text)
    out = []

    def walk(node, prefix):
        for child in node.findall('Item'):
            name = child.get('Name') or ''
            path = prefix + '/' + name
            out.append((path, child.get('Type') or '', child.get('URL') or ''))
            walk(child, path)

    walk(root, '')
    return [x for x in out if not types or x[1] in types]


def _find_item_span(text, name, item_type=None):
    """返回目标 Item 起始标签位置与匹配结束位置（支持自闭合与嵌套）。"""
    pattern = re.compile(r'<Item\b[^>]*\bName="%s"[^>]*>' % re.escape(name))
    for m in pattern.finditer(text):
        tag = m.group(0)
        if item_type and ('Type="%s"' % item_type) not in tag:
            continue
        if tag.rstrip().endswith('/>'):
            return m.start(), m.end(), True
        depth, pos = 1, m.end()
        for sub in re.finditer(r'</Item>|<Item\b', text[m.end():]):
            if sub.group(0) == '</Item>':
                depth -= 1
                if depth == 0:
                    end = m.end() + sub.end()
                    return m.start(), end, False
            else:
                depth += 1
        return m.start(), len(text), False
    return None


def add_item(text, parent_name, url, name=None, item_type='VI'):
    name = name or os.path.basename(url)
    span = _find_item_span(text, parent_name)
    if span is None:
        raise SystemExit('找不到父项: %s' % parent_name)
    start, end, self_closing = span
    if self_closing:
        raise SystemExit('父项是自闭合条目，不能作为容器: %s' % parent_name)
    # 计算父项缩进
    line_start = text.rfind('\n', 0, start) + 1
    indent = re.match(r'[\t ]*', text[line_start:]).group(0)
    child_indent = indent + '\t'
    new_line = '%s<Item Name="%s" Type="%s" URL="%s" />\n' % (child_indent, name, item_type, url)
    # 插到父项闭合标签那一行的前面
    close_line_start = text.rfind('\n', 0, end) + 1
    return text[:close_line_start] + new_line + text[close_line_start:]


def remove_item(text, name, item_type=None):
    span = _find_item_span(text, name, item_type)
    if span is None:
        raise SystemExit('找不到条目: %s' % name)
    start, end, _ = span
    line_start = text.rfind('\n', 0, start) + 1
    line_end = text.find('\n', end)
    line_end = len(text) if line_end < 0 else line_end + 1
    return text[:line_start] + text[line_end:]


def counts(text):
    root = ET.fromstring(text)
    items = len(list_items(text))
    vis = len(list_items(text, {'VI'}))
    print('XML 可解析: 是 | Item 总数=%d | 其中 VI=%d | project 根=%s' % (items, vis, root.tag))
    return items, vis


def self_test(path):
    shutil.copy2(path, os.path.join(tempfile.gettempdir(), 'lvproj_selftest.lvproj'))
    tmp = os.path.join(tempfile.gettempdir(), 'lvproj_selftest.lvproj')
    text = load(path)
    before = counts(text)
    parents = [p for p, t, u in list_items(text) if t in ('Folder', 'VirtualFolder', 'Library')]
    parent = parents[0].split('/')[-1] if parents else '我的电脑'
    added = add_item(text, parent, '../__selftest__.vi', '__selftest__.vi')
    save(tmp, added)
    mid = counts(load(tmp))
    removed = remove_item(load(tmp), '__selftest__.vi')
    save(tmp, removed)
    after = counts(load(tmp))
    ok = before == after and mid[0] == before[0] + 1
    print('往返: before=%s mid=%s after=%s -> %s' % (before, mid, after, 'PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--add')
    ap.add_argument('--url')
    ap.add_argument('--name')
    ap.add_argument('--remove')
    ap.add_argument('--type')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()

    if a.self_test:
        return self_test(a.project)
    text = load(a.project)
    if a.list:
        for p, t, u in list_items(text, {a.type} if a.type else None):
            print('%-12s %-70s %s' % (t, p, u))
        return counts(text) and 0
    if a.add:
        text = add_item(text, a.add, a.url, a.name)
        save(a.project, text)
        print('已添加: %s -> %s' % (a.name or a.url, a.project))
        counts(load(a.project))
        return 0
    if a.remove:
        text = remove_item(text, a.remove, a.type)
        save(a.project, text)
        print('已删除: %s' % a.remove)
        counts(load(a.project))
        return 0
    ap.print_help()
    return 0


if __name__ == '__main__':
    sys.exit(main())
