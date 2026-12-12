using System;
using System.Windows.Forms;
using ApscTest;

class TestGui
{
    static int fail = 0;

    static void Check(string title, bool ok, string detail)
    {
        Console.WriteLine((ok ? "PASS " : "FAIL ") + title + " | " + detail);
        if (!ok) fail++;
    }

    static int Main()
    {
        string msg;
        bool init = InitModule.Run(out msg);

        LoginForm lf = new LoginForm();
        Check("LoginForm 构建", lf.Controls.Count >= 6, "控件数=" + lf.Controls.Count);

        BoardPanel bp = new BoardPanel();
        Check("BoardPanel 构建", bp.Controls.Count >= 1, "控件数=" + bp.Controls.Count);

        CurvePanel cp = new CurvePanel();
        Check("CurvePanel 构建", cp.Controls.Count >= 2, "控件数=" + cp.Controls.Count);

        CalibPanel ap = new CalibPanel();
        Check("CalibPanel 构建", ap.Controls.Count >= 2, "控件数=" + ap.Controls.Count);

        MainForm mf = new MainForm();
        TabControl tc = null;
        foreach (Control c in mf.Controls) if (c is TabControl) tc = (TabControl)c;
        Check("MainForm TabControl", tc != null && tc.TabPages.Count == 4,
            tc == null ? "无 TabControl" : "页数=" + tc.TabPages.Count);

        if (tc != null)
            for (int i = 0; i < tc.TabPages.Count; i++)
                Console.WriteLine("  TAB" + i + " " + tc.TabPages[i].Text + " 子控件=" + tc.TabPages[i].Controls.Count);

        Console.WriteLine("FAILED=" + fail);
        Environment.Exit(fail == 0 ? 0 : 1);
        return fail;
    }
}
