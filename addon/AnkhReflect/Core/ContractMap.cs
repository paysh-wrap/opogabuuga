// Paytience contract "MNQZ6" (root + month code + year digit) <-> NinjaTrader instrument name "MNQ 12-26".
// Month codes F G H J K M N Q U V X Z = Jan..Dec (standard futures codes). Clean-room.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text.RegularExpressions;

namespace AnkhReflect.Core
{
    public static class ContractMap
    {
        const string Months = "FGHJKMNQUVXZ";
        static readonly Regex Code = new Regex(@"^([A-Z0-9]{1,6}?)([FGHJKMNQUVXZ])([0-9]{1,2})$", RegexOptions.Compiled);
        static readonly Regex Nt = new Regex(@"^([A-Z0-9]{1,6}) ([0-9]{2})-([0-9]{2})$", RegexOptions.Compiled);

        /// <summary>"MNQZ6" or "MNQZ26" -> "MNQ 12-26". An already-NinjaTrader name passes through. Throws on anything else.</summary>
        public static string ToNinjaTrader(string contract, int refYear)
        {
            if (string.IsNullOrWhiteSpace(contract)) throw new ArgumentException("empty contract");
            string c = contract.Trim().ToUpperInvariant();
            Match n = Nt.Match(c);
            if (n.Success)
            {
                int nm = int.Parse(n.Groups[2].Value, CultureInfo.InvariantCulture);
                if (nm < 1 || nm > 12) throw new ArgumentException("bad month in " + contract);
                return c;
            }
            Match m = Code.Match(c);
            if (!m.Success) throw new ArgumentException("not a futures contract code: " + contract);
            int month = Months.IndexOf(m.Groups[2].Value[0]) + 1;
            string yd = m.Groups[3].Value;
            int year;
            if (yd.Length == 2) year = 2000 + int.Parse(yd, CultureInfo.InvariantCulture);
            else
            {
                // one digit: the matching year within [refYear-1, refYear+8]
                int d = int.Parse(yd, CultureInfo.InvariantCulture);
                year = (refYear / 10) * 10 + d;
                if (year < refYear - 1) year += 10;
            }
            return string.Format(CultureInfo.InvariantCulture, "{0} {1:00}-{2:00}", m.Groups[1].Value, month, year % 100);
        }

        public static string ToNinjaTrader(string contract)
        {
            return ToNinjaTrader(contract, DateTime.UtcNow.Year);
        }

        /// <summary>"MNQ 12-26" -> "MNQZ6" (Paytience form). Unknown shapes come back unchanged.</summary>
        public static string FromNinjaTrader(string ntName)
        {
            Match m = ntName == null ? null : Nt.Match(ntName.Trim().ToUpperInvariant());
            if (m == null || !m.Success) return ntName;
            int month = int.Parse(m.Groups[2].Value, CultureInfo.InvariantCulture);
            if (month < 1 || month > 12) return ntName;
            return m.Groups[1].Value + Months[month - 1] + m.Groups[3].Value.Substring(1);
        }

        /// <summary>Front quarterly contract (H M U Z) as a NinjaTrader name, e.g. "MNQ 12-26". Rolls 8 days before the third
        /// Friday of the expiry month (approximation of the usual roll; the self-test only needs a liquid contract).</summary>
        public static string FrontQuarterly(string root, DateTime utcNow)
        {
            int[] qm = { 3, 6, 9, 12 };
            for (int y = utcNow.Year; y <= utcNow.Year + 1; y++)
                foreach (int m in qm)
                {
                    var first = new DateTime(y, m, 1);
                    int toFri = ((int)DayOfWeek.Friday - (int)first.DayOfWeek + 7) % 7;
                    DateTime third = first.AddDays(toFri + 14);
                    if (utcNow.Date < third.AddDays(-8))
                        return string.Format(CultureInfo.InvariantCulture, "{0} {1:00}-{2:00}", root, m, y % 100);
                }
            throw new InvalidOperationException("unreachable");
        }

        /// <summary>Contracts the self-test may use, in order: the front quarterly, then the one it rolled from while that
        /// one has not expired yet (third Friday). Playback/Sim data often only has the older month in the roll week.</summary>
        public static IReadOnlyList<string> SelfTestCandidates(string root, DateTime utcNow)
        {
            var l = new List<string> { FrontQuarterly(root, utcNow) };
            int m = utcNow.Month, y = utcNow.Year;
            int pm = m % 3 == 0 ? m : m + (3 - m % 3); // this quarter's month
            var first = new DateTime(y, pm, 1);
            int toFri = ((int)DayOfWeek.Friday - (int)first.DayOfWeek + 7) % 7;
            DateTime third = first.AddDays(toFri + 14);
            string prev = string.Format(CultureInfo.InvariantCulture, "{0} {1:00}-{2:00}", root, pm, y % 100);
            if (utcNow.Date <= third && prev != l[0]) l.Add(prev);
            return l;
        }

        /// <summary>Root symbol: "MNQ 12-26" / "MNQZ6" -> "MNQ". Used for the snapshot's "symbol" field.</summary>
        public static string Root(string name)
        {
            if (string.IsNullOrEmpty(name)) return "";
            string n = name.Trim().ToUpperInvariant();
            Match m = Nt.Match(n);
            if (m.Success) return m.Groups[1].Value;
            m = Code.Match(n);
            if (m.Success) return m.Groups[1].Value;
            int sp = n.IndexOf(' ');
            return sp > 0 ? n.Substring(0, sp) : n;
        }
    }
}
