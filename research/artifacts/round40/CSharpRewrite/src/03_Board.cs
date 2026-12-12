using System;
using System.Collections.Generic;
using System.Data;
using System.Drawing;
using System.Text;
using System.Windows.Forms;

namespace ApscTest
{
    // 板卡监测：从全局配置列出所有板卡通道，检测状态；429 卡通过原生 DLL 探测
    public class BoardPanel : Panel
    {
        private TreeView tv;
        private RichTextBox rt;
        private Timer timer;
        private long lastVarVersion = 0;

        public BoardPanel()
        {
            this.Dock = DockStyle.Fill;
            SplitContainer sp = new SplitContainer();
            sp.Dock = DockStyle.Fill;
            sp.SplitterDistance = 400;
            sp.Orientation = Orientation.Vertical;

            tv = new TreeView(); tv.Dock = DockStyle.Fill;
            tv.Font = new Font("Microsoft YaHei", 9);
            rt = new RichTextBox(); rt.Dock = DockStyle.Fill; rt.ReadOnly = true;
            rt.Font = new Font("Consolas", 9);

            sp.Panel1.Controls.Add(tv);
            sp.Panel2.Controls.Add(rt);
            this.Controls.Add(sp);

            timer = new Timer(); timer.Interval = 1000;
            timer.Tick += new EventHandler(Timer_Tick);
            this.VisibleChanged += new EventHandler(BoardPanel_VisibleChanged);
            BuildTree();
        }

        private void BoardPanel_VisibleChanged(object sender, EventArgs e)
        {
            if (this.Visible) { timer.Start(); RefreshStatus(); }
            else timer.Stop();
        }

        private void Timer_Tick(object sender, EventArgs e)
        {
            // 值改变检测：全局 SYS.* 变化时刷新状态栏，不等队列
            if (VarBus.Changed("SYS.TargetIP", lastVarVersion))
            {
                lastVarVersion = VarBus.Version("SYS.TargetIP");
                RefreshStatus();
            }
        }

        private void BuildTree()
        {
            tv.Nodes.Clear();
            string[] kinds = new string[] { "AI", "DI", "AO", "DO" };
            foreach (string k in kinds)
            {
                List<SignalDef> list = App.SignalList(k);
                TreeNode root = new TreeNode(k + " (" + list.Count + " 点)");
                Dictionary<string, TreeNode> boards = new Dictionary<string, TreeNode>();
                foreach (SignalDef s in list)
                {
                    TreeNode bn;
                    if (!boards.TryGetValue(s.Board, out bn))
                    {
                        bn = new TreeNode(s.Board);
                        boards[s.Board] = bn;
                        root.Nodes.Add(bn);
                    }
                    TreeNode cn = new TreeNode("CH" + s.Channel + "  " + s.Name + " [" + s.Unit + "]");
                    cn.Tag = s;
                    bn.Nodes.Add(cn);
                }
                tv.Nodes.Add(root);
            }

            DataTable ports = App.Table("串口通道配置表");
            if (ports != null)
            {
                TreeNode p = new TreeNode("串口通道 (" + ports.Rows.Count + ")");
                foreach (DataRow r in ports.Rows)
                {
                    p.Nodes.Add(Val(r, "串口名称") + "  " + Val(r, "串口号") + "  " +
                                Val(r, "波特率") + "  " + Val(r, "协议版本"));
                }
                tv.Nodes.Add(p);
            }
            tv.ExpandAll();
        }

        private void RefreshStatus()
        {
            StringBuilder sb = new StringBuilder();
            sb.AppendLine("=== 全局配置（启动时一次读入，模块只读）===");
            sb.AppendLine("目标机名称  : " + VarBus.Get<string>("SYS.TargetName", ""));
            sb.AppendLine("目标机 IP   : " + VarBus.Get<string>("SYS.TargetIP", ""));
            sb.AppendLine("目标机端口  : " + VarBus.Get<string>("SYS.Port", ""));
            sb.AppendLine("System Tag  : " + VarBus.Get<string>("SYS.SystemTag", ""));
            sb.AppendLine("数据存储路径: " + VarBus.Get<string>("SYS.DataDir", ""));
            sb.AppendLine("全局变量个数: " + VarBus.Count);
            sb.AppendLine();
            sb.AppendLine("=== 数据库表（全部在内存）===");
            foreach (KeyValuePair<string, DataTable> kv in App.Tables)
                sb.AppendLine(kv.Key + " : " + kv.Value.Rows.Count + " 行");
            sb.AppendLine();
            sb.AppendLine("=== 429 驱动探测 ===");
            sb.AppendLine(Driver429.Probe());
            rt.Text = sb.ToString();
        }

        private static string Val(DataRow r, string col)
        {
            if (!r.Table.Columns.Contains(col)) return "";
            object v = r[col];
            return v == DBNull.Value ? "" : v.ToString();
        }
    }

    // 429 卡原生驱动调用：P/Invoke，找不到 DLL 时降级为"未安装"
    public static class Driver429
    {
        [System.Runtime.InteropServices.DllImport("AEC429A.dll", EntryPoint = "AEC429A_Open", CallingConvention = System.Runtime.InteropServices.CallingConvention.StdCall)]
        private static extern bool AEC429A_Open(out IntPtr h, byte cardId);

        [System.Runtime.InteropServices.DllImport("AEC429A.dll", EntryPoint = "AEC429A_Close", CallingConvention = System.Runtime.InteropServices.CallingConvention.StdCall)]
        private static extern bool AEC429A_Close(IntPtr h);

        [System.Runtime.InteropServices.DllImport("AEC429A.dll", EntryPoint = "AEC429A_GetCardSN", CallingConvention = System.Runtime.InteropServices.CallingConvention.StdCall)]
        private static extern uint AEC429A_GetCardSN(IntPtr h);

        public static string Probe()
        {
            StringBuilder sb = new StringBuilder();
            string dll = "AEC429A.dll";
            if (!System.IO.File.Exists(System.IO.Path.Combine(App.ExeDir, dll)))
            {
                sb.AppendLine("AEC429A.dll 未在程序目录，429 卡不可用（仿真模式）。");
                sb.AppendLine("原驱动位置: 上位机程序\\429通信\\神州飞航429_88\\...\\AEC429A.dll");
                return sb.ToString();
            }
            for (byte id = 0; id < 4; id++)
            {
                IntPtr h;
                try
                {
                    if (AEC429A_Open(out h, id))
                    {
                        sb.AppendLine("卡 " + id + " : 打开成功, SN=" + AEC429A_GetCardSN(h));
                        AEC429A_Close(h);
                    }
                    else sb.AppendLine("卡 " + id + " : 无设备");
                }
                catch (Exception ex)
                {
                    sb.AppendLine("卡 " + id + " : 调用失败 " + ex.Message);
                    break;
                }
            }
            return sb.ToString();
        }
    }
}
