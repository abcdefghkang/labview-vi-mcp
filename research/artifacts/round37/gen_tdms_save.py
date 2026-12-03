#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
周期性 TDMS 保存 VI 生成器（每 100ms 往同一个文件追加一批）。

输入：Values (array{single}), Names (array{string}), Stop (bool)
输出：Error (cluster)

路径 = 应用程序目录(VI所在目录) \ 数据文件夹 \ 组名.tdms
      Current VI's Path -> Strip Path -> Build Path("数据文件夹") -> Build Path(组名.tdms)
      "数据文件夹"必须预先存在（AIXML 生成不了 Create Directory）。
组名 = 初始保存时间，用 Format Date/Time String 一次生成（%Y-%m-%d_%H%M%S）。

结构：
  Format Date/Time String("%Y-%m-%d_%H%M%S") -> 组名
  Current VI's Path / Strip Path / Build Path -> 文件路径
  TDMS Open(create or replace, op=3)
  While (Stop):
      For 遍历 Names: TDMS Write 每信号一个通道
      Wait (ms) 100
      refnum + error 用 ShiftReg 跨迭代
  TDMS Close(tdms file=refnum ShiftReg, error in=Write 的 error 输出经隧道)

实测（round 38）：Format 一次出带秒时间；Close 的 error in 接 Write 输出隧道。
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_XML = os.path.join(HERE, 'SaveSignals_TDMS.xml')


def _gl(s):
    """中文 -> GBK字节 -> latin1（AIXML 用 cp1252 编码写回 VI）"""
    return s.encode('gbk').decode('latin-1')


def gen():
    L = [
        '<VI _name="SaveSignals_TDMS.vi" description="Periodic TDMS save: append one sample per channel every 100ms; group name = start time via Format Date/Time String." utf8="true">',
        '  <Control _name="Values" conIdx="0" connection="recommended" type="array{single}" value="[1.5,2.5,3.5]" uid="10" uid_parent="root" outputs="value:10.v"/>',
        '  <Control _name="Names" conIdx="1" connection="recommended" type="array{string}" value="[A,B,C]" uid="11" uid_parent="root" outputs="value:11.v"/>',
        '  <Control _name="Stop" conIdx="2" connection="recommended" type="bool" value="false" uid="16" uid_parent="root" outputs="value:16.v"/>',
        # 格式化时间字符串：一次得到 "2026-12-03_141141"
        '  <Constant _name="Fmt" type="string" value="%Y-%m-%d_%H%M%S" uid="21" uid_parent="root" outputs="value:21.v"/>',
        '  <Node _name="Format Date/Time String" inputs="time format string (%c):21.v" outputs="date/time string:22.s" uid="22" uid_parent="root"/>',
        '  <Constant _name="Ext" type="string" value=".tdms" uid="31" uid_parent="root" outputs="value:31.v"/>',
        '  <Node _name="Concatenate Strings" inputs="string:22.s,string:31.v" outputs="concatenated string:32.fn" uid="32" uid_parent="root"/>',
        # 路径 = 应用程序目录(VI所在目录) \ 数据文件夹 \ 时间.tdms
        '  <Node _name="Current VI\'s Path" inputs="" outputs="path:33.cur" uid="33" uid_parent="root"/>',
        '  <Node _name="Strip Path" inputs="path:33.cur" outputs="stripped path:34.dir,name:34.n" uid="34" uid_parent="root"/>',
        f'  <Constant _name="DataFolder" type="string" value="{_gl("数据文件夹")}" uid="35" uid_parent="root" outputs="value:35.v"/>',
        '  <Node _name="Build Path" inputs="base path:34.dir,name or relative path:35.v" outputs="appended path:36.p" uid="36" uid_parent="root"/>',
        '  <Node _name="Build Path" inputs="base path:36.p,name or relative path:32.fn" outputs="appended path:37.p" uid="37" uid_parent="root"/>',
        # TDMS Open（只打开一次）
        '  <Constant _name="Op" type="int32" value="3" uid="14" uid_parent="root" outputs="value:14.v"/>',
        '  <Node _name="TDMS Open" inputs="file path:37.p,operation (0\\3Aopen):14.v" outputs="tdms file out:40.f,error out:40.e" uid="40" uid_parent="root"/>',
        # While: 每 100ms 写一批
        '  <Structure _name="While Loop" count="100.value" uid="100" uid_parent="root">',
        '    <Tunnel _id="In1" inputs="value:16.v" outputs="value:100.stop" uid="106" uid_parent="100"/>',
        '    <Condition inputs="value:100.stop" uid="101" uid_parent="100" value="stop"/>',
        '    <Tunnel _id="In2" inputs="value:22.s" outputs="value:100.group" uid="102" uid_parent="100"/>',
        '    <Tunnel _id="In3" inputs="value:10.v" outputs="value:100.vals" uid="103" uid_parent="100"/>',
        '    <Tunnel _id="In4" inputs="value:11.v" outputs="value:100.names" uid="104" uid_parent="100"/>',
        # refnum ShiftReg
        '    <ShiftReg uid="140" uid_parent="100">',
        '      <Left inputs="value:40.f" outputs="value:100.f" uid="141" uid_parent="140"/>',
        '      <Right inputs="value:100.f" outputs="value:142.final" uid="142" uid_parent="140"/>',
        '    </ShiftReg>',
        # error ShiftReg: seed=Open error, Right=For 输出的 Write error
        '    <ShiftReg uid="150" uid_parent="100">',
        '      <Left inputs="value:40.e" outputs="value:100.err" uid="151" uid_parent="150"/>',
        '      <Right inputs="value:221.e" outputs="value:152.final" uid="152" uid_parent="150"/>',
        '    </ShiftReg>',
        # 内层 For: 每信号一个通道
        '    <Structure _name="For Loop" count="200.value" maxin="" maxout="" uid="200" uid_parent="100">',
        '      <Tunnel _id="In1" inputs="value:100.names" mode="index" outputs="value:200.name" uid="201" uid_parent="200"/>',
        '      <Tunnel _id="In2" inputs="value:100.f" outputs="value:200.f" uid="202" uid_parent="200"/>',
        '      <Tunnel _id="In3" inputs="value:100.vals" outputs="value:200.vals" uid="203" uid_parent="200"/>',
        '      <Tunnel _id="In4" inputs="value:100.group" outputs="value:200.group" uid="204" uid_parent="200"/>',
        '      <Tunnel _id="In5" inputs="value:100.err" outputs="value:200.err" uid="205" uid_parent="200"/>',
        '      <Node _name="Index Array" inputs="array:200.vals,index:200.value" outputs="element:210.val" uid="210" uid_parent="200"/>',
        '      <Constant _name="Seed1" type="array{single}" value="[]" uid="215" uid_parent="200" outputs="value:215.a"/>',
        '      <Node _name="Build Array" concat="true" inputs="array:215.a,element:210.val" outputs="appended array:216.a" uid="216" uid_parent="200"/>',
        '      <Node _name="TDMS Write" inputs="tdms file:200.f,group name in (Untitled):200.group,channel name(s) in (Untitled):200.name,data:216.a,error in (no error):200.err" outputs="tdms file out:211.f,error out:211.e" uid="211" uid_parent="200"/>',
        # For 输出隧道：一个元素同时带 inputs+outputs（关键写法）
        '      <Tunnel _id="Out1" inputs="value:211.e" outputs="value:221.e" uid="222" uid_parent="200"/>',
        '    </Structure>',
        '    <Constant _name="Wait100" type="int32" value="100" uid="120" uid_parent="100" outputs="value:120.v"/>',
        '    <Node _name="Wait (ms)" inputs="milliseconds to wait:120.v" outputs="millisecond timer value:120.t" uid="122" uid_parent="100"/>',
        '  </Structure>',
        # TDMS Close: tdms file 接 refnum ShiftReg；error in 接 Write 的 error 输出（经 ShiftReg）
        '  <Node _name="TDMS Close" inputs="tdms file:142.final,error in (no error):152.final" outputs="error out:42.e" uid="42" uid_parent="root"/>',
        '  <Indicator _name="Error" conIdx="3" connection="recommended" inputs="value:42.e" type="cluster{bool.status,int32.code,string.source}" value="[false,0,]" uid="51" uid_parent="root"/>',
        '</VI>',
    ]
    text = '\n'.join(L)
    open(OUT_XML, 'w', encoding='utf-8').write(text)
    print('written', OUT_XML, 'lines', len(L))


if __name__ == '__main__':
    gen()
