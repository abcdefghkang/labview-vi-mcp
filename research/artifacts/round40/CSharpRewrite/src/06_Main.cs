using System;
using System.Drawing;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace ApscTest
{
    public class MainForm : Form
    {
        private TabControl tab;
        private TextBox tbVars;
        private long lastVarVersion = 0;
        private volatile bool running = true;
        private Thread acqThread;

        public MainForm()
        {
            this.Text = "APS起动系统试验台产品测控软件 (C# 重构版)";
            this.StartPosition = FormStartPosition.CenterScreen;
            this.Size = new Size(1060, 720);

            MenuStrip menu = new MenuStrip();
            ToolStripMenuItem mSys = new ToolStripMenuItem("系统");
            mSys.DropDownItems.Add("重新初始化", null, new EventHandler(M_Reinit));
            mSys.DropDownItems.Add("查看初始化日志", null, new EventHandler(M_Log));
            mSys.DropDownItems.Add("退出", null, new EventHandler(M_Exit));
            menu.Items.Add(mSys);
            ToolStripMenuItem mAbout = new ToolStripMenuItem("关于");
            mAbout.Click += new EventHandler(M_About);
            menu.Items.Add(mAbout);
            this.MainMenuStrip = menu;

            tab = new TabControl();
            tab.Dock = DockStyle.Fill;
            AddTab("板卡监测 / 全局状态", new BoardPanel());
            AddTab("实时曲线", new CurvePanel());
            AddTab("计量校准", new CalibPanel());

            tbVars = new TextBox();
            tbVars.Multiline = true;
            tbVars.ReadOnly = true;
            tbVars.Dock = DockStyle.Fill;
            tbVars.ScrollBars = ScrollBars.Both;
            tbVars.Font = new Font("Consolas", 9);
            AddTab("全局变量监视", tbVars);

            StatusStrip ss = new StatusStrip();
            ss.Items.Add(new ToolStripStatusLabel("用户: " + (App.CurrentUser == null ? "未登录" : App.CurrentUser.Name)));
            ss.Items.Add(new ToolStripStatusLabel("权限: " + (App.CurrentUser == null ? "-" : App.CurrentUser.Right)));
            ss.Items.Add(new ToolStripStatusLabel("全局变量: " + VarBus.Count));

            this.Controls.Add(tab);
            this.Controls.Add(ss);
            this.Controls.Add(menu);

            System.Windows.Forms.Timer tv = new System.Windows.Forms.Timer(); tv.Interval = 800;
            tv.Tick += new EventHandler(Tv_Tick); tv.Start();

            StartSimAcq();
            this.FormClosing += new FormClosingEventHandler(MainForm_FormClosing);
        }

        private void AddTab(string title, Control content)
        {
            TabPage p = new TabPage(title);
            content.Dock = DockStyle.Fill;
            p.Controls.Add(content);
            tab.Controls.Add(p);
        }

        private void Tv_Tick(object sender, EventArgs e)
        {
            // 全局值变化检测驱动刷新，无队列
            long all = 0;
            foreach (string n in VarBus.Names) all += VarBus.Version(n);
            if (all == lastVarVersion) return;
            lastVarVersion = all;

            StringBuilder sb = new StringBuilder();
            sb.AppendLine("全局变量总数: " + VarBus.Count);
            sb.AppendLine("--------------------------------------------------");
            foreach (string n in VarBus.Names)
            {
                object v = VarBus.Get(n);
                sb.AppendLine(n.PadRight(34) + " v" + VarBus.Version(n) + "  " + (v == null ? "<null>" : v.ToString()));
            }
            tbVars.Text = sb.ToString();
        }

        // 演示采集线程：模拟硬件往全局写值，验证"写全局 -> 模块检测变化 -> 刷新"链路
        // 接真实硬件时，把这里替换为 DAQmx/429 采集写入同名全局键即可
        private void StartSimAcq()
        {
            acqThread = new Thread(new ThreadStart(AcqLoop));
            acqThread.IsBackground = true;
            acqThread.Start();
        }

        private void AcqLoop()
        {
            int k = 0;
            Random rnd = new Random();
            while (running)
            {
                for (int i = 0; i < 8; i++)
                {
                    double v = 20 + 10 * Math.Sin((k + i * 5) / 30.0) + rnd.NextDouble() * 0.5;
                    CurvePanel.PushSample(i, v);
                }
                k++;
                Thread.Sleep(100);
            }
        }

        private void MainForm_FormClosing(object sender, FormClosingEventArgs e)
        {
            running = false;
        }

        private void M_Reinit(object sender, EventArgs e)
        {
            string msg;
            if (InitModule.Run(out msg))
                MessageBox.Show(msg + "\n全局变量已重建 " + VarBus.Count + " 项。", "初始化");
            else
                MessageBox.Show(msg + "\n" + App.InitLog, "初始化", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }

        private void M_Log(object sender, EventArgs e)
        {
            MessageBox.Show(App.InitLog, "初始化日志");
        }

        private void M_Exit(object sender, EventArgs e)
        {
            this.Close();
        }

        private void M_About(object sender, EventArgs e)
        {
            MessageBox.Show("C# 重构版\n\n架构：启动一次读取 INI + 11 张数据库表 + 4 类信号 CSV 到全局；\n各模块从全局取值，靠版本号变化检测刷新，不使用队列。", "关于");
        }
    }

    public static class Program
    {
        [STAThread]
        public static void Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            string msg;
            bool ok = InitModule.Run(out msg);

            if (args.Length > 0 && args[0] == "--check")
            {
                Console.WriteLine(msg);
                Console.WriteLine(App.InitLog);
                Console.WriteLine("初始化状态: " + ok);
                Console.WriteLine("全局变量: " + VarBus.Count);
                return;
            }

            if (!ok)
            {
                if (MessageBox.Show("初始化部分失败：\n" + App.InitLog + "\n仍要继续吗？", "初始化警告",
                    MessageBoxButtons.YesNo, MessageBoxIcon.Warning) != DialogResult.Yes) return;
            }

            LoginForm login = new LoginForm();
            if (login.ShowDialog() == DialogResult.OK)
            {
                Application.Run(new MainForm());
            }
        }
    }
}
