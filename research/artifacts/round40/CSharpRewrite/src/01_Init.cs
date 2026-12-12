using System;
using System.Collections.Generic;
using System.Data;
using System.Data.OleDb;
using System.IO;
using System.Text;

namespace ApscTest
{
    // 系统初始化：一次性把 INI + 数据库 + CSV 全部读入全局，之后模块只读内存
    public static class InitModule
    {
        public static string[] DbTables = new string[] {
            "01_用户管理", "APS系统运行命令表", "EVENT数据包",
            "HMC码0数据包定义", "HMC码1数据包定义", "串口通道配置表",
            "串口消息描述表", "协议版本加载", "协议信号解析定义表",
            "循环故障码", "粘贴错误"
        };

        public static bool Run(out string message)
        {
            App.InitLog = "";
            App.Ini.Clear();
            App.Tables.Clear();
            App.Signals.Clear();

            App.ExeDir = AppDomain.CurrentDomain.BaseDirectory;
            string root = PathUtil.FindCfgRoot(App.ExeDir);
            if (root.Length == 0)
            {
                message = "找不到配置根目录（含 TestData.mdb）。";
                App.Log(message);
                return false;
            }
            App.CfgRoot = root;
            App.MdbPath = Path.Combine(root, "TestData.mdb");
            App.Log("配置根目录: " + root);

            bool allOk = true;

            // 1) INI：下位机资源配置或上位机协议控制目录下
            string iniPath = FindIni(root);
            App.IniPath = iniPath;
            if (iniPath.Length > 0 && File.Exists(iniPath))
            {
                if (ReadIni(iniPath)) App.Log("INI 读取完成: " + Path.GetFileName(iniPath));
                else { App.Log("INI 读取失败: " + iniPath); allOk = false; }
            }
            else
            {
                App.Log("警告: 未找到 System Config.ini");
                allOk = false;
            }

            // 2) 数据库：11 张表一次全读进内存
            try
            {
                string conn = "Provider=Microsoft.ACE.OLEDB.12.0;Data Source=" + App.MdbPath + ";Persist Security Info=False;";
                using (OleDbConnection c = new OleDbConnection(conn))
                {
                    c.Open();
                    foreach (string t in DbTables)
                    {
                        try
                        {
                            using (OleDbDataAdapter da = new OleDbDataAdapter("SELECT * FROM [" + t + "]", c))
                            {
                                DataTable dt = new DataTable(t);
                                da.Fill(dt);
                                App.Tables[t] = dt;
                                App.Log("数据库表 " + t + ": " + dt.Rows.Count + " 行 / " + dt.Columns.Count + " 列");
                                VarBus.Set("DB." + t + ".Rows", dt.Rows.Count);
                            }
                        }
                        catch (Exception ex)
                        {
                            App.Log("数据库表读取失败 " + t + ": " + ex.Message);
                            allOk = false;
                        }
                    }
                    c.Close();
                }
            }
            catch (Exception ex)
            {
                App.Log("数据库连接失败: " + ex.Message);
                allOk = false;
            }

            // 3) CSV：AI/DI/AO/DO 信号配置
            string[] kinds = new string[] { "AI", "DI", "AO", "DO" };
            foreach (string k in kinds)
            {
                string file = k + " Config.csv";
                string iniKey = k + "信号配置文件路径";
                string p = PathUtil.FindCsv(App.IniGet("信号配置文件路径", iniKey), file, root);
                if (p.Length == 0 || !File.Exists(p))
                {
                    App.Log("警告: 未找到 " + file);
                    allOk = false;
                    continue;
                }
                List<SignalDef> list = ReadSignalCsv(p);
                App.Signals[k] = list;
                App.Log("信号配置 " + k + ": " + list.Count + " 点 (" + Path.GetFileName(p) + ")");
                VarBus.Set("CSV." + k + ".Count", list.Count);
            }

            // 4) 关键系统参数写入全局，供各模块直接引用
            VarBus.Set("SYS.TargetName", App.IniGet("系统信息", "目标机名称"));
            VarBus.Set("SYS.TargetIP", App.IniGet("系统信息", "目标机IP"));
            VarBus.Set("SYS.Port", App.IniGet("系统信息", "目标机端口"));
            VarBus.Set("SYS.SystemTag", App.IniGet("系统信息", "System Tag"));
            VarBus.Set("SYS.DataDir", App.IniGet("数据存储路径", "数据存储路径"));

            App.Initialized = allOk;
            VarBus.Set("SYS.Initialized", allOk);
            message = allOk ? "初始化完成" : "初始化完成（部分项失败，见日志）";
            App.Log(message);
            return allOk;
        }

        private static string FindIni(string root)
        {
            string[] cand = new string[] {
                Path.Combine(root, "System Config.ini"),
                Path.Combine(root, "..", "..", "..", "下位机程序", "资源配置", "System Config.ini"),
                Path.Combine(App.ExeDir, "System Config.ini")
            };
            foreach (string c in cand)
            {
                try
                {
                    string f = Path.GetFullPath(c);
                    if (File.Exists(f)) return f;
                }
                catch { }
            }
            // 递归找
            try
            {
                DirectoryInfo d = new DirectoryInfo(App.ExeDir);
                for (int i = 0; i < 7 && d != null; i++)
                {
                    string p = Path.Combine(d.FullName, "下位机程序", "资源配置", "System Config.ini");
                    if (File.Exists(p)) return p;
                    d = d.Parent;
                }
            }
            catch { }
            return "";
        }

        private static bool ReadIni(string path)
        {
            try
            {
                string section = "";
                string[] lines = File.ReadAllLines(path, Encoding.Default);
                foreach (string raw in lines)
                {
                    string line = raw.Trim();
                    if (line.Length == 0 || line[0] == ';' || line[0] == '#') continue;
                    if (line[0] == '[' && line[line.Length - 1] == ']')
                    {
                        section = line.Substring(1, line.Length - 2).Trim();
                        continue;
                    }
                    int eq = line.IndexOf('=');
                    if (eq <= 0) continue;
                    string key = line.Substring(0, eq).Trim();
                    string val = line.Substring(eq + 1).Trim();
                    if (val.Length >= 2 && val[0] == '"' && val[val.Length - 1] == '"')
                        val = val.Substring(1, val.Length - 2);
                    App.Ini[section + "." + key] = val;
                }
                return true;
            }
            catch (Exception ex)
            {
                App.Log("INI 解析异常: " + ex.Message);
                return false;
            }
        }

        private static List<SignalDef> ReadSignalCsv(string path)
        {
            List<SignalDef> list = new List<SignalDef>();
            try
            {
                string[] lines = File.ReadAllLines(path, Encoding.Default);
                for (int i = 1; i < lines.Length; i++)
                {
                    if (lines[i].Trim().Length == 0) continue;
                    string[] a = CsvUtil.SplitLine(lines[i]);
                    if (a.Length < 20) continue;
                    SignalDef s = new SignalDef();
                    s.Index = CsvUtil.S(a, 0);
                    s.SignalId = CsvUtil.S(a, 1);
                    s.Name = CsvUtil.S(a, 2);
                    s.Unit = CsvUtil.S(a, 3);
                    s.Board = CsvUtil.S(a, 4);
                    s.Channel = CsvUtil.S(a, 5);
                    s.AiMax = CsvUtil.D(a, 6);
                    s.AiMin = CsvUtil.D(a, 7);
                    s.SensorMax = CsvUtil.D(a, 8);
                    s.SensorMin = CsvUtil.D(a, 9);
                    s.CalK = CsvUtil.D(a, 10);
                    s.CalB = CsvUtil.D(a, 11);
                    s.Gk = CsvUtil.D(a, 12);
                    s.Gb = CsvUtil.D(a, 13);
                    s.Kk = CsvUtil.D(a, 14);
                    s.Bb = CsvUtil.D(a, 15);
                    s.FullScale = CsvUtil.D(a, 16);
                    s.ParamName = CsvUtil.S(a, 17);
                    s.Formula = CsvUtil.S(a, 18);
                    s.Visible = CsvUtil.S(a, 19) == "Y";
                    s.Save = a.Length > 20 && CsvUtil.S(a, 20) == "Y";
                    list.Add(s);
                }
            }
            catch (Exception ex)
            {
                App.Log("CSV 解析异常 " + Path.GetFileName(path) + ": " + ex.Message);
            }
            return list;
        }
    }
}
