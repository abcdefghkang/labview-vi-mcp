using System;
using System.Data;
using System.Windows.Forms;
using System.Drawing;

namespace ApscTest
{
    // 登录模块：只从全局缓存的用户表校验，不访问数据库
    public static class LoginModule
    {
        public static bool Check(string user, string pass, out UserInfo info, out string message)
        {
            info = null;
            DataTable t = App.Table("01_用户管理");
            if (t == null)
            {
                message = "用户表未加载，请先执行初始化。";
                return false;
            }
            for (int i = 0; i < t.Rows.Count; i++)
            {
                DataRow r = t.Rows[i];
                string n = Get(r, "用户名");
                string p = Get(r, "用户密码");
                if (n == user)
                {
                    if (p != pass)
                    {
                        message = "密码错误。";
                        return false;
                    }
                    info = new UserInfo();
                    info.Id = GetInt(r, "ID");
                    info.Name = n;
                    info.Password = p;
                    info.Right = Get(r, "用户权限");
                    info.Created = Get(r, "创建时间");
                    message = "登录成功：" + info.Right;
                    return true;
                }
            }
            message = "用户不存在。";
            return false;
        }

        private static string Get(DataRow r, string col)
        {
            if (!r.Table.Columns.Contains(col)) return "";
            object v = r[col];
            return v == DBNull.Value ? "" : v.ToString().Trim();
        }

        private static int GetInt(DataRow r, string col)
        {
            string s = Get(r, col);
            int v;
            if (int.TryParse(s, out v)) return v;
            return 0;
        }
    }

    public class LoginForm : Form
    {
        private TextBox tbUser;
        private TextBox tbPass;
        private Button btnOk;
        private Button btnCancel;
        private Label lbInfo;
        public UserInfo Result = null;

        public LoginForm()
        {
            this.Text = "系统登录 - APS起动系统试验台";
            this.StartPosition = FormStartPosition.CenterScreen;
            this.FormBorderStyle = FormBorderStyle.FixedDialog;
            this.MaximizeBox = false;
            this.ClientSize = new Size(390, 250);

            Label l1 = new Label(); l1.Text = "用户名："; l1.Location = new Point(30, 45); l1.Size = new Size(75, 25);
            Label l2 = new Label(); l2.Text = "密码："; l2.Location = new Point(30, 85); l2.Size = new Size(75, 25);

            tbUser = new TextBox(); tbUser.Location = new Point(105, 42); tbUser.Size = new Size(240, 26); tbUser.Text = "admin";
            tbPass = new TextBox(); tbPass.Location = new Point(105, 82); tbPass.Size = new Size(240, 26);
            tbPass.UseSystemPasswordChar = true; tbPass.Text = "123";

            btnOk = new Button(); btnOk.Text = "登录"; btnOk.Location = new Point(105, 135); btnOk.Size = new Size(110, 34);
            btnCancel = new Button(); btnCancel.Text = "取消"; btnCancel.Location = new Point(235, 135); btnCancel.Size = new Size(110, 34);
            btnOk.Click += new EventHandler(BtnOk_Click);
            btnCancel.Click += new EventHandler(BtnCancel_Click);

            lbInfo = new Label();
            lbInfo.Text = "初始化: " + (App.Initialized ? "成功" : "部分失败") + "  用户表: " +
                (App.Table("01_用户管理") == null ? 0 : App.Table("01_用户管理").Rows.Count) + " 人";
            lbInfo.Location = new Point(30, 190); lbInfo.Size = new Size(330, 40);
            lbInfo.ForeColor = Color.DimGray;

            this.Controls.Add(l1); this.Controls.Add(l2);
            this.Controls.Add(tbUser); this.Controls.Add(tbPass);
            this.Controls.Add(btnOk); this.Controls.Add(btnCancel); this.Controls.Add(lbInfo);
            this.AcceptButton = btnOk;
            this.CancelButton = btnCancel;
        }

        private void BtnOk_Click(object sender, EventArgs e)
        {
            UserInfo info;
            string msg;
            if (LoginModule.Check(tbUser.Text.Trim(), tbPass.Text, out info, out msg))
            {
                Result = info;
                App.CurrentUser = info;
                VarBus.Set("SYS.User", info.Name);
                VarBus.Set("SYS.Right", info.Right);
                this.DialogResult = DialogResult.OK;
                this.Close();
            }
            else
            {
                MessageBox.Show(msg, "登录失败", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
        }

        private void BtnCancel_Click(object sender, EventArgs e)
        {
            this.DialogResult = DialogResult.Cancel;
            this.Close();
        }
    }
}
