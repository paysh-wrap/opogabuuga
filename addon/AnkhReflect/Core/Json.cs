// Minimal JSON reader/writer (NinjaTrader 8 has no System.Text.Json). Clean-room, ~150 lines.
// Parsed values: Dictionary<string,object>, List<object>, string, long, decimal, bool, null.
// Written values: null, bool, string, int/long (as numbers), decimal (AS A STRING, spec: decimals travel as strings),
// DateTime (ISO-8601 UTC string), IDictionary<string,object>, IEnumerable.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace AnkhReflect.Core
{
    public sealed class JsonException : Exception
    {
        public JsonException(string m) : base(m) { }
    }

    public static class Json
    {
        public static object Parse(string text)
        {
            if (text == null) throw new JsonException("null text");
            int i = 0;
            object v = ReadValue(text, ref i, 0);
            SkipWs(text, ref i);
            if (i != text.Length) throw new JsonException("trailing data at " + i);
            return v;
        }

        static void SkipWs(string s, ref int i)
        {
            while (i < s.Length && (s[i] == ' ' || s[i] == '\t' || s[i] == '\n' || s[i] == '\r')) i++;
        }

        static object ReadValue(string s, ref int i, int depth)
        {
            if (depth > 32) throw new JsonException("too deep");
            SkipWs(s, ref i);
            if (i >= s.Length) throw new JsonException("unexpected end");
            char c = s[i];
            if (c == '{')
            {
                i++;
                var d = new Dictionary<string, object>();
                SkipWs(s, ref i);
                if (i < s.Length && s[i] == '}') { i++; return d; }
                while (true)
                {
                    SkipWs(s, ref i);
                    if (i >= s.Length || s[i] != '"') throw new JsonException("key expected at " + i);
                    string k = ReadString(s, ref i);
                    SkipWs(s, ref i);
                    if (i >= s.Length || s[i] != ':') throw new JsonException("':' expected at " + i);
                    i++;
                    d[k] = ReadValue(s, ref i, depth + 1);
                    SkipWs(s, ref i);
                    if (i >= s.Length) throw new JsonException("unexpected end");
                    if (s[i] == ',') { i++; continue; }
                    if (s[i] == '}') { i++; return d; }
                    throw new JsonException("',' or '}' expected at " + i);
                }
            }
            if (c == '[')
            {
                i++;
                var l = new List<object>();
                SkipWs(s, ref i);
                if (i < s.Length && s[i] == ']') { i++; return l; }
                while (true)
                {
                    l.Add(ReadValue(s, ref i, depth + 1));
                    SkipWs(s, ref i);
                    if (i >= s.Length) throw new JsonException("unexpected end");
                    if (s[i] == ',') { i++; continue; }
                    if (s[i] == ']') { i++; return l; }
                    throw new JsonException("',' or ']' expected at " + i);
                }
            }
            if (c == '"') return ReadString(s, ref i);
            if (Literal(s, ref i, "true")) return true;
            if (Literal(s, ref i, "false")) return false;
            if (Literal(s, ref i, "null")) return null;
            return ReadNumber(s, ref i);
        }

        static bool Literal(string s, ref int i, string lit)
        {
            if (string.CompareOrdinal(s, i, lit, 0, lit.Length) != 0) return false;
            i += lit.Length;
            return true;
        }

        static object ReadNumber(string s, ref int i)
        {
            int st = i;
            while (i < s.Length && "+-0123456789.eE".IndexOf(s[i]) >= 0) i++;
            string t = s.Substring(st, i - st);
            if (t.Length == 0) throw new JsonException("unexpected character at " + st);
            long l;
            if (long.TryParse(t, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out l)) return l;
            decimal m;
            if (decimal.TryParse(t, NumberStyles.Float, CultureInfo.InvariantCulture, out m)) return m;
            throw new JsonException("bad number " + t);
        }

        static string ReadString(string s, ref int i)
        {
            i++; // opening quote
            var sb = new StringBuilder();
            while (true)
            {
                if (i >= s.Length) throw new JsonException("unterminated string");
                char c = s[i++];
                if (c == '"') return sb.ToString();
                if (c != '\\') { sb.Append(c); continue; }
                if (i >= s.Length) throw new JsonException("bad escape");
                char e = s[i++];
                switch (e)
                {
                    case '"': sb.Append('"'); break;
                    case '\\': sb.Append('\\'); break;
                    case '/': sb.Append('/'); break;
                    case 'b': sb.Append('\b'); break;
                    case 'f': sb.Append('\f'); break;
                    case 'n': sb.Append('\n'); break;
                    case 'r': sb.Append('\r'); break;
                    case 't': sb.Append('\t'); break;
                    case 'u':
                        if (i + 4 > s.Length) throw new JsonException("bad \\u escape");
                        int cp;
                        if (!int.TryParse(s.Substring(i, 4), NumberStyles.AllowHexSpecifier, CultureInfo.InvariantCulture, out cp))
                            throw new JsonException("bad \\u escape");
                        sb.Append((char)cp);
                        i += 4;
                        break;
                    default: throw new JsonException("bad escape \\" + e);
                }
            }
        }

        public static string Write(object v)
        {
            var sb = new StringBuilder();
            WriteValue(sb, v);
            return sb.ToString();
        }

        static void WriteValue(StringBuilder sb, object v)
        {
            if (v == null) { sb.Append("null"); return; }
            if (v is string) { WriteString(sb, (string)v); return; }
            if (v is bool) { sb.Append((bool)v ? "true" : "false"); return; }
            if (v is int || v is long || v is short || v is byte)
            {
                sb.Append(Convert.ToString(v, CultureInfo.InvariantCulture));
                return;
            }
            if (v is decimal) { WriteString(sb, ((decimal)v).ToString(CultureInfo.InvariantCulture)); return; }
            if (v is DateTime)
            {
                WriteString(sb, ((DateTime)v).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ss.fffZ", CultureInfo.InvariantCulture));
                return;
            }
            var dict = v as IDictionary<string, object>;
            if (dict != null)
            {
                sb.Append('{');
                bool first = true;
                foreach (var kv in dict)
                {
                    if (!first) sb.Append(',');
                    first = false;
                    WriteString(sb, kv.Key);
                    sb.Append(':');
                    WriteValue(sb, kv.Value);
                }
                sb.Append('}');
                return;
            }
            var en = v as IEnumerable;
            if (en != null)
            {
                sb.Append('[');
                bool first = true;
                foreach (object o in en)
                {
                    if (!first) sb.Append(',');
                    first = false;
                    WriteValue(sb, o);
                }
                sb.Append(']');
                return;
            }
            throw new JsonException("cannot write " + v.GetType().Name + " (doubles are refused: send decimals as strings)");
        }

        static void WriteString(StringBuilder sb, string s)
        {
            sb.Append('"');
            foreach (char c in s)
            {
                switch (c)
                {
                    case '"': sb.Append("\\\""); break;
                    case '\\': sb.Append("\\\\"); break;
                    case '\n': sb.Append("\\n"); break;
                    case '\r': sb.Append("\\r"); break;
                    case '\t': sb.Append("\\t"); break;
                    default:
                        if (c < 0x20) sb.Append("\\u").Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
                        else sb.Append(c);
                        break;
                }
            }
            sb.Append('"');
        }

        // ---- typed getters over a parsed object ----
        public static Dictionary<string, object> Obj(object v)
        {
            var d = v as Dictionary<string, object>;
            if (d == null) throw new JsonException("object expected");
            return d;
        }

        public static string Str(Dictionary<string, object> o, string key, bool required)
        {
            object v;
            if (!o.TryGetValue(key, out v) || v == null)
            {
                if (required) throw new JsonException("missing " + key);
                return null;
            }
            var s = v as string;
            if (s == null) throw new JsonException(key + " must be a string");
            return s;
        }

        /// <summary>Decimal from a JSON string or number (Paytience sends strings; numbers accepted).</summary>
        public static decimal? Dec(Dictionary<string, object> o, string key, bool required)
        {
            object v;
            if (!o.TryGetValue(key, out v) || v == null)
            {
                if (required) throw new JsonException("missing " + key);
                return null;
            }
            if (v is long) return (long)v;
            if (v is decimal) return (decimal)v;
            var s = v as string;
            decimal m;
            if (s != null && decimal.TryParse(s, NumberStyles.Float, CultureInfo.InvariantCulture, out m)) return m;
            throw new JsonException(key + " is not a number");
        }

        public static int? Int(Dictionary<string, object> o, string key, bool required)
        {
            decimal? d = Dec(o, key, required);
            if (d == null) return null;
            if (d.Value != decimal.Truncate(d.Value) || d.Value > int.MaxValue || d.Value < int.MinValue)
                throw new JsonException(key + " is not an integer");
            return (int)d.Value;
        }
    }
}
