// settings.json format shared by the NT8 add-on (NtBroker.cs, AnkhSettings) and the installer (setup/Install-AnkhReflect.ps1).
// Pure C# (no NinjaTrader, no DPAPI): the DPAPI protect/unprotect step is injected, so the file format is unit-tested here.
// C# 7.3 / net48 compatible.
//
// File: Documents\NinjaTrader 8\AnkhReflect\settings.json, UTF-8 (BOM tolerated), one JSON object:
//   serverUrl (string), enabled (bool), secretProtected (string = base64 of DPAPI(utf8(secret), entropy utf8("AnkhReflect/v1"),
//   scope CurrentUser)), allowedAccounts (array of strings), maxOrdersPerAccountPerDay (int), autoSelfTestOnStart (bool),
//   selfTestedVersion (string, the add-on version whose Sim self-test already ran automatically).
// Unknown keys are ignored on read. The secret is never stored or logged in plain text.
using System;
using System.Collections.Generic;
using System.Text;

namespace AnkhReflect.Core
{
    public sealed class SettingsData
    {
        public string ServerUrl = "";
        public bool Enabled;
        public string SecretProtected = "";
        public List<string> AllowedAccounts = new List<string>();
        public int MaxOrdersPerAccountPerDay;
        public bool AutoSelfTestOnStart;
        public string SelfTestedVersion = "";
    }

    public static class SettingsFile
    {
        public const string EntropyText = "AnkhReflect/v1";
        public static byte[] Entropy { get { return Encoding.UTF8.GetBytes(EntropyText); } }

        /// <summary>Never throws: unreadable text = defaults (disabled).</summary>
        public static SettingsData Parse(string text)
        {
            var s = new SettingsData();
            try
            {
                var o = Json.Obj(Json.Parse(text));
                s.ServerUrl = Json.Str(o, "serverUrl", false) ?? "";
                s.SecretProtected = Json.Str(o, "secretProtected", false) ?? "";
                s.SelfTestedVersion = Json.Str(o, "selfTestedVersion", false) ?? "";
                object en;
                s.Enabled = o.TryGetValue("enabled", out en) && en is bool && (bool)en;
                object au;
                s.AutoSelfTestOnStart = o.TryGetValue("autoSelfTestOnStart", out au) && au is bool && (bool)au;
                object al;
                if (o.TryGetValue("allowedAccounts", out al) && al is List<object>)
                    foreach (object x in (List<object>)al) { var t = (x as string ?? "").Trim(); if (t.Length > 0) s.AllowedAccounts.Add(t); }
                object mx;
                if (o.TryGetValue("maxOrdersPerAccountPerDay", out mx) && mx is long && (long)mx > 0 && (long)mx < 100000) s.MaxOrdersPerAccountPerDay = (int)(long)mx;
            }
            catch (Exception) { return new SettingsData(); }
            return s;
        }

        public static string ToJson(SettingsData s)
        {
            return Json.Write(new Dictionary<string, object>
            {
                { "serverUrl", s.ServerUrl }, { "enabled", s.Enabled }, { "secretProtected", s.SecretProtected },
                { "allowedAccounts", new List<object>(s.AllowedAccounts) }, { "maxOrdersPerAccountPerDay", (long)s.MaxOrdersPerAccountPerDay },
                { "autoSelfTestOnStart", s.AutoSelfTestOnStart }, { "selfTestedVersion", s.SelfTestedVersion ?? "" },
            });
        }

        /// <summary>base64(protect(utf8(secret), Entropy)). On Windows <paramref name="protect"/> is DPAPI CurrentUser.</summary>
        public static string ProtectSecret(string plain, Func<byte[], byte[], byte[]> protect)
        {
            return Convert.ToBase64String(protect(Encoding.UTF8.GetBytes(plain), Entropy));
        }

        public static string UnprotectSecret(string b64, Func<byte[], byte[], byte[]> unprotect)
        {
            return Encoding.UTF8.GetString(unprotect(Convert.FromBase64String(b64), Entropy));
        }
    }
}
