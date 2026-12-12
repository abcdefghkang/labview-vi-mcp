using System;
using System.Collections.Generic;
using System.Drawing;
using System.Windows.Forms;

namespace ApscTest
{
    // 曲线图：不依赖第三方图表控件，GDI+ 自绘；数据靠全局值变化检测驱动（无队列）
    public class CurvePanel : Panel
    {
        private ComboBox cbSignal;
        private CheckBox cbRun;
        private PictureBox pic;
        private Timer timer;
        private readonly List<double> buf = new List<double>();
        private long lastVersion = 0;
        private int tickCount = 0;

        public CurvePanel()
        {
            this.Dock = DockStyle.Fill;
            Panel top = new Panel(); top.Dock = DockStyle.Top; top.Height = 40;
            Label l = new Label(); l.Text = "信号:"; l.Location = new Point(10, 12); l.Size = new Size(45, 24);

            cbSignal = new ComboBox(); cbSignal.Location = new Point(55, 9); cbSignal.Size = new Size(360, 26);
            cbSignal.DropDownStyle = ComboBoxStyle.DropDownList;

            cbRun = new CheckBox(); cbRun.Text = "运行（值变化检测）"; cbRun.Location = new Point(430, 12); cbRun.Size = new Size(200, 24);
            cbRun.Checked = true;

            pic = new PictureBox(); pic.Dock = DockStyle.Fill;
            pic.Paint += new PaintEventHandler(Pic_Paint);

            top.Controls.Add(l); top.Controls.Add(cbSignal); top.Controls.Add(cbRun);
            this.Controls.Add(pic); this.Controls.Add(top);

            LoadSignals();
            if (cbSignal.Items.Count > 0) cbSignal.SelectedIndex = 0;

            timer = new Timer(); timer.Interval = 100;
            timer.Tick += new EventHandler(Timer_Tick);
            timer.Start();
            this.VisibleChanged += new EventHandler(CurvePanel_VisibleChanged);
        }

        private void CurvePanel_VisibleChanged(object sender, EventArgs e)
        {
            if (this.Visible) timer.Start(); else timer.Stop();
        }

        private void LoadSignals()
        {
            cbSignal.Items.Clear();
            List<SignalDef> list = App.SignalList("AI");
            int n = Math.Min(40, list.Count);
            for (int i = 0; i < n; i++)
            {
                cbSignal.Items.Add(list[i].Name + " (" + list[i].Unit + ")");
            }
        }

        private void Timer_Tick(object sender, EventArgs e)
        {
            if (!cbRun.Checked || cbSignal.SelectedIndex < 0) return;

            // 数据源：演示用模拟量写全局；真实硬件时由采集模块写同名全局键
            // 模块只读全局变量 + 检测版本号，完全不依赖队列
            string key = "AI." + cbSignal.SelectedIndex;
            long v = VarBus.Version(key);
            if (v <= lastVersion) { return; }
            lastVersion = v;

            double val = VarBus.Get<double>(key, 0);
            buf.Add(val);
            if (buf.Count > 400) buf.RemoveAt(0);
            pic.Invalidate();
        }

        // 供外部（采集线程/按钮）写入全局，模拟真实采集
        public static void PushSample(int channel, double value)
        {
            VarBus.Set("AI." + channel, value);
        }

        private void Pic_Paint(object sender, PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            g.Clear(Color.White);
            int w = pic.Width, h = pic.Height;
            if (w < 10 || h < 10) return;

            using (Pen grid = new Pen(Color.FromArgb(230, 230, 230)))
            {
                for (int x = 0; x < w; x += 40) g.DrawLine(grid, x, 0, x, h);
                for (int y = 0; y < h; y += 40) g.DrawLine(grid, 0, y, w, y);
            }

            if (buf.Count == 0)
            {
                using (Font f = new Font("Microsoft YaHei", 10))
                    g.DrawString("等待数据…（勾选运行后，全局值变化即刷新）", f, Brushes.Gray, 20, 20);
                return;
            }

            double min = double.MaxValue, max = double.MinValue;
            foreach (double d in buf) { if (d < min) min = d; if (d > max) max = d; }
            if (max - min < 1e-9) { min -= 1; max += 1; }
            double pad = (max - min) * 0.1; min -= pad; max += pad;

            using (Pen pen = new Pen(Color.FromArgb(0, 110, 200), 2))
            {
                for (int i = 1; i < buf.Count; i++)
                {
                    float x1 = (float)(w * (i - 1) / 400.0);
                    float x2 = (float)(w * i / 400.0);
                    float y1 = (float)(h - (buf[i - 1] - min) / (max - min) * h);
                    float y2 = (float)(h - (buf[i] - min) / (max - min) * h);
                    g.DrawLine(pen, x1, y1, x2, y2);
                }
            }
            using (Font f = new Font("Microsoft YaHei", 9))
            {
                g.DrawString("当前: " + buf[buf.Count - 1].ToString("F3"), f, Brushes.Black, 10, 10);
                g.DrawString("最大: " + max.ToString("F3") + "   最小: " + min.ToString("F3"), f, Brushes.Gray, 10, 30);
            }
        }
    }
}
