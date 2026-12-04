#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CAN-X-2 板卡最简接收 VI 生成器。默认配置，关键输入可选。"""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'CANX2_MiniRead.xml')

L = [
    '<VI _name="CANX2_MiniRead.vi" description="CAN-X-2 board minimal receive: default config, selectable card/channel/baud." utf8="true">',

    # 关键输入
    '  <Control _name="CardIdx" conIdx="0" connection="recommended" type="int32" value="0" uid="471" uid_parent="root" outputs="value:471.v"/>',
    '  <Control _name="Channel" conIdx="1" connection="recommended" type="uint8" value="0" uid="948" uid_parent="root" outputs="value:948.v"/>',
    '  <Control _name="BaudCode" conIdx="2" connection="recommended" type="uint8" value="3" uid="977" uid_parent="root" outputs="value:977.v"/>',
    '  <Indicator _name="RxFrame" conIdx="3" connection="recommended" inputs="value:1411.st" type="cluster{cluster{uint32.Id,uint32.FrameType,uint32.FrameFormat,uint32.timeH,uint32.timeL,uint32.DataLen}.pFrame out,array{uint8.Value}.Data}" value="[[0,0,0,0,0,0],[]]" uid="1128" uid_parent="root"/>',
    '  <Indicator _name="FrmCount" conIdx="4" connection="recommended" inputs="value:333.cnt" type="uint32" value="0" uid="653" uid_parent="root"/>',

    # 默认配置：无滤波，AccCode 全 0，AccMask 全 FF
    '  <Constant _name="FilterMode" type="uint8" value="0" uid="uidf" uid_parent="root" outputs="value:uidf.v"/>',
    '  <Constant _name="AccCode" type="array{uint8}" value="[0,0,0,0]" uid="uidc" uid_parent="root" outputs="value:uidc.v"/>',
    '  <Constant _name="AccMask" type="array{uint8}" value="[255,255,255,255]" uid="uidm" uid_parent="root" outputs="value:uidm.v"/>',
    '  <Constant _name="SeedCfg" type="cluster{uint8.FilterMode,array{uint8}.AccCode,array{uint8}.AccMask}" value="[0,[0,0,0,0],[255,255,255,255]]" uid="uids" uid_parent="root" outputs="value:uids.c"/>',
    '  <Node _name="Bundle By Name" fields="FilterMode,AccCode,AccMask" inputs="FilterMode:uidf.v,AccCode:uidc.v,AccMask:uidm.v,input cluster:uids.c" outputs="output cluster:998.cfg" uid="998" uid_parent="root"/>',
    '  <Constant _name="WaitMs" type="uint32" value="10" uid="1796" uid_parent="root" outputs="value:1796.v"/>',

    # 初始化板卡与通道
    '  <Call target="CANX2_Card_Init.vi" inputs="devId:471.v" outputs="devId out:95.d" uid="95" uid_parent="root"/>',
    '  <Call target="CANX2_CAN_Init.vi" inputs="devId:95.d,Channel:948.v,BaudCode:977.v,pInitCfg:998.cfg" outputs="devId out:49.d" uid="49" uid_parent="root"/>',
    '  <Call target="CANX2_Rx_cfg.vi" inputs="devId:49.d,Channel:948.v" outputs="devId out:195.d" uid="195" uid_parent="root"/>',

    # 等 10ms，查帧数，有帧则读一帧
    '  <Node _name="Wait (ms)" inputs="milliseconds to wait:1796.v" outputs="millisecond timer value:1796.t" uid="1781" uid_parent="root"/>',
    '  <Call target="CANX2_Rx_FrmCnt.vi" inputs="devId:195.d,Channel:948.v" outputs="devId out:333.d,pFrmCnt out:333.cnt" uid="333" uid_parent="root"/>',
    '  <Node _name="Greater Than 0?" inputs="x:333.cnt" outputs="x &gt; 0?:2009.b" uid="2009" uid_parent="root"/>',
    '  <Structure _name="Case Structure" selectin="2009.b" uid="1411" uid_parent="root">',
    '    <Tunnel _id="In1" inputs="value:333.d" uid="1681" uid_parent="1411"/>',
    '    <Tunnel _id="In2" inputs="value:948.v" uid="1682" uid_parent="1411"/>',
    '    <Tunnel _id="Out1" outputs="value:1411.d" uid="3124" uid_parent="1411"/>',
    '    <Tunnel _id="Out2" outputs="value:1411.st" uid="3125" uid_parent="1411"/>',
    '    <CaseFrame selector="False" selectout="" uid="1419" uid_parent="1411">',
    '      <Tunnel _id="In1" outputs="value:1419.d" uid="1674" uid_parent="1419"/>',
    '      <Tunnel _id="In2" outputs="value:1419.ch" uid="1675" uid_parent="1419"/>',
    '      <Tunnel _id="Out1" inputs="value:1419.d" uid="3116" uid_parent="1419"/>',
    '      <Constant _name="EmptyFrame" type="cluster{cluster{uint32.Id,uint32.FrameType,uint32.FrameFormat,uint32.timeH,uint32.timeL,uint32.DataLen}.pFrame out,array{uint8.Value}.Data}" value="[[0,0,0,0,0,0],[]]" uid="1420" uid_parent="1419" outputs="value:1420.st"/>',
    '      <Tunnel _id="Out2" inputs="value:1420.st" uid="3117" uid_parent="1419"/>',
    '    </CaseFrame>',
    '    <CaseFrame selector="True" selectout="" uid="1425" uid_parent="1411">',
    '      <Tunnel _id="In1" outputs="value:1425.d" uid="1678" uid_parent="1425"/>',
    '      <Tunnel _id="In2" outputs="value:1425.ch" uid="1679" uid_parent="1425"/>',
    '      <Call target="CANX2_ReadFrm.vi" inputs="devId:1425.d,Channel:1425.ch" outputs="devId out:287.d,CAN_FRAME_ST:287.st" uid="287" uid_parent="1425"/>',
    '      <Tunnel _id="Out1" inputs="value:287.d" uid="3120" uid_parent="1425"/>',
    '      <Tunnel _id="Out2" inputs="value:287.st" uid="3121" uid_parent="1425"/>',
    '    </CaseFrame>',
    '  </Structure>',

    # 关闭板卡
    '  <Call target="CANX2_Card_Close.vi" inputs="devId:1411.d" uid="379" uid_parent="root"/>',
    '</VI>',
]
open(OUT, 'w', encoding='utf-8').write('\n'.join(L))
print('written', OUT, 'lines', len(L))
