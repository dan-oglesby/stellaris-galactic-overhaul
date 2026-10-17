# Galactic Overhaul

A multi-feature **economic & automation overhaul** for **Stellaris 4.4 "Pegasus"**.

`version 0.40.0` · `supported_version 4.5.*` · tags: Economy, Gameplay

## Features

- **Treasury Reserve (Galactic Banking)** — a Galactic Community resolution charters a galaxy-wide reserve bank. Deposit trade into **Banked Credits** and earn a **flat, stated monthly interest** — no hidden formulas. Conservative / Standard / Aggressive tiers (0.3% / 0.6% / 1.2% per month); the higher tiers pay more but carry a stated monthly **chance of loss**. Surplus trade is swept into the Reserve automatically (keeping a liquid floor), and a transparent **Galactic Bank panel** — opened from the **Edicts** screen — shows your balance, rate, last month's interest and liquid trade, and lets you deposit/withdraw by hand.
- **Treasury Automation** — an auto buy/sell desk that keeps each commodity self-levelling in a reserve band: it **restocks** anything that falls below ~25% of its cap (so bursty consumers like alloys don't run dry) and sells the overflow near ~90% of cap — but only when there's a use for the proceeds (it holds rather than sell if your Trade pool is already near full). An **Opportunistic** setting adds active buy-low / sell-high trading against each commodity's recent average, for a monthly management fee.
- **Taxation Doctrine** — an automated tax stance that drifts toward a chosen target (laissez-faire ↔ heavy), with societal effects.
- **Smart Build** — construction ships automatically claim outposts, build **mining/research stations** on unserviced deposits (deficit-first), and build megastructures (hyper relays, gateways, orbital rings, habitats), paying real costs.
- **Auto-Colonization** — automatically builds and dispatches colony ships to colonizable worlds in your borders.
- **Science Automation** — keeps science ships crewed by recruiting/assigning scientists.
- **Branch Office Automation** (megacorp) — an empire-wide policy that opens branch offices on qualifying colonies (of empires you have a commercial pact / federation / subject relationship with) and builds the most beneficial holding on each: **prioritizing the holdings your civics supercharge** (which grant extra capital Trader jobs), then your empire's resource shortfalls, then trade. Pays the real influence + mineral costs, rate-limited per month. Requires Corporate authority + the MegaCorp DLC. **Criminal Syndicates** get two extra settings that limit where criminal offices spread, while holdings keep being built on the offices already run: *Strike Our Enemies* opens new offices only on empires hostile to you (a rivalry either way, a hostile or rival attitude, or a negative opinion of you), and *Consolidate the Syndicate* never opens new offices.
- **No AI megacorps** (optional rule) — AI corporate empires are converted to oligarchic at game start, so the megacorp niche is yours.
- **Dividend Reinvestment** *(compatibility with [Galactic Stock Market](https://steamcommunity.com/sharedfiles/filedetails/?id=3813910097))* — a policy for what happens to quarterly dividends: take them as trade, **reinvest** each company's dividend in that company, or build an **index portfolio**, putting all dividends into the companies furthest below their market-cap weight in the Galactic Composite Index (new money only, never sells). A fourth setting, **Active Desk**, trades quarterly on expected value: using the exchange's own price rule (each price closes about two-thirds of the gap to its target price in a quarter) plus a quarter's dividends, it buys wherever the expected return beats the round-trip fees, best first and sized so its own price impact does not eat the gain, and sells holdings expected to lose more than the exit fee; distressed holdings are always sold, your own empire's companies never. Budget 15% of trade above a 2,000 reserve per review, at most 25% of the portfolio in any one company. Purchases go through the stock market's own buy path (fee, price impact, foreign-ownership limits, sanctions, affordability), and every budget and expected return is net of the market's securities tax (asked of GSM's own tax calculator). Reinvest-in-payer also covers GSM's holding groups. A fifth setting, **Into Holding Group**, appears once you have formed one of GSM's holding groups: dividend income goes into the group each quarter as new group shares (GSM's own injection; while it is on, GSM's two-year lock after each injection means the group cannot be dissolved). A companion policy, **Group Dividend Split**, sets how much actually goes in — all of it, three quarters, half, or a quarter — with the remainder left in your trade stockpile to spend. It appears only while Into Holding Group is selected, and defaults to all of it, so existing saves behave exactly as before.
- **Holding Group Management** *(Galactic Stock Market compatibility)* — once you have formed a holding group, it is run for you each quarter, whatever the dividend setting (a separate policy, **Automated** by default, can be set to **Manual**): home companies you newly control join it; members that are profitable over the year but out of cash get capital; members trading below 90% of operating value get support purchases; and a subsidiary is founded in the industry with the best expected return the group does not yet cover (at least 1.2% a month, GSM's own founding signal), when the cash allows. Failing members (a year of losses or a risk warning) get no group money, and the group's rescue switch is off while any member is failing. It never forms, lists or dissolves a group. Whole shares only; the remainder stays as trade. The policy only appears when Galactic Stock Market is running. Its gameplay is built entirely on that mod's own API. The one thing of GSM's that Galactic Overhaul overrides is the regulation-page window, to add a **Dividend Reinvestment card** in the empty slot of its first page's bottom row, drawn in GSM's own style. That override is generated from the installed GSM by `python tools/gen_gsm_regulation.py`. Run it once, and again after GSM updates (`--check` reports when it is stale). It refuses if GSM's layout has moved, or if any of GSM's own option buttons now sits in the card's slot. The output, `interface/zz_go_gsm_regulation.gui`, is git-ignored because it contains GSM's markup.
- **Starting defaults** — a new game begins with the automations already on, so nothing has to be switched on by hand: Auto-Colonization, Science Automation, Smart Build, and **Treasury Automation at Opportunistic** (the maximalist setting, with active buy-low/sell-high trading, not just the self-levelling band). Taxation Doctrine starts at **Balanced Levy** for non-gestalts, and Branch Office Automation starts **on** for MegaCorp empires. Two defaults cannot be applied at game start because their own policies are not legal yet, so they land the first month each becomes available: **Treasury Reserve → Standard** once the bank is chartered, and **Dividend Reinvestment → Into Holding Group** once you have actually formed a holding group. **Every default is one-shot** — each sets a flag and never fires again, so changing a policy by hand is never undone by a reload. AI empires are untouched.
- Custom resource (Banked Credits), a strongest-economy Galactic Market host override, and always-on debug logging.

## Deploying (local dev)

Stellaris loads local mods via a `.mod` file in `Documents\Paradox Interactive\Stellaris\mod\`. This repo is the mod **content**; the `.mod` stub points at wherever you clone it.

1. Clone this repo somewhere **outside** any cloud-synced folder (OneDrive / Proton Drive conflict-copy the files mid-edit). e.g. `C:\StellarisModDev\galactic_overhaul`.
2. Create `Documents\Paradox Interactive\Stellaris\mod\galactic_overhaul.mod`:
   ```
   name="Galactic Overhaul"
   version="0.40.0"
   tags={
       "Economy"
       "Gameplay"
   }
   supported_version="4.5.*"
   path="C:/StellarisModDev/galactic_overhaul"
   ```
   (set `path=` to your clone location, forward slashes)
3. Enable **Galactic Overhaul** in the launcher.

## Debugging

Debug logging is **on by default** — grep `GALACTIC_OVERHAUL` in `Documents\Paradox Interactive\Stellaris\logs\game.log`. Toggle it off with the **"Toggle Galactic Overhaul Debug Log"** decision.
