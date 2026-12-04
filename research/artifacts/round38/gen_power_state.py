#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RU 直流电源 200ms 状态机 VI（Modbus-RTU over TCP）。

命令枚举：读 / 读状态 / 设电压 / 设电流 / 设电压电流 / 开机 / 关机 / 其它(Idle)

布局要点：所有常量放在各自使用的 CaseFrame 内部，
Case 外部只留控件、Wait 和循环结构，避免大量跨边界连线。
CRC 预计算成 1024 项 8 字节帧表，VI 内零位运算，只查表。
"""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'Power_StateMachine.xml')


def crc16(data):
    c = 0xFFFF
    for b in data:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ 0xA001 if c & 1 else c >> 1
    return c & 0xFFFF


def frame_table(reg):
    rows = []
    for x in range(1024):
        f = [1, 6, 0, reg, x >> 8, x & 255]
        c = crc16(bytes(f))
        rows.append('[' + ','.join(str(v) for v in f + [c & 255, c >> 8]) + ']')
    return '[' + ','.join(rows) + ']'


VT = frame_table(0x95)   # 电压设定
AT = frame_table(0x96)   # 电流设定

L = [
    '<VI _name="Power_StateMachine.vi" description="RU power supply 200ms state machine. All constants live inside their Case frames." utf8="true">',
    # Case 外部仅保留 Wait 常量
    '  <Constant _name="Wait200" type="int32" value="200" uid="24" uid_parent="root" outputs="value:24.v"/>',

    '  <Structure _name="While Loop" count="" uid="100" uid_parent="root">',
    '    <Condition inputs="value:14.v" uid="101" uid_parent="100" value="stop"/>',
    # 前面板控件
    '    <Control _name="IP地址" conIdx="0" connection="recommended" type="string" value="192.168.0.10" uid="10" uid_parent="100" outputs="value:10.v"/>',
    '    <Control _name="端口" conIdx="1" connection="recommended" type="int32" value="5000" uid="11" uid_parent="100" outputs="value:11.v"/>',
    '    <Control _name="命令" conIdx="2" connection="recommended" type="uint16{读,读状态,设电压,设电流,设电压电流,开机,关机,其它}" value="0" items="读,读状态,设电压,设电流,设电压电流,开机,关机,其它" values="[0,1,2,3,4,5,6,7]" style="Ring" uid="13" uid_parent="100" outputs="value:13.v"/>',
    '    <Control _name="设定电压" conIdx="3" connection="recommended" type="double" value="0" uid="15" uid_parent="100" outputs="value:15.v"/>',
    '    <Control _name="设定电流" conIdx="4" connection="recommended" type="double" value="0" uid="16" uid_parent="100" outputs="value:16.v"/>',
    '    <Control _name="停止" conIdx="5" connection="recommended" type="bool" value="false" uid="14" uid_parent="100" outputs="value:14.v"/>',
    '    <Indicator _name="电压" conIdx="6" connection="recommended" inputs="value:900.v" type="single" value="0" uid="800" uid_parent="100"/>',
    '    <Indicator _name="电流" conIdx="7" connection="recommended" inputs="value:901.a" type="single" value="0" uid="801" uid_parent="100"/>',
    '    <Indicator _name="功率" conIdx="8" connection="recommended" inputs="value:902.p" type="single" value="0" uid="802" uid_parent="100"/>',
    '    <Indicator _name="状态" conIdx="9" connection="recommended" inputs="value:903.s" type="string" value="" uid="803" uid_parent="100"/>',
    '    <Indicator _name="错误输出" conIdx="10" connection="recommended" inputs="value:904.e" type="cluster{bool.status,int32.code,string.source}" value="[false,0,]" uid="804" uid_parent="100"/>',
    '    <Indicator _name="原始返回" conIdx="11" connection="recommended" inputs="value:905.raw" type="string" value="" uid="805" uid_parent="100"/>',

    '    <Structure _name="Case Structure" selectin="13.v" uid="200" uid_parent="100">',
    '      <Tunnel _id="Out1" outputs="value:900.v" uid="601" uid_parent="200"/>',
    '      <Tunnel _id="Out2" outputs="value:901.a" uid="602" uid_parent="200"/>',
    '      <Tunnel _id="Out3" outputs="value:902.p" uid="603" uid_parent="200"/>',
    '      <Tunnel _id="Out4" outputs="value:903.s" uid="604" uid_parent="200"/>',
    '      <Tunnel _id="Out5" outputs="value:904.e" uid="605" uid_parent="200"/>',
    '      <Tunnel _id="Out6" outputs="value:905.raw" uid="606" uid_parent="200"/>',
    '      <Tunnel _id="In1" inputs="value:10.v" uid="690" uid_parent="200"/>',
    '      <Tunnel _id="In2" inputs="value:11.v" uid="691" uid_parent="200"/>',
    '      <Tunnel _id="In3" inputs="value:15.v" uid="692" uid_parent="200"/>',
    '      <Tunnel _id="In4" inputs="value:16.v" uid="693" uid_parent="200"/>',
]


def const(uid, parent, name, typ, value, net):
    return f'        <Constant _name="{name}" type="{typ}" value="{value}" uid="{uid}" uid_parent="{parent}" outputs="{net}"/>'


def tcp_block(base, parent, tx_net, resp_len_net, tmo_net, ip_net, port_net):
    """base..base+4；返回 (AIXML行列表, 错误 net)"""
    b = base
    lines = [
        f'        <Node _name="Byte Array To String" inputs="unsigned byte array:{tx_net}" outputs="string:{b}.s" uid="{b}" uid_parent="{parent}"/>',
        f'        <Node _name="TCP Open Connection" inputs="address:{ip_net},remote port or service name:{port_net},timeout ms (60000):{tmo_net},error in (no error):" outputs="connection ID:{b+1}.c,error out:{b+1}.e" uid="{b+1}" uid_parent="{parent}"/>',
        f'        <Node _name="TCP Write" inputs="connection ID:{b+1}.c,data in:{b}.s,timeout ms (25000):{tmo_net},error in (no error):{b+1}.e" outputs="connection ID out:{b+2}.c,bytes written:{b+2}.n,error out:{b+2}.e" uid="{b+2}" uid_parent="{parent}"/>',
        f'        <Node _name="TCP Read" inputs="connection ID:{b+2}.c,bytes to read:{resp_len_net},timeout ms (25000):{tmo_net},error in (no error):{b+2}.e,mode (standard):" outputs="connection ID out:{b+3}.c,data out:{b}.rx,error out:{b+3}.e" uid="{b+3}" uid_parent="{parent}"/>',
        f'        <Node _name="TCP Close Connection" inputs="connection ID:{b+3}.c,abort (F):,error in (no error):{b+3}.e" outputs="connection ID out:{b+4}.c,error out:{b+4}.e" uid="{b+4}" uid_parent="{parent}"/>',
    ]
    return lines, f'{b+4}.e'


def parse_read_block(base, parent, rx_net, idx_nets, ten_net, hundred_net):
    """解析读帧，输出 V/A/P net"""
    a = base
    o = [f'        <Node _name="String To Byte Array" inputs="string:{rx_net}" outputs="unsigned byte array:{a}.b" uid="{a}" uid_parent="{parent}"/>']
    for k, idxnet in enumerate(idx_nets):
        o.append(f'        <Node _name="Index Array" inputs="array:{a}.b,index:{idxnet}" outputs="element:{a+10+k}.b" uid="{a+10+k}" uid_parent="{parent}"/>')
    o += [
        f'        <Node _name="Join Numbers" inputs="hi:{a+10}.b,lo:{a+11}.b" outputs="(hi.lo):{a+20}.vr" uid="{a+20}" uid_parent="{parent}"/>',
        f'        <Node _name="Join Numbers" inputs="hi:{a+12}.b,lo:{a+13}.b" outputs="(hi.lo):{a+21}.ar" uid="{a+21}" uid_parent="{parent}"/>',
        f'        <Node _name="Divide" inputs="x:{a+20}.vr,y:{ten_net}" outputs="x/y:{a+22}.v" uid="{a+22}" uid_parent="{parent}"/>',
        f'        <Node _name="Divide" inputs="x:{a+21}.ar,y:{hundred_net}" outputs="x/y:{a+23}.a" uid="{a+23}" uid_parent="{parent}"/>',
        f'        <Node _name="Multiply" inputs="x:{a+22}.v,y:{a+23}.a" outputs="x*y:{a+24}.p" uid="{a+24}" uid_parent="{parent}"/>',
    ]
    return o, f'{a+22}.v', f'{a+23}.a', f'{a+24}.p'


# ===================== 状态 0：读 =====================
a = 300
L.append(f'      <CaseFrame selector="读" selectout="" uid="{a}" uid_parent="200">')
L += [
    f'        <Tunnel _id="In1" outputs="value:301.ip" uid="367" uid_parent="{a}"/>',
    f'        <Tunnel _id="In2" outputs="value:301.pt" uid="368" uid_parent="{a}"/>',
    f'        <Tunnel _id="In3" outputs="value:301.sv" uid="369" uid_parent="{a}"/>',
    f'        <Tunnel _id="In4" outputs="value:301.sa" uid="370" uid_parent="{a}"/>',
]

# 帧内常量
L += [
    const(350, a, '读帧', 'array{uint8}', '[1,4,0,100,0,2,48,20]', 'value:350.f'),
    const(351, a, 'RespLen9', 'int32', '9', 'value:351.v'),
    const(352, a, 'Tmo', 'int32', '2000', 'value:352.v'),
    const(353, a, 'Idx3', 'int32', '3', 'value:353.v'),
    const(354, a, 'Idx4', 'int32', '4', 'value:354.v'),
    const(355, a, 'Idx5', 'int32', '5', 'value:355.v'),
    const(356, a, 'Idx6', 'int32', '6', 'value:356.v'),
    const(357, a, 'Ten', 'double', '10', 'value:357.v'),
    const(358, a, 'Hundred', 'double', '100', 'value:358.v'),
]
tcp_lines, err_net = tcp_block(305, a, '350.f', '351.v', '352.v', '301.ip', '301.pt')
L += tcp_lines
pl, vnet, anet, pnet = parse_read_block(310, a, '305.rx',
                                        ['353.v', '354.v', '355.v', '356.v'],
                                        '357.v', '358.v')
L += pl
L += [
    const(360, a, 'MsgRead', 'string', 'READ', 'value:360.v'),
    f'        <Tunnel _id="Out1" inputs="value:{vnet}" uid="361" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out2" inputs="value:{anet}" uid="362" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out3" inputs="value:{pnet}" uid="363" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out4" inputs="value:360.v" uid="364" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out5" inputs="value:{err_net}" uid="365" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out6" inputs="value:305.rx" uid="366" uid_parent="{a}"/>',
    '      </CaseFrame>',
]

# ===================== 状态 1：设电压 =====================
a = 400
L.append(f'      <CaseFrame selector="设电压" selectout="" uid="{a}" uid_parent="200">')
L += [
    f'        <Tunnel _id="In1" outputs="value:401.ip" uid="448" uid_parent="{a}"/>',
    f'        <Tunnel _id="In2" outputs="value:401.pt" uid="449" uid_parent="{a}"/>',
    f'        <Tunnel _id="In3" outputs="value:401.sv" uid="450" uid_parent="{a}"/>',
    f'        <Tunnel _id="In4" outputs="value:401.sa" uid="451" uid_parent="{a}"/>',
]

L += [
    const(410, a, 'Ten', 'double', '10', 'value:410.v'),
    f'  {const(411, a, "电压帧表", "array.2{uint8}", VT, "value:411.t").strip()}',
    const(412, a, 'RespLen8', 'int32', '8', 'value:412.v'),
    const(413, a, 'Tmo', 'int32', '2000', 'value:413.v'),
    f'        <Node _name="Multiply" inputs="x:401.sv,y:410.v" outputs="x*y:420.idx" uid="420" uid_parent="{a}"/>',
    f'        <Node _name="Round To Nearest" inputs="number:420.idx" outputs="nearest integer value:421.ix" uid="421" uid_parent="{a}"/>',
    f'        <Node _name="To Long Integer" inputs="number:421.ix" outputs="32bit integer:422.ii" uid="422" uid_parent="{a}"/>',
    f'        <Node _name="Index Array" inputs="array:411.t,index:422.ii" outputs="element:423.frame" uid="423" uid_parent="{a}"/>',
]
tcp_lines, err_net = tcp_block(430, a, '423.frame', '412.v', '413.v', '401.ip', '401.pt')
L += tcp_lines
L += [
    const(440, a, 'MsgSetV', 'string', 'SET V', 'value:440.v'),
    const(441, a, 'Zero', 'double', '0', 'value:441.v'),
    f'        <Tunnel _id="Out1" inputs="value:441.v" uid="442" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out2" inputs="value:441.v" uid="443" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out3" inputs="value:441.v" uid="444" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out4" inputs="value:440.v" uid="445" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out5" inputs="value:{err_net}" uid="446" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out6" inputs="value:430.rx" uid="447" uid_parent="{a}"/>',
    '      </CaseFrame>',
]

# ===================== 状态 2：设电流 =====================
a = 500
L.append(f'      <CaseFrame selector="设电流" selectout="" uid="{a}" uid_parent="200">')
L += [
    f'        <Tunnel _id="In1" outputs="value:501.ip" uid="548" uid_parent="{a}"/>',
    f'        <Tunnel _id="In2" outputs="value:501.pt" uid="549" uid_parent="{a}"/>',
    f'        <Tunnel _id="In3" outputs="value:501.sv" uid="550" uid_parent="{a}"/>',
    f'        <Tunnel _id="In4" outputs="value:501.sa" uid="551" uid_parent="{a}"/>',
]

L += [
    const(510, a, 'Hundred', 'double', '100', 'value:510.v'),
    f'  {const(511, a, "电流帧表", "array.2{uint8}", AT, "value:511.t").strip()}',
    const(512, a, 'RespLen8', 'int32', '8', 'value:512.v'),
    const(513, a, 'Tmo', 'int32', '2000', 'value:513.v'),
    f'        <Node _name="Multiply" inputs="x:501.sa,y:510.v" outputs="x*y:520.idx" uid="520" uid_parent="{a}"/>',
    f'        <Node _name="Round To Nearest" inputs="number:520.idx" outputs="nearest integer value:521.ix" uid="521" uid_parent="{a}"/>',
    f'        <Node _name="To Long Integer" inputs="number:521.ix" outputs="32bit integer:522.ii" uid="522" uid_parent="{a}"/>',
    f'        <Node _name="Index Array" inputs="array:511.t,index:522.ii" outputs="element:523.frame" uid="523" uid_parent="{a}"/>',
]
tcp_lines, err_net = tcp_block(530, a, '523.frame', '512.v', '513.v', '501.ip', '501.pt')
L += tcp_lines
L += [
    const(540, a, 'MsgSetA', 'string', 'SET A', 'value:540.v'),
    const(541, a, 'Zero', 'double', '0', 'value:541.v'),
    f'        <Tunnel _id="Out1" inputs="value:541.v" uid="542" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out2" inputs="value:541.v" uid="543" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out3" inputs="value:541.v" uid="544" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out4" inputs="value:540.v" uid="545" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out5" inputs="value:{err_net}" uid="546" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out6" inputs="value:530.rx" uid="547" uid_parent="{a}"/>',
    '      </CaseFrame>',
]

# ===================== 状态 3：设电压+电流 =====================
a = 600
L.append(f'      <CaseFrame selector="设电压电流" selectout="" uid="{a}" uid_parent="200">')
L += [
    f'        <Tunnel _id="In1" outputs="value:681.ip" uid="658" uid_parent="{a}"/>',
    f'        <Tunnel _id="In2" outputs="value:681.pt" uid="659" uid_parent="{a}"/>',
    f'        <Tunnel _id="In3" outputs="value:681.sv" uid="660" uid_parent="{a}"/>',
    f'        <Tunnel _id="In4" outputs="value:681.sa" uid="661" uid_parent="{a}"/>',
]

L += [
    const(610, a, 'Ten', 'double', '10', 'value:610.v'),
    f'  {const(611, a, "电压帧表", "array.2{uint8}", VT, "value:611.t").strip()}',
    const(612, a, 'Hundred', 'double', '100', 'value:612.v'),
    f'  {const(613, a, "电流帧表", "array.2{uint8}", AT, "value:613.t").strip()}',
    const(614, a, 'RespLen8', 'int32', '8', 'value:614.v'),
    const(615, a, 'Tmo', 'int32', '2000', 'value:615.v'),
    f'        <Node _name="Multiply" inputs="x:681.sv,y:610.v" outputs="x*y:620.vidx" uid="620" uid_parent="{a}"/>',
    f'        <Node _name="Round To Nearest" inputs="number:620.vidx" outputs="nearest integer value:621.vix" uid="621" uid_parent="{a}"/>',
    f'        <Node _name="To Long Integer" inputs="number:621.vix" outputs="32bit integer:622.vii" uid="622" uid_parent="{a}"/>',
    f'        <Node _name="Index Array" inputs="array:611.t,index:622.vii" outputs="element:623.vframe" uid="623" uid_parent="{a}"/>',
    f'        <Node _name="Multiply" inputs="x:681.sa,y:612.v" outputs="x*y:624.aidx" uid="624" uid_parent="{a}"/>',
    f'        <Node _name="Round To Nearest" inputs="number:624.aidx" outputs="nearest integer value:625.aix" uid="625" uid_parent="{a}"/>',
    f'        <Node _name="To Long Integer" inputs="number:625.aix" outputs="32bit integer:626.aii" uid="626" uid_parent="{a}"/>',
    f'        <Node _name="Index Array" inputs="array:613.t,index:626.aii" outputs="element:627.aframe" uid="627" uid_parent="{a}"/>',
]
tcp_lines_v, err_v = tcp_block(630, a, '623.vframe', '614.v', '615.v', '681.ip', '681.pt')
tcp_lines_a, err_a = tcp_block(640, a, '627.aframe', '614.v', '615.v', '681.ip', '681.pt')
L += tcp_lines_v + tcp_lines_a
L += [
    const(650, a, 'MsgSetVA', 'string', 'SET V+A', 'value:650.v'),
    const(651, a, 'Zero', 'double', '0', 'value:651.v'),
    f'        <Tunnel _id="Out1" inputs="value:651.v" uid="652" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out2" inputs="value:651.v" uid="653" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out3" inputs="value:651.v" uid="654" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out4" inputs="value:650.v" uid="655" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out5" inputs="value:{err_a}" uid="656" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out6" inputs="value:640.rx" uid="657" uid_parent="{a}"/>',
    '      </CaseFrame>',
]

# ===================== 状态 7：读开关状态 =====================
a = 1200
L.append(f'      <CaseFrame selector="读状态" selectout="" uid="{a}" uid_parent="200">')
L += [
    f'        <Tunnel _id="In1" outputs="value:1281.ip" uid="1231" uid_parent="{a}"/>',
    f'        <Tunnel _id="In2" outputs="value:1281.pt" uid="1232" uid_parent="{a}"/>',
    f'        <Tunnel _id="In3" outputs="value:1281.sv" uid="1233" uid_parent="{a}"/>',
    f'        <Tunnel _id="In4" outputs="value:1281.sa" uid="1234" uid_parent="{a}"/>',
]

L += [
    const(1210, a, '状态帧', 'array{uint8}', '[1,1,0,133,0,1,236,35]', 'value:1210.f'),
    const(1211, a, 'RespLen6', 'int32', '6', 'value:1211.v'),
    const(1212, a, 'Tmo', 'int32', '2000', 'value:1212.v'),
    const(1213, a, 'Idx3', 'int32', '3', 'value:1213.v'),
    const(1214, a, 'One', 'uint8', '1', 'value:1214.v'),
    const(1215, a, 'OnText', 'string', 'ON', 'value:1215.v'),
    const(1216, a, 'OffText', 'string', 'OFF', 'value:1216.v'),
]
tcp_lines, err_net = tcp_block(1205, a, '1210.f', '1211.v', '1212.v', '1281.ip', '1281.pt')
L += tcp_lines
L += [
    f'        <Node _name="String To Byte Array" inputs="string:1205.rx" outputs="unsigned byte array:1220.b" uid="1220" uid_parent="{a}"/>',
    f'        <Node _name="Index Array" inputs="array:1220.b,index:1213.v" outputs="element:1221.st" uid="1221" uid_parent="{a}"/>',
    f'        <Node _name="Equal?" inputs="x:1221.st,y:1214.v" outputs="x = y?:1222.eq" uid="1222" uid_parent="{a}"/>',
    f'        <Node _name="Select" inputs="t:1215.v,s:1222.eq,f:1216.v" outputs="s? t\\3Af:1223.sel" uid="1223" uid_parent="{a}"/>',
    const(1224, a, 'Zero', 'double', '0', 'value:1224.v'),
    f'        <Tunnel _id="Out1" inputs="value:1224.v" uid="1225" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out2" inputs="value:1224.v" uid="1226" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out3" inputs="value:1224.v" uid="1227" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out4" inputs="value:1223.sel" uid="1228" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out5" inputs="value:{err_net}" uid="1229" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out6" inputs="value:1205.rx" uid="1230" uid_parent="{a}"/>',
    '      </CaseFrame>',
]

# ===================== 状态 5：开机 =====================
a = 1000
L.append(f'      <CaseFrame selector="开机" selectout="" uid="{a}" uid_parent="200">')
L += [
    f'        <Tunnel _id="In1" outputs="value:1081.ip" uid="1028" uid_parent="{a}"/>',
    f'        <Tunnel _id="In2" outputs="value:1081.pt" uid="1029" uid_parent="{a}"/>',
    f'        <Tunnel _id="In3" outputs="value:1081.sv" uid="1030" uid_parent="{a}"/>',
    f'        <Tunnel _id="In4" outputs="value:1081.sa" uid="1031" uid_parent="{a}"/>',
]

L += [
    const(1010, a, '开机帧', 'array{uint8}', '[1,5,0,133,255,0,157,211]', 'value:1010.f'),
    const(1011, a, 'RespLen8', 'int32', '8', 'value:1011.v'),
    const(1012, a, 'Tmo', 'int32', '2000', 'value:1012.v'),
]
tcp_lines, err_net = tcp_block(1005, a, '1010.f', '1011.v', '1012.v', '1081.ip', '1081.pt')
L += tcp_lines
L += [
    const(1020, a, 'MsgON', 'string', 'ON', 'value:1020.v'),
    const(1021, a, 'Zero', 'double', '0', 'value:1021.v'),
    f'        <Tunnel _id="Out1" inputs="value:1021.v" uid="1022" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out2" inputs="value:1021.v" uid="1023" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out3" inputs="value:1021.v" uid="1024" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out4" inputs="value:1020.v" uid="1025" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out5" inputs="value:{err_net}" uid="1026" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out6" inputs="value:1005.rx" uid="1027" uid_parent="{a}"/>',
    '      </CaseFrame>',
]

# ===================== 状态 6：关机 =====================
a = 1100
L.append(f'      <CaseFrame selector="关机" selectout="" uid="{a}" uid_parent="200">')
L += [
    f'        <Tunnel _id="In1" outputs="value:1181.ip" uid="1128" uid_parent="{a}"/>',
    f'        <Tunnel _id="In2" outputs="value:1181.pt" uid="1129" uid_parent="{a}"/>',
    f'        <Tunnel _id="In3" outputs="value:1181.sv" uid="1130" uid_parent="{a}"/>',
    f'        <Tunnel _id="In4" outputs="value:1181.sa" uid="1131" uid_parent="{a}"/>',
]

L += [
    const(1110, a, '关机帧', 'array{uint8}', '[1,5,0,133,0,0,220,35]', 'value:1110.f'),
    const(1111, a, 'RespLen8', 'int32', '8', 'value:1111.v'),
    const(1112, a, 'Tmo', 'int32', '2000', 'value:1112.v'),
]
tcp_lines, err_net = tcp_block(1105, a, '1110.f', '1111.v', '1112.v', '1181.ip', '1181.pt')
L += tcp_lines
L += [
    const(1120, a, 'MsgOFF', 'string', 'OFF', 'value:1120.v'),
    const(1121, a, 'Zero', 'double', '0', 'value:1121.v'),
    f'        <Tunnel _id="Out1" inputs="value:1121.v" uid="1122" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out2" inputs="value:1121.v" uid="1123" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out3" inputs="value:1121.v" uid="1124" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out4" inputs="value:1120.v" uid="1125" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out5" inputs="value:{err_net}" uid="1126" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out6" inputs="value:1105.rx" uid="1127" uid_parent="{a}"/>',
    '      </CaseFrame>',
]

# ===================== 状态 4：其它（Idle） =====================
a = 700
L += [
    f'      <CaseFrame selector="其它" selectout="" uid="{a}" uid_parent="200">',
    f'        <Tunnel _id="In1" outputs="value:781.ip" uid="710" uid_parent="{a}"/>',
    f'        <Tunnel _id="In2" outputs="value:781.pt" uid="711" uid_parent="{a}"/>',
    f'        <Tunnel _id="In3" outputs="value:781.sv" uid="712" uid_parent="{a}"/>',
    f'        <Tunnel _id="In4" outputs="value:781.sa" uid="713" uid_parent="{a}"/>',
    const(701, a, 'MsgIdle', 'string', 'IDLE', 'value:701.v'),
    const(703, a, 'Zero', 'double', '0', 'value:703.v'),
    const(708, a, 'NoErr', 'cluster{bool.status,int32.code,string.source}', '[false,0,]', 'value:708.v'),
    f'        <Tunnel _id="Out1" inputs="value:703.v" uid="704" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out2" inputs="value:703.v" uid="705" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out3" inputs="value:703.v" uid="706" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out4" inputs="value:701.v" uid="702" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out5" inputs="value:708.v" uid="707" uid_parent="{a}"/>',
    f'        <Tunnel _id="Out6" inputs="value:701.v" uid="709" uid_parent="{a}"/>',
    '      </CaseFrame>',
    '    </Structure>',
    '    <Node _name="Wait (ms)" inputs="milliseconds to wait:24.v" outputs="millisecond timer value:24.t" uid="199" uid_parent="100"/>',
    '  </Structure>',
    '</VI>',
]

open(OUT, 'w', encoding='utf-8').write('\n'.join(L))
print('written', OUT, 'lines', len(L))
