#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CRC16-Modbus 子 VI：U8 数组 -> I32 CRC（查表法）。
关键：所有常量定义在 For 循环内部，避免跨边界 net。
"""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'Power_CRC.xml')

def crc_table():
    t=[]
    for i in range(256):
        c=i
        for _ in range(8):
            c=(c>>1)^0xA001 if c&1 else c>>1
        t.append(c)
    return t
TBL=','.join(str(x) for x in crc_table())

L = [
    '<VI _name="Power_CRC.vi" description="CRC16-Modbus lookup table." utf8="true">',
    '  <Control _name="数据" conIdx="0" connection="recommended" type="array{uint8}" value="[]" uid="10" uid_parent="root" outputs="value:10.v"/>',
    '  <Indicator _name="CRC" conIdx="1" connection="recommended" inputs="value:99.final" type="int32" value="0" uid="20" uid_parent="root"/>',
    '  <Node _name="Array Size" inputs="array:10.v" outputs="size(s):39.n" uid="39" uid_parent="root"/>',
    '  <Structure _name="For Loop" count="39.n" maxin="10.v" maxout="" uid="40" uid_parent="root">',
    '    <Tunnel _id="In1" inputs="value:10.v" mode="index" outputs="value:40.b" uid="41" uid_parent="40"/>',
    '    <ShiftReg uid="42" uid_parent="40">',
    '      <Left inputs="value:31.v" outputs="value:40.crc" uid="43" uid_parent="42"/>',
    '      <Right inputs="value:70.newcrc" outputs="value:99.final" uid="44" uid_parent="42"/>',
    '    </ShiftReg>',
    # 所有常量在循环内
    f'    <Constant _name="CrcTable" type="array{{int32}}" value="[{TBL}]" uid="30" uid_parent="40" outputs="value:30.t"/>',
    '    <Constant _name="Seed" type="int32" value="65535" uid="31" uid_parent="40" outputs="value:31.v"/>',
    '    <Constant _name="MaskFF" type="int32" value="255" uid="32" uid_parent="40" outputs="value:32.v"/>',
    '    <Constant _name="Div256" type="int32" value="256" uid="33" uid_parent="40" outputs="value:33.v"/>',
    '    <Node _name="To Long Integer" inputs="number:40.b" outputs="32bit integer:51.bi" uid="51" uid_parent="40"/>',
    '    <Node _name="Exclusive Or" inputs="x:40.crc,y:51.bi" outputs="x .xor. y?:55.xor" uid="55" uid_parent="40"/>',
    '    <Node _name="And" inputs="x:55.xor,y:32.v" outputs="x .and. y?:56.idx" uid="56" uid_parent="40"/>',
    '    <Node _name="Index Array" inputs="array:30.t,index:56.idx" outputs="element:57.tbl" uid="57" uid_parent="40"/>',
    '    <Node _name="Quotient &amp; Remainder" inputs="x:40.crc,y:33.v" outputs="floor(x/y):58.shift" uid="58" uid_parent="40"/>',
    '    <Node _name="Exclusive Or" inputs="x:58.shift,y:57.tbl" outputs="x .xor. y?:70.newcrc" uid="70" uid_parent="40"/>',
    '  </Structure>',
    '</VI>',
]
open(OUT,'w',encoding='utf-8').write('\n'.join(L))
print('written', OUT)
