using System;
using ApscTest;

class TestLogin
{
    static int Main(string[] args)
    {
        string msg;
        bool ok = InitModule.Run(out msg);
        if (!ok) { Console.WriteLine("INIT FAIL: " + msg); return 2; }

        UserInfo info;
        string m;
        int fail = 0;

        // 1) admin/123 -> 管理员
        if (!LoginModule.Check("admin", "123", out info, out m) || info.Right != "管理员")
        { Console.WriteLine("FAIL admin/123 : " + m); fail++; }
        else Console.WriteLine("PASS admin/123 -> " + info.Right);

        // 2) test/123 -> 测试员
        if (!LoginModule.Check("test", "123", out info, out m) || info.Right != "测试员")
        { Console.WriteLine("FAIL test/123 : " + m); fail++; }
        else Console.WriteLine("PASS test/123 -> " + info.Right);

        // 3) 错误密码
        if (LoginModule.Check("admin", "wrong", out info, out m))
        { Console.WriteLine("FAIL wrong password should reject"); fail++; }
        else Console.WriteLine("PASS wrong password -> reject (" + m + ")");

        // 4) 不存在用户
        if (LoginModule.Check("nobody", "123", out info, out m))
        { Console.WriteLine("FAIL unknown user should reject"); fail++; }
        else Console.WriteLine("PASS unknown user -> reject (" + m + ")");

        // 5) 全局变量值变化检测
        long v1 = VarBus.Version("AI.0");
        CurvePanel.PushSample(0, 12.34);
        bool changed = VarBus.Changed("AI.0", v1);
        double val = VarBus.Get<double>("AI.0", -1);
        if (!changed || Math.Abs(val - 12.34) > 1e-9)
        { Console.WriteLine("FAIL varbus change detection"); fail++; }
        else Console.WriteLine("PASS varbus change detection -> " + val);

        Console.WriteLine("TOTAL " + (5 - fail) + "/5 passed");
        return fail == 0 ? 0 : 1;
    }
}
