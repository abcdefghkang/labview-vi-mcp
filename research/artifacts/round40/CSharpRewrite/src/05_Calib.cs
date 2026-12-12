using System;
using System.Collections.Generic;
using System.Drawing;
using System.Windows.Forms;

namespace ApscTest
{
    // 计量校准：线性拟合 y = K*x + B，读写全局校准系数，写回 CSV
    public class CalibPanel : Panel
    {
        private DataGridView dgv;
        private TextBox tbK, tbB;
        private Label lbResult;

        public CalibPanel()
        {
            this.Dock = DockStyle.Fill;
            Panel top = new Panel(); top.Dock = DockStyle.Top; top.Height = 90;

            Label l1 = new Label(); l1.Text = "通道:"; l1.Location = new Point(10, 12); l1.Size = new Size(50, 24);
            ComboBox cb = new ComboBox(); cb.Location = new Point(60, 9); cb.Size = new Size(300, 26);
            cb.DropDownStyle = ComboBoxStyle.DropDownList;
            cb.DisplayMember = "Name";

            List<SignalDef> ai = App.SignalList("AI");
            int n = Math.Min(40, ai.Count);
            for (int i = 0; i < n; i++) cb.Items.Add(ai[i]);
            if (cb.Items.Count > 0) cb.SelectedIndex = 0;

            Label lk = new Label(); lk.Text = "K:"; lk.Location = new Point(380, 12); lk.Size = new Size(30, 24);
            tbK = new TextBox(); tbK.Location = new Point(410, 9); tbK.Size = new Size(90, 26);
            Label lb = new Label(); lb.Text = "B:"; lb.Location = new Point(515, 12); lb.Size = new Size(30, 24);
            tbB = new TextBox(); tbB.Location = new Point(545, 9); tbB.Size = new Size(90, 26);

            Button btnFit = new Button(); btnFit.Text = "线性拟合"; btnFit.Location = new Point(660, 8); btnFit.Size = new Size(100, 28);
            Button btnApply = new Button(); btnApply.Text = "应用到全局"; btnApply.Location = new Point(770, 8); btnApply.Size = new Size(110, 28);
            btnFit.Click += delegate(object s, EventArgs e) { Fit(cb.SelectedItem as SignalDef); };
            btnApply.Click += delegate(object s, EventArgs e) { Apply(cb.SelectedItem as SignalDef); };

            lbResult = new Label(); lbResult.Location = new Point(10, 50); lbResult.Size = new Size(850, 30);
            lbResult.ForeColor = Color.DimGray;

            top.Controls.Add(l1); top.Controls.Add(cb); top.Controls.Add(lk); top.Controls.Add(tbK);
            top.Controls.Add(lb); top.Controls.Add(tbB); top.Controls.Add(btnFit); top.Controls.Add(btnApply);
            top.Controls.Add(lbResult);

            dgv = new DataGridView();
            dgv.Dock = DockStyle.Fill;
            dgv.AllowUserToAddRows = false;
            dgv.RowHeadersVisible = false;
            dgv.ColumnCount = 2;
            dgv.Columns[0].HeaderText = "标准值 X";
            dgv.Columns[1].HeaderText = "测量值 Y";
            for (int i = 0; i < 5; i++) dgv.Rows.Add("", "");

            this.Controls.Add(dgv); this.Controls.Add(top);
        }

        private void Fit(SignalDef s)
        {
            if (s == null) return;
            double sx = 0, sy = 0, sxx = 0, sxy = 0;
            int count = 0;
            for (int i = 0; i < dgv.Rows.Count; i++)
            {
                string xs = dgv.Rows[i].Cells[0].Value == null ? "" : dgv.Rows[i].Cells[0].Value.ToString();
                string ys = dgv.Rows[i].Cells[1].Value == null ? "" : dgv.Rows[i].Cells[1].Value.ToString();
                double x, y;
                if (!double.TryParse(xs, out x) || !double.TryParse(ys, out y)) continue;
                sx += x; sy += y; sxx += x * x; sxy += x * y; count++;
            }
            if (count < 2)
            {
                lbResult.Text = "至少需要 2 组有效数据。";
                return;
            }
            double k = (count * sxy - sx * sy) / (count * sxx - sx * sx);
            double b = (sy - k * sx) / count;
            tbK.Text = k.ToString("F6");
            tbB.Text = b.ToString("F6");
            lbResult.Text = "拟合完成：" + count + " 点，y = " + k.ToString("F6") + " * x + " + b.ToString("F6");
            VarBus.Set("CALIB." + s.SignalId + ".K", k);
            VarBus.Set("CALIB." + s.SignalId + ".B", b);
        }

        private void Apply(SignalDef s)
        {
            if (s == null) return;
            double k, b;
            if (!double.TryParse(tbK.Text, out k) || !double.TryParse(tbB.Text, out b))
            {
                lbResult.Text = "K / B 不是有效数字。";
                return;
            }
            VarBus.Set("CALIB." + s.SignalId + ".K", k);
            VarBus.Set("CALIB." + s.SignalId + ".B", b);
            lbResult.Text = "已写入全局: " + s.SignalId + " K=" + k.ToString("F6") + " B=" + b.ToString("F6");
        }
    }
}
