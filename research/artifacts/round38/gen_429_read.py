#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CHR32XXX(429) 板卡最简接收 VI 生成器。默认配置，关键输入可选。"""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'CHR429_Read.xml')

L = [
    '<VI _name="CHR429_Read.vi" description="CHR32XXX ARINC429 board minimal receive: default config, selectable card/channel/baud." utf8="true">',

    # 关键输入（可选）
    '  <Control _name="板卡号" conIdx="0" connection="recommended" type="uint8" value="0" uid="49" uid_parent="root" outputs="value:49.v"/>',
    '  <Control _name="接收通道" conIdx="1" connection="recommended" type="uint8" value="0" uid="92" uid_parent="root" outputs="value:92.v"/>',
    '  <Control _name="波特率" conIdx="2" connection="recommended" type="uint16" value="1" uid="uidb" uid_parent="root" outputs="value:uidb.v"/>',
    '  <Indicator _name="接收数据" conIdx="3" connection="recommended" inputs="value:3032.buf" type="array{uint32}" value="[]" uid="652" uid_parent="root"/>',
    '  <Indicator _name="接收数量" conIdx="4" connection="recommended" inputs="value:3032.ret" type="uint32" value="0" uid="653" uid_parent="root"/>',

    # 默认配置常量（取自示例）
    '  <Constant _name="正常模式" type="uint16" value="1" uid="1623" uid_parent="root" outputs="value:1623.v"/>',
    '  <Constant _name="字格式1" type="uint16" value="0" uid="1779" uid_parent="root" outputs="value:1779.v"/>',
    '  <Constant _name="DataBit" type="uint32" value="32" uid="uidd" uid_parent="root" outputs="value:uidd.v"/>',
    '  <Constant _name="无校验" type="uint16" value="0" uid="uidp" uid_parent="root" outputs="value:uidp.v"/>',
    '  <Constant _name="无中断" type="int32" value="0" uid="1268" uid_parent="root" outputs="value:1268.v"/>',
    '  <Constant _name="等待ms" type="uint32" value="10" uid="1015" uid_parent="root" outputs="value:1015.v"/>',

    # pstRxInit 簇：BaudRate / DataBit / Parity
    '  <Constant _name="pstRxInitSeed" type="cluster{uint16.BaudRate,uint32.DataBit,uint16.Parity}" value="[0,0,0]" uid="uids" uid_parent="root" outputs="value:uids.c"/>',
    '  <Node _name="Bundle By Name" fields="BaudRate,DataBit,Parity" inputs="BaudRate:uidb.v,DataBit:uidd.v,Parity:uidp.v,input cluster:uids.c" outputs="output cluster:1108.cfg" uid="1108" uid_parent="root"/>',

    # 初始化与接收链路
    '  <Call target="CHR492_Card_Init.vi" inputs="devId:49.v" outputs="hCard out:1635.h,dwSN:1635.sn,function return:1635.ret" uid="1635" uid_parent="root"/>',
    '  <Call target="CHR429_Channel_Init.vi" inputs="hCard:1635.h,Channel:92.v,429模式:1623.v,字格式:1779.v" outputs="hCard out:1176.h,function return:1176.ret" uid="1176" uid_parent="root"/>',
    '  <Call target="CHR429_RxInit.vi" inputs="hCard:1176.h,Channel:92.v,接收中断:1268.v,中断数据量:,pstRxInit:1108.cfg" outputs="hCard out:1939.h,function return:1939.ret" uid="1939" uid_parent="root"/>',
    '  <Call target="CHR429_Rx_Start.vi" inputs="hCard:1939.h,Channel:92.v" outputs="hCard out:2406.h" uid="2406" uid_parent="root"/>',

    # 等 10ms 后读一次
    '  <Node _name="Wait (ms)" inputs="milliseconds to wait:1015.v" outputs="millisecond timer value:1015.t" uid="1165" uid_parent="root"/>',
    '  <Call target="CHR429_Read.vi" inputs="hCard:2406.h,Channel:92.v" outputs="hCard out:3032.h,pBuffer out:3032.buf,pReturned out:3032.ret" uid="3032" uid_parent="root"/>',

    # 关闭板卡
    '  <Call target="CHR429_Card_Close.vi" inputs="hCard:3032.h" uid="795" uid_parent="root"/>',
    '</VI>',
]
open(OUT, 'w', encoding='utf-8').write('\n'.join(L))
print('written', OUT, 'lines', len(L))
