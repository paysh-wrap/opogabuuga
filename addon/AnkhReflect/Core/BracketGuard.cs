// Hedge / stacking guard for place_bracket (D196). Pure, so NtBroker and the test FakeBroker share one rule.
using System;
using System.Collections.Generic;

namespace AnkhReflect.Core
{
    public static class BracketGuard
    {
        /// <summary>Returns null when the new bracket may be placed, else the refusal reason.
        /// Default: nothing open and nothing working on the instrument (one position per account).
        /// addOn (Paytience marks a second leg / approved same-direction add): allowed only beside a SAME-direction position
        /// and our own (AR-) orders; an opposite position, an opposite working entry or any order not placed by AnkhReflect
        /// refuses it. Never a hedge.</summary>
        public static string Check(bool addOn, bool buy, int netPos, IEnumerable<KeyValuePair<string, string>> workingIdAction)
        {
            if (!addOn)
            {
                if (netPos != 0) return "already has a position; refusing a new bracket";
                foreach (var w in workingIdAction) return "has a working order (" + w.Key + "); refusing a new bracket";
                return null;
            }
            if (netPos != 0 && (netPos > 0) != buy) return "has an opposite position; add-on refused (no hedging)";
            foreach (var w in workingIdAction)
            {
                string id = w.Key ?? "";
                if (!id.StartsWith("AR-", StringComparison.Ordinal)) return "has a working order not placed by AnkhReflect (" + id + "); add-on refused";
                bool wBuy = w.Value == "Buy";
                if (id.EndsWith("-E", StringComparison.Ordinal) && wBuy != buy) return "has an opposite working entry (" + id + "); add-on refused (no hedging)";
            }
            return null;
        }
    }
}
