#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TDMS 数据回放 VI（100 ms 轮询版，原生路径控件 + 导出时目录对话框）。

FilePath 是原生 path 控件：右侧文件夹图标直接选 TDMS 文件。
While Loop 每 100 ms 读取 FilePath / GroupName / ExportXLS：
  - 切换文件或组名 -> 下一轮重新 TDMS Open/Read/Close，刷新显示；
  - ExportXLS 上升沿 -> 弹出目录对话框，用户选目录；文件名自动 = 当时组名 + "数据导出.xls"；
  - Stop=True 结束循环。

输出：ReplayTDMS.xml -> ReplayTDMS.vi
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_XML = os.path.join(HERE, 'ReplayTDMS.xml')
VAL_XML = os.path.join(HERE, '_ReplayTDMS_validate.xml')
GRPC_XML = os.path.join(HERE, '_ReplayTDMS_grpc.xml')


def _gl(s):
    return s.encode('gbk').decode('latin-1')


def gen():
    L = [
        '<VI _name="ReplayTDMS.vi" description="TDMS replay: 100ms polling, native path control, export dir dialog, GroupName+数据导出.xls." utf8="true">',
        '  <Constant _name="InitFalse" type="bool" value="false" uid="15" uid_parent="root" outputs="value:15.v"/>',
        '  <Structure _name="While Loop" count="" uid="100" uid_parent="root">',

        # 原生路径控件：右侧文件夹图标选 TDMS 文件
        '    <Control _name="FilePath" conIdx="0" connection="recommended" type="path" value="" uid="10" uid_parent="100" outputs="value:10.v"/>',
        '    <Control _name="GroupName" conIdx="1" connection="recommended" type="string" value="" uid="11" uid_parent="100" outputs="value:11.v"/>',
        '    <Control _name="ExportXLS" conIdx="2" connection="recommended" type="bool" value="false" uid="12" uid_parent="100" outputs="value:12.v"/>',
        '    <Control _name="Stop" conIdx="3" connection="recommended" type="bool" value="false" uid="14" uid_parent="100" outputs="value:14.v"/>',
        '    <Indicator _name="ChannelNames" conIdx="4" connection="recommended" inputs="value:41.c" type="array{string}" value="[]" uid="50" uid_parent="100"/>',
        '    <Indicator _name="Values2D" conIdx="5" connection="recommended" inputs="value:41.d" type="array.2{double}" value="[]" uid="51" uid_parent="100"/>',
        '    <Indicator _name="Error" conIdx="6" connection="recommended" inputs="value:300.err" type="cluster{bool.status,int32.code,string.source}" value="[false,0,]" uid="52" uid_parent="100"/>',
        '    <Condition inputs="value:14.v" uid="101" uid_parent="100" value="stop"/>',

        # TDMS Open / Read / Close（每轮）
        '    <Constant _name="Op0" type="int32" value="0" uid="33" uid_parent="100" outputs="value:33.v"/>',
        '    <Node _name="TDMS Open" inputs="file path:10.v,operation (0\\3Aopen):33.v" outputs="tdms file out:40.f,error out:40.e" uid="40" uid_parent="100"/>',
        '    <Constant _name="DblArr" type="array.2{double}" value="[]" uid="35" uid_parent="100" outputs="value:35.dt"/>',
        '    <Node _name="TDMS Read" inputs="tdms file:40.f,group name in:11.v,data type:35.dt,error in (no error):40.e" outputs="tdms file out:41.f,group name out:41.g,channel name(s) out:41.c,data:41.d,error out:41.e" uid="41" uid_parent="100"/>',
        '    <Node _name="TDMS Close" inputs="tdms file:41.f,error in (no error):41.e" outputs="error out:42.e" uid="42" uid_parent="100"/>',

        # ExportXLS 上升沿（避免每 100ms 弹一次对话框）
        '    <ShiftReg uid="180" uid_parent="100">',
        '      <Left inputs="value:15.v" outputs="value:100.lastExport" uid="181" uid_parent="180"/>',
        '      <Right inputs="value:12.v" outputs="value:182.final" uid="182" uid_parent="180"/>',
        '    </ShiftReg>',
        '    <Node _name="Not" inputs="x:100.lastExport" outputs=".not. x?:183.nlast" uid="183" uid_parent="100"/>',
        '    <Node _name="And" inputs="x:12.v,y:183.nlast" outputs="x .and. y?:184.rise" uid="184" uid_parent="100"/>',
        '    <Node _name="Unbundle By Name" fields="status" inputs="input cluster:42.e" outputs="status:185.st" uid="185" uid_parent="100"/>',
        '    <Node _name="Not" inputs="x:185.st" outputs=".not. x?:186.noerr" uid="186" uid_parent="100"/>',
        '    <Node _name="And" inputs="x:184.rise,y:186.noerr" outputs="x .and. y?:187.export" uid="187" uid_parent="100"/>',

        '    <Structure _name="Case Structure" selectin="187.export" uid="300" uid_parent="100">',
        '      <Tunnel _id="In1" inputs="value:11.v" uid="531" uid_parent="300"/>',
        '      <Tunnel _id="In2" inputs="value:41.c" uid="532" uid_parent="300"/>',
        '      <Tunnel _id="In3" inputs="value:41.d" uid="533" uid_parent="300"/>',
        '      <Tunnel _id="In4" inputs="value:42.e" uid="534" uid_parent="300"/>',
        '      <Tunnel _id="In5" inputs="value:10.v" uid="535" uid_parent="300"/>',
        '      <Tunnel _id="Out1" outputs="value:300.err" uid="536" uid_parent="300"/>',

        '      <CaseFrame selector="True" selectout="" uid="301" uid_parent="300">',
        '        <Tunnel _id="In1" outputs="value:301.group" uid="541" uid_parent="301"/>',
        '        <Tunnel _id="In2" outputs="value:301.ch" uid="542" uid_parent="301"/>',
        '        <Tunnel _id="In3" outputs="value:301.vals" uid="543" uid_parent="301"/>',
        '        <Tunnel _id="In4" outputs="value:301.err" uid="544" uid_parent="301"/>',
        '        <Tunnel _id="In5" outputs="value:301.path" uid="545" uid_parent="301"/>',
        f'        <Constant _name="Suffix" type="string" value="{_gl("数据导出.xls")}" uid="556" uid_parent="301" outputs="value:556.v"/>',
        '        <Node _name="Concatenate Strings" inputs="string:301.group,string:556.v" outputs="concatenated string:557.fn" uid="557" uid_parent="301"/>',
        '        <Constant _name="DiagPrompt" type="string" value="Select XLS export directory" uid="558" uid_parent="301" outputs="value:558.v"/>',
        '        <Constant _name="DiagPattern" type="string" value="*.xls" uid="559" uid_parent="301" outputs="value:559.v"/>',
        '        <Node _name="File Dialog" inputs="start path:301.path,default name:557.fn,prompt:558.v,pattern (all files):559.v" outputs="selected path:560.p,exists:560.e,error out:560.err" uid="560" uid_parent="301"/>',

        # 用户取消对话框时不写文件
        '        <Structure _name="Case Structure" selectin="560.e" uid="400" uid_parent="301">',
        '          <Tunnel _id="In1" inputs="value:301.ch" uid="601" uid_parent="400"/>',
        '          <Tunnel _id="In2" inputs="value:301.vals" uid="602" uid_parent="400"/>',
        '          <Tunnel _id="In3" inputs="value:557.fn" uid="603" uid_parent="400"/>',
        '          <Tunnel _id="In4" inputs="value:560.p" uid="604" uid_parent="400"/>',
        '          <Tunnel _id="In5" inputs="value:560.err" uid="605" uid_parent="400"/>',
        '          <Tunnel _id="In6" inputs="value:301.group" uid="607" uid_parent="400"/>',
        '          <Tunnel _id="Out1" outputs="value:400.err" uid="606" uid_parent="400"/>',

        '          <CaseFrame selector="True" selectout="" uid="401" uid_parent="400">',
        '            <Tunnel _id="In1" outputs="value:401.ch" uid="611" uid_parent="401"/>',
        '            <Tunnel _id="In2" outputs="value:401.vals" uid="612" uid_parent="401"/>',
        '            <Tunnel _id="In3" outputs="value:401.fn" uid="613" uid_parent="401"/>',
        '            <Tunnel _id="In4" outputs="value:401.selp" uid="614" uid_parent="401"/>',
        '            <Tunnel _id="In5" outputs="value:401.err" uid="615" uid_parent="401"/>',
        '            <Tunnel _id="In6" outputs="value:401.group" uid="616" uid_parent="401"/>',
        '            <Constant _name="EmptyStrArr" type="array{string}" value="[]" uid="620" uid_parent="401" outputs="value:620.a"/>',
        '            <Constant _name="Tab" type="string" value="\\09" uid="621" uid_parent="401" outputs="value:621.v"/>',
        '            <Constant _name="FmtStr" type="string" value="%s" uid="622" uid_parent="401" outputs="value:622.v"/>',
        '            <Constant _name="FmtDbl" type="string" value="%.3f" uid="623" uid_parent="401" outputs="value:623.v"/>',
        '            <Constant _name="AppendFalse" type="bool" value="false" uid="624" uid_parent="401" outputs="value:624.v"/>',
        '            <Constant _name="AppendTrue" type="bool" value="true" uid="625" uid_parent="401" outputs="value:625.v"/>',
        '            <Node _name="Strip Path" inputs="path:401.selp" outputs="stripped path:630.dir,name:630.n" uid="630" uid_parent="401"/>',
        '            <Node _name="Build Path" inputs="base path:630.dir,name or relative path:401.fn" outputs="appended path:631.xlspath" uid="631" uid_parent="401"/>',
        '            <Node _name="Build Array" concat="true" inputs="array:620.a,element:401.group" outputs="appended array:632.h0" uid="632" uid_parent="401"/>',
        '            <Node _name="Build Array" concat="true" inputs="array:632.h0,array:401.ch" outputs="appended array:633.hdr" uid="633" uid_parent="401"/>',
        '            <Call target="Write Delimited Spreadsheet (UTF-8 String).vi" inputs="file path (dialog if empty):631.xlspath,format (%s):622.v,1D data:633.hdr,append to file? (new file\\3AF):624.v,delimiter (\\5Ct):621.v,error in (no error):401.err" outputs="error out:640.e" uid="640" uid_parent="401"/>',
        '            <Structure _name="For Loop" count="410.value" maxin="" maxout="" uid="410" uid_parent="401">',
        '              <Tunnel _id="In1" inputs="value:401.vals" mode="index" outputs="value:410.row" uid="411" uid_parent="410"/>',
        '              <Constant _name="ZeroPointOne" type="double" value="0.1" uid="412" uid_parent="410" outputs="value:412.v"/>',
        '              <Node _name="Multiply" inputs="x:410.value,y:412.v" outputs="x*y:413.t" uid="413" uid_parent="410"/>',
        '              <Node _name="Build Array" concat="true" inputs="element:413.t,array:410.row" outputs="appended array:414.numrow" uid="414" uid_parent="410"/>',
        '              <Tunnel _id="Out1" inputs="value:414.numrow" mode="index" outputs="value:415.data2d" uid="415" uid_parent="410"/>',
        '            </Structure>',
        '            <Call target="Write Delimited Spreadsheet (DBL).vi" inputs="file path (dialog if empty):631.xlspath,format (%.3f):623.v,2D data:415.data2d,append to file? (new file\\3AF):625.v,delimiter (\\5Ct):621.v,error in (no error):640.e" outputs="error out:641.e" uid="641" uid_parent="401"/>',
        '            <Tunnel _id="Out1" inputs="value:641.e" uid="642" uid_parent="401"/>',
        '          </CaseFrame>',
        '          <CaseFrame selector="False" selectout="" uid="402" uid_parent="400">',
        '            <Tunnel _id="In5" outputs="value:402.err" uid="652" uid_parent="402"/>',
        '            <Tunnel _id="Out1" inputs="value:402.err" uid="653" uid_parent="402"/>',
        '          </CaseFrame>',
        '        </Structure>',
        '        <Tunnel _id="Out1" inputs="value:400.err" uid="660" uid_parent="301"/>',
        '      </CaseFrame>',
        '      <CaseFrame selector="False" selectout="" uid="302" uid_parent="300">',
        '        <Tunnel _id="In4" outputs="value:302.err" uid="683" uid_parent="302"/>',
        '        <Tunnel _id="Out1" inputs="value:302.err" uid="684" uid_parent="302"/>',
        '      </CaseFrame>',
        '    </Structure>',

        '    <Constant _name="Wait100" type="int32" value="100" uid="130" uid_parent="100" outputs="value:130.v"/>',
        '    <Node _name="Wait (ms)" inputs="milliseconds to wait:130.v" outputs="millisecond timer value:131.t" uid="131" uid_parent="100"/>',
        '  </Structure>',
        '</VI>',
    ]
    text = '\n'.join(L)
    open(OUT_XML, 'w', encoding='utf-8').write(text)
    open(VAL_XML, 'w', encoding='utf-8').write(text.replace(' utf8="true"', ''))
    # grpc 版本：用真实中文，去掉 utf8 属性（NI 生成器直接吃 UTF-8）
    grpc_text = text.replace(' utf8="true"', '')
    for cn in ['数据文件夹', '数据导出.xls']:
        grpc_text = grpc_text.replace(_gl(cn), cn)
    open(GRPC_XML, 'w', encoding='utf-8').write(grpc_text)
    print('written', OUT_XML, 'lines', len(L), 'grpc copy', GRPC_XML)


if __name__ == '__main__':
    gen()
