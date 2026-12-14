# FTX coverage in the MultiHop-RAG corpus

Searched Dec 14, 2026: all 609 articles, title + body, regex `\bFTX\b` and `Bankman-Fried|Bankman Fried|\bSBF\b`
(case-sensitive). Script: inline in the Phase 2 session; rerun with the same patterns over `petra.data.load_corpus()`.

**Result: 17 articles mention FTX or Bankman-Fried; 16 mention them 3+ times, of which 15 are about the case**
(the Sydney Morning Herald book list is a passing mention). That is above the brief's threshold of 10.

**Decision (brief section 10, step 1): run the demo on the benchmark corpus.** Same data as the score, so no
external documents, no `sources.csv` scraping, and no copyright questions. Phase 7 confirms this in this file.

What the corpus covers:

- Sep 28 to Oct 31, 2023: the trial, day by day (The Verge 8 articles, TechCrunch 4, CNBC, Fortune).
  Opening statements (Oct 4), Caroline Ellison's testimony (Oct 10-12), Bankman-Fried on the stand (Oct 26-31).
- The verdict (Nov 2, 2023): reported in CNBC, Nov 30 ("found guilty of seven criminal fraud counts").
- Sentencing (Mar 2024) and the 2026 appeal are **not** in the corpus (it ends Dec 26, 2023). The demo must not claim them.

Caveat for the as-of demo, worth showing honestly: The Verge's "The jury finally hears from Sam Bankman-Fried"
is dated Oct 28, 2023 but its text already says he "has been found guilty on seven counts". The article was updated
after the Nov 2 verdict and kept its original date. `as_of` reads document dates, so an "as of Oct 30" view will
include that sentence. The answer card shows the source date, so a human can see why.

Rehearsal candidates for Phase 7 (one each):
- Before/after: "Did Caroline Ellison testify before Sam Bankman-Fried took the stand?"
- As-of: "What was Sam Bankman-Fried's legal status?" as of 2023-10-03 (pleaded not guilty, trial starting) vs
  as of 2023-12-01 (found guilty on seven counts).
- Abstention: "What sentence did Sam Bankman-Fried receive?" (not in the corpus: should say Insufficient information.)

## All matches

| Date | Publisher | FTX mentions | SBF mentions | Article |
|---|---|---|---|---|
| 2023-09-28 | The Verge | 28 | 35 | [The FTX trial is bigger than Sam Bankman-Fried](https://www.theverge.com/2023/9/28/23893269/ftx-sam-bankman-fried-trial-evidence-crypto) |
| 2023-10-01 | TechCrunch | 21 | 15 | [SBF’s trial starts soon, but how did he — and FTX — get here?](https://techcrunch.com/2023/10/01/ftx-lawsuit-timeline/) |
| 2023-10-01 | The Sydney Morning Herald | 1 | 3 | [Looking for a book to read? Here are 14 tips for October](https://www.smh.com.au/culture/books/looking-for-a-book-to-read-here-are-14-tips-for-october-20230929-p5e8m6.html?ref=rss&utm_medium=rss&utm_source=rss_culture) |
| 2023-10-02 | TechCrunch | 8 | 24 | [SBF, riding high on FTX, reportedly offered $5B to Trump to cancel President re-run](https://techcrunch.com/2023/10/02/sbf-60-minutes/) |
| 2023-10-04 | Fortune | 7 | 16 | [Is Sam Bankman-Fried a bad ‘man’ or a good ‘boy’? Lawyers swap opening statements before first witnesses take the stand](https://fortune.com/crypto/2023/10/04/sam-bankman-fried-lawyers-opening-statements-witnesses-marc-antoine-julliard-adam-yedidia-ftx-commodities-trader-developer/) |
| 2023-10-04 | The Verge | 21 | 17 | [Is Sam Bankman-Fried’s defense even trying to win?](https://www.theverge.com/2023/10/4/23903986/sam-bankman-fried-opening-statements-trial-fraud) |
| 2023-10-06 | Cnbc | World Business News Leader | 36 | 42 | [Sex, Signal messages, and sabotaging FTX's code: SBF execs and Bahamas roommates tell all in court](https://www.cnbc.com/2023/10/06/sex-signal-messages-and-sabotaging-ftxs-code-sbf-criminal-trial.html) |
| 2023-10-06 | TechCrunch | 22 | 22 | [SBF Trial: The latest updates from the FTX collapse’s courtroom drama](https://techcrunch.com/2023/10/06/sbf-trial-the-latest-updates-from-the-ftx-collapses-courtroom-drama/) |
| 2023-10-06 | The Verge | 48 | 28 | [Today the FTX jury suffered through a code review](https://www.theverge.com/2023/10/6/23906899/ftx-alameda-sam-bankman-fried-trial-gary-wang-testimony) |
| 2023-10-07 | TechCrunch | 4 | 10 | [Sam Altman backs teens’ startup, Google unveils the Pixel 8 and TikTok tests an ad-free tier](https://techcrunch.com/2023/10/07/sam-altman-backs-a-teens-startup-google-unveils-the-pixel-8-and-tiktok-tests-an-ad-free-tier/) |
| 2023-10-10 | The Verge | 21 | 35 | [Sam Bankman-Fried was a terrible boyfriend](https://www.theverge.com/2023/10/10/23912036/sam-bankman-fried-ftx-caroline-ellison-alameda-research) |
| 2023-10-12 | The Verge | 12 | 16 | [How is it still getting worse for Sam Bankman-Fried?](https://www.theverge.com/2023/10/12/23915108/sam-bankman-fried-ftx-alameda-caroline-ellison-lawyers) |
| 2023-10-26 | The Verge | 34 | 42 | [In the end, the FTX trial was about the friends screwed along the way](https://www.theverge.com/2023/10/26/23931777/ftx-sam-bankman-fried-prosecution-case-friends-family) |
| 2023-10-28 | The Verge | 18 | 42 | [The jury finally hears from Sam Bankman-Fried](https://www.theverge.com/2023/10/27/23935683/sam-bankman-fried-ftx-fraud-direct-testimony-jury) |
| 2023-10-31 | The Verge | 19 | 31 | [Sam Bankman-Fried didn’t ask where the $8 billion went](https://www.theverge.com/2023/10/31/23940814/sam-bankman-fried-ftx-alameda-customer-funds-fraud-trial) |
| 2023-11-21 | TechCrunch | 1 | 0 | [Binance to pay $4.3B in fines and CEO ‘CZ’ to step down, plead guilty to anti-money laundering charges](https://techcrunch.com/2023/11/21/binance-to-pay-4-3b-in-fines-and-ceo-cz-to-step-down-plead-guilty-to-anti-money-laundering-charges/) |
| 2023-11-30 | Cnbc | World Business News Leader | 5 | 3 | [Coinbase rallies more than 60% in same month that FTX and Binance founders brace for prison](https://www.cnbc.com/2023/11/30/coinbase-jumps-in-november-as-ftx-binance-founders-brace-for-prison.html) |
