# Does the 200DMA rule generalise? — predeclared

**Committed before fetching and before any result.** The question: BTC and ETH
pass; ADA, XLM, XRP, LINK and LTC fail. Is 2-of-7 the real pass rate, or did
the two best-performing assets of the sample simply look good?

## 1. The asset list, fixed now

Selected on **long Binance listing history and large-cap status**, written down
before a single result is seen so that no asset can be dropped afterwards for
performing badly.

**Still listed (17):** ETC, TRX, VET, ATOM, DOGE, XTZ, ZEC, DASH, NEO, IOTA,
BAT, QTUM, ZIL, ONT, ZRX, ALGO, HBAR

**Delisted but archived (3):** EOS, WAVES, ICX

**Already tested (7):** BTC, ETH, ADA, XLM, XRP, LINK, LTC

**Total: 27 assets.**

## 2. Survivorship bias, addressed rather than ignored

Testing only what is listed *today* measures survivors. EOS, WAVES and ICX were
top-20 assets that were delisted — exactly the cases a survivor-only sample
would hide, and exactly the ones a trend rule might have handled worst.

Their archives are still fetchable (verified: EOS and WAVES to ~2024, ICX
later), so they are **included**. Their series end early, so their test windows
sit in a different period; that is a confound and they are reported separately
rather than pooled silently.

This does not eliminate the bias — pairs delisted before the archive era are
unreachable — but it is better than pretending the universe is the survivors.

## 3. The pass criterion, unchanged from everything else here

An asset **passes** only if it clears both gates every other result in this
project was held to:

- pooled out-of-sample **profit factor > 1.25**, and
- block **bootstrap ≥ 90%**

Assets with fewer than **2,755 bars** (730 train + 5×365 test + 200 MA warmup)
are reported as **UNTESTABLE**, not as failures, and **the geometry will not be
shrunk to admit them.** On the existing sample that already excluded SOL, BCH,
DOT, AVAX, QNT and SUI, and ALGO by seven bars.

## 4. Predictions, recorded in advance

1. **The pass rate will be low — I expect 10–25%.** Five of the seven already
   tested failed, the 90% bootstrap gate is demanding, and 2022–2026 was brutal
   for altcoins.
2. **The delisted three will do worst.** An asset that declined to delisting is
   the hardest case for a long-only rule.
3. **A pass rate near 2/27 (7%) would mean the rule does not generalise** and
   BTC/ETH are special — most likely because they are the deepest, most
   institutionally-held assets, not because 200 days is a magic number.
4. **A pass rate above ~40% would mean it does generalise**, and the five
   failures so far were unlucky draws rather than the pattern.

## 5. What this cannot settle

All 27 assets live in **one history** — the same 2017–2026 cycle, with the same
two bull markets and the same 2022 and 2026 drawdowns. They are not independent
samples; crypto correlations run high, and in a shared crash everything trends
down together. A high pass rate would partly reflect that shared path rather
than 27 separate confirmations.

So this measures breadth within one history. It cannot substitute for
out-of-sample *time*, and no number it produces should be read as if it could.
