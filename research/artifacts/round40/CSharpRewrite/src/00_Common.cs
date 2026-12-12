using System;
using System.Collections.Generic;
using System.Data;
using System.Globalization;
using System.IO;
using System.Text;

namespace ApscTest
{
    // 信号定义：对应 AI/DI/AO/DO Config.csv 一行
    public sealed class SignalDef
    {
        public string Index;
        public string SignalId;
        public string Name;
        public string Unit;
        public string Board;
        public string Channel;
        public double AiMax;
        public double AiMin;
        public double SensorMax;
        public double SensorMin;
        public double CalK;
        public double CalB;
        public double Gk;
        public double Gb;
        public double Kk;
        public double Bb;
        public double FullScale;
        public string ParamName;
        public string Formula;
        public bool Visible;
        public bool Save;

        public override string ToString() { return Name; }
    }

    public sealed class UserInfo
    {
        public int Id;
        public string Name;
        public string Password;
        public string Right;
        public string Created;
    }

    // 全局变量槽：值 + 版本号。模块靠版本号变化检测，替代队列。
    public sealed class VarSlot
    {
        public object Value;
        public long Version;
        public DateTime Time;
    }

    public static class VarBus
    {
        private static readonly Dictionary<string, VarSlot> Slots = new Dictionary<string, VarSlot>();
        private static readonly object LockObj = new object();

        public static long Set(string name, object value)
        {
            lock (LockObj)
            {
                VarSlot s;
                if (!Slots.TryGetValue(name, out s))
                {
                    s = new VarSlot();
                    Slots[name] = s;
                }
                s.Value = value;
                s.Version++;
                s.Time = DateTime.Now;
                return s.Version;
            }
        }

        public static object Get(string name)
        {
            lock (LockObj)
            {
                VarSlot s;
                if (Slots.TryGetValue(name, out s)) return s.Value;
                return null;
            }
        }

        public static T Get<T>(string name, T defaultValue)
        {
            object v = Get(name);
            if (v == null) return defaultValue;
            if (v is T) return (T)v;
            try { return (T)Convert.ChangeType(v, typeof(T)); }
            catch { return defaultValue; }
        }

        public static long Version(string name)
        {
            lock (LockObj)
            {
                VarSlot s;
                if (Slots.TryGetValue(name, out s)) return s.Version;
                return 0;
            }
        }

        // 值改变检测：返回 true 表示自 lastVersion 之后有新值
        public static bool Changed(string name, long lastVersion)
        {
            return Version(name) > lastVersion;
        }

        public static string[] Names
        {
            get
            {
                lock (LockObj)
                {
                    string[] a = new string[Slots.Count];
                    Slots.Keys.CopyTo(a, 0);
                    Array.Sort(a);
                    return a;
                }
            }
        }

        public static int Count
        {
            get { lock (LockObj) { return Slots.Count; } }
        }

        public static void Clear()
        {
            lock (LockObj) { Slots.Clear(); }
        }
    }

    // 全局配置：启动时一次读全，之后所有模块从此处取，不再回查文件/数据库
    public static class App
    {
        public static string CfgRoot = "";
        public static string MdbPath = "";
        public static string IniPath = "";
        public static string ExeDir = "";
        public static bool Initialized = false;
        public static string InitLog = "";
        public static UserInfo CurrentUser = null;

        public static Dictionary<string, string> Ini = new Dictionary<string, string>();
        public static Dictionary<string, DataTable> Tables = new Dictionary<string, DataTable>();
        public static Dictionary<string, List<SignalDef>> Signals = new Dictionary<string, List<SignalDef>>();

        public static string IniGet(string section, string key)
        {
            string v;
            if (Ini.TryGetValue(section + "." + key, out v)) return v;
            return "";
        }

        public static DataTable Table(string name)
        {
            DataTable t;
            if (Tables.TryGetValue(name, out t)) return t;
            return null;
        }

        public static List<SignalDef> SignalList(string kind)
        {
            List<SignalDef> l;
            if (Signals.TryGetValue(kind, out l)) return l;
            return new List<SignalDef>();
        }

        public static void Log(string s)
        {
            InitLog += "[" + DateTime.Now.ToString("HH:mm:ss") + "] " + s + "\r\n";
        }
    }

    public static class PathUtil
    {
        // 从 exe 目录向上找配置根目录：含 TestData.mdb 的文件夹
        public static string FindCfgRoot(string exeDir)
        {
            List<string> candidates = new List<string>();
            string env = Environment.GetEnvironmentVariable("APSC_CFG_ROOT");
            if (!string.IsNullOrEmpty(env)) candidates.Add(env);
            candidates.Add(exeDir);
            candidates.Add(Path.Combine(exeDir, "资源配置"));
            candidates.Add(Path.Combine(exeDir, "..", "..", "产品测控软件 - 副本", "上位机程序", "协议控制", "资源配置"));
            candidates.Add(Path.Combine(exeDir, "..", "产品测控软件 - 副本", "上位机程序", "协议控制", "资源配置"));
            candidates.Add(@"D:\资源配置");
            candidates.Add(@"C:\Users\heiyashi\Desktop\161\产品测控软件\产品测控软件 - 副本\上位机程序\协议控制\资源配置");

            foreach (string c in candidates)
            {
                try
                {
                    string full = Path.GetFullPath(c);
                    if (File.Exists(Path.Combine(full, "TestData.mdb"))) return full;
                }
                catch { }
            }
            return "";
        }

        // 找信号 CSV：优先 INI 指定路径，否则从配置根向上搜
        public static string FindCsv(string iniPath, string fileName, string cfgRoot)
        {
            if (!string.IsNullOrEmpty(iniPath) && File.Exists(iniPath)) return iniPath;
            DirectoryInfo dir = new DirectoryInfo(cfgRoot);
            for (int i = 0; i < 8 && dir != null; i++)
            {
                string p = Path.Combine(dir.FullName, "资源配置", fileName);
                if (File.Exists(p)) return p;
                p = Path.Combine(dir.FullName, fileName);
                if (File.Exists(p)) return p;
                p = Path.Combine(dir.FullName, "下位机程序", "资源配置", fileName);
                if (File.Exists(p)) return p;
                dir = dir.Parent;
            }
            return "";
        }
    }

    public static class CsvUtil
    {
        public static string[] SplitLine(string line)
        {
            return line.Split(',');
        }

        public static double D(string[] a, int idx)
        {
            if (idx < 0 || idx >= a.Length) return 0;
            double v;
            if (double.TryParse(a[idx], NumberStyles.Any, CultureInfo.InvariantCulture, out v)) return v;
            return 0;
        }

        public static string S(string[] a, int idx)
        {
            if (idx < 0 || idx >= a.Length) return "";
            return a[idx].Trim().Trim('"');
        }
    }
}
