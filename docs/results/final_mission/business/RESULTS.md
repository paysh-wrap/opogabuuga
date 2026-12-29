# Paytience business model and go-to-market (researched 2026-12-08)

NOT LEGAL ADVICE. Web facts are vendor-published or third-party pages seen on 2026-12-08; prices change, re-check before quoting. All Paytience pass rates (e.g. 25K 52%, 100K 76%) are SIMULATED (config/eval_odds.yaml), not live results, and must never be sold as live results.

## Summary
- Recommended price: tiered by number of accounts, plus a one-time setup fee, plus annual discount, plus a recurring educator revenue share. Starter 1 account $79/mo, Pro up to 3 accounts $149/mo, Team up to 5 accounts $219/mo (Lucid household cap is 5 funded, D182); setup/onboarding $149 once; annual = 10 months for 12; educators 25% recurring for 12 months.
- Why that level: bridges charge $29-$99/mo but only route alerts. Paytience also does rule safeguards, sizing and signals, so a premium is defensible, but nothing live-proven yet, so stay below ~$150 for a single seat.
- Top pitch targets: (1) Lucid-specific trader communities, (2) trading educators/YouTubers with prop-firm audiences, (3) NinjaTrader/Tradovate futures users already paying for bridges, (4) prop-firm review/comparison sites and newsletters, (5) Discord/X futures-automation niches.
- Biggest blockers: possible CTA registration question, Lucid written OK, performance-claim rules, ToS/risk disclosure, NinjaTrader license terms.

## 1. Competitor landscape (prices as published, seen 2026-12-08)
| Tool | Price | What it does | What it does not |
|---|---|---|---|
| CrossTrade | Standard ~$29/mo, Pro ~$49/mo, Elite ~$99/mo; 7-day trial; its own pages disagree on tiers (https://crosstrade.io/pricing, https://crosstrade.io/answers/billing/general) | TradingView/alert webhooks to NinjaTrader/Tradovate, unlimited alerts, copiers on Pro, API | Routes orders only; no prop-rule engine, no strategy |
| PickMyTrade | about $50/mo, $135/quarter, $500/yr; unlimited accounts; 5-day trial (https://pickmytrade.io/pricing, https://pickmytrade.io/faq/pricing-costs); a third-party review reports some order failures | Alerts to Tradovate/Rithmic/ProjectX, 27+ prop firm integrations claimed | Does not grant firm permission; no rule safeguards |
| TradersPost | Free tier, paid plans limited by asset classes; dollar figures not confirmed (https://traderspost.io/pricing) | Signal to broker routing incl. Tradovate | Its own blog notes some firms ban third-party tools (https://blog.traderspost.io/article/alpha-ticks-pricing-evaluation-guide) |
| Trade copiers: Tradesyncer ~$49/mo, Tradecopia ~$50-60/mo, TradersConnect ~$15/mo (https://tradecopia.com/pricing, https://tradersconnect.com/pricing) | $15-$60/mo | Copy one account to many | No strategy, no rules |
| NinjaTrader platform | Lifetime $1,499 or $99/mo, micro commissions $0.09-0.29/side (https://ninjatrader.com/Pricing) | The platform each client needs for live | Add-on vendor prices not found |
Gap Paytience fills: end-to-end (signal + rule guard + execution). Nobody found bundles Lucid-specific drawdown, DLL, consistency, news and hedge guards. Not verified: whether any competitor offers this; do one more sweep before claiming "only".

## 2. Pricing models and unit economics
Assumptions (mine, not measured): mix 50% Starter / 35% Pro / 15% Team = blended about $124.50/mo; card fees 3% + $0.30; monthly churn 6% (prop traders churn hard); servers/license/signal fan-out $100/mo at 50 clients, $250 at 100; TradingAgents LLM cost $150/mo; contract support $500/mo at 50, $1,000 at 100; legal/insurance/tools $300/mo. Owner time is not costed.

| Model | Structure | MRR at 50 | MRR at 100 | Notes |
|---|---|---|---|---|
| A Account tiers | $79 / $149 / $219 | $6,225 | $12,450 | Scales with value; easy to explain |
| B Setup + flat monthly | $249 setup + $99/mo | $4,950 + $12,450 one-time | $9,900 + $24,900 one-time | Cash upfront covers onboarding, but flat fee under-charges 5-account users |
| C Annual prepay | $790/yr per seat (one account) | about $3,300 equiv. | about $6,600 | Cash upfront, lower churn, but hard sale before proof |
| D Educator/affiliate share | 25-30% recurring to partner | reduces net by up to 25% on partner-sourced clients | same | Acquisition channel, not a base price |

Model A at 50 clients: revenue $6,225; costs about $1,250 (hosting 100, LLM 150, fees ~200, support 500, other 300); contribution about $4,975/mo (80%). At 100 clients: revenue $12,450; costs about $2,150; contribution about $10,300/mo (83%). Add setup fees $149 x new clients. If 30% of clients come via educators at 25% share, subtract about $930/mo at 50 and $1,870 at 100. With 6% churn you need about 3 gross adds/month to hold 50 and 6 to hold 100.
Recommendation: A + $149 setup + annual (10 for 12) + D for educators only. Setup fee filters the unserious and pays for the onboarding wizard hand-holding.

## 3. Who to pitch (public brands/communities only, no personal data)
Conversion assumptions are guesses to test, not benchmarks.
1. Lucid-focused trader communities and Lucid's official Discord/community channels (check rules first; self-promo often banned). Why: exact fit, they already know the rules. Reach: helpful posts, a free "Lucid rule checker" explainer, ask mods for sanctioned post. Assume 1-2% of engaged visitors start a trial, 25% of trials pay.
2. Futures educators/YouTubers with prop audiences (public channels). Why: trusted reach. Reach: free licence + 25% share, they show it in a demo. Assume 1 in 5 partners delivers 3-5 clients. Risk: they make income claims (see section 4).
3. NinjaTrader/Tradovate users on bridges (CrossTrade, PickMyTrade audiences, NexusFi forum). Why: already pay $29-$99 and understand automation. Reach: comparison pages, forum posts within forum rules. Assume 2% trial start.
4. Prop-firm review/comparison sites and newsletters (e.g. sites that list tools like PickMyTrade/Tradecopia). Why: buyers searching for tools. Reach: paid listing or review request. Assume 1-3% click-to-trial.
5. Discord/X/Reddit futures-automation niches. Why: cheap, noisy. Reach: demo clips, build-in-public. Assume under 1%.
Skip for now: broad "make money trading" ads (FTC and platform risk).

## 4. Compliance blockers (US) - questions for a lawyer, not conclusions
- CTA registration: CFTC staff guidance says producing software marketed for trading decisions can make one a CTA, with an exemption (Rule 4.14(a)(9)) for non-customized software/standardized advice that does not direct client accounts (https://cftc.gov/foia/fedreg00/foi000310a.htm, https://www.cftc.gov/node/124581). Paytience central signal fan-out (client mode) and any tuning for specific clients may look like advice or direction. A 2026 staff no-action letter on passive software providers concerns IB/AP registration, not CTA (https://www.manatt.com/insights/newsletters/client-alert/cftc-extends-no-action-relief-to-software-providers-facilitating-derivatives-trading). Lawyer must confirm which structure (license software run locally on client PC vs owner-run signals) stays exempt, and whether any NFA notice is needed.
- Performance advertising: CFTC Rule 4.41 requires prescribed hypothetical/simulated performance wording, prominent and adjacent (https://www.ecfr.gov/current/title-17/chapter-I/part-4/subpart-D/section-4.41; NFA Rule 2-29 applies to members). All Paytience pass rates are simulated, so any shown figure needs the legal wording and must not be a promise. FTC pursues earnings claims and fake testimonials; business-opportunity/earnings-claim rule proposals dated Jan 2025 were not confirmed final (https://ftc.gov/news-events/news/press-releases/2025/01/ftc-proposes-rule-changes-new-rule-deter-deceptive-earnings-claims-multilevel-marketers-money-making). Educator affiliates need disclosure and the same claim limits.
- Prop-firm terms: Lucid help center states automated systems and copiers are permitted, all rules still apply, trader fully responsible for software errors (https://intercom.help/lucid-trading/en/articles/11404728-permitted-activities); HFT, microscalping, hedging across accounts prohibited. Owner should get Lucid's written OK for a commercial product (already CLIENT_MODE_IDEAS E19). Lucid's affiliate programme is closed to applications per search (not confirmed), so do not assume referral income. Other firms ban third-party tools, so sell Lucid only.
- Account management: client must run it on their own accounts and keep control; never trade or hold credentials for others (non-negotiable 2 already). Counsel to confirm that remote support does not become management.
- ToS and disclosures: user agreement with risk disclosure (futures loss, software errors, simulated results, no guarantee), no-advice statement, arbitration/limit of liability, refund policy, privacy policy; accepted in-app and stored with date/version (CLIENT_MODE_IDEAS E20).
- NinjaTrader: each client needs their own licence and funded broker account for live (https://ninjatrader.com/Pricing); check NinjaTrader add-on distribution terms.
- Business basics: entity, sales tax on SaaS, payment processor high-risk screening for trading products.

## 5. 90-day plan
Days 1-14 (prep): lawyer consult; Lucid written OK; finish wizard and doctor (CLIENT_MODE_IDEAS A1-A3, B7-B9); PAPER-only default stays; terms + risk disclosure in app; price page; waitlist.
Days 15-30 (demo + site): record demo video with HyperFrames (60-90 s: install, add-on pair, first paper trade, rule guard blocking a breach; show simulated numbers with the required disclaimer); build scroll-driven landing page with scroll-craft (hero, 3 steps, rule-guard section, pricing, disclaimer footer, waitlist form). Open private beta to 5 hand-picked users from communities, free 30 days, feedback call each.
Days 31-60 (first 10): convert beta to paid at founding price ($59 Starter, locked 12 months) -> target 5 paid; recruit 3-5 educators (free licence, 25% share, claim guidelines document); publish 2 comparison/explainer posts and 1 video per week; target 10 paying by day 60. Track: trial start, activation (add-on connected + paper trade), pay rate.
Days 61-90 (toward 50): referral credit for clients (1 month free); partner reviews; launch annual plan; weekly fleet updates; hire part-time support at about 25 clients. Honest target: 20-25 paying by day 90; 50 likely needs 5-6 months at these assumptions (plan 3-6 gross adds/week at 6% churn). Gate before scaling: first 10 clients show no rule breaches and under 2 support hours per client per month.
Stop signals: churn above 10%/month, Lucid objection, any breach caused by app, regulator advice that requires registration.

Sources seen 2026-12-08: crosstrade.io/pricing; pickmytrade.io/pricing; traderspost.io/pricing; tradecopia.com/pricing; tradersconnect.com/pricing; ninjatrader.com/Pricing; intercom.help/lucid-trading (permitted activities); CFTC links above; ecfr Rule 4.41.
