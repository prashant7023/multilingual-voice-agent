# Knowledge base

We author the knowledge base ourselves; the organisers do not supply it. Every document is marked **"SIMULATED — illustrative content, not AU Small Finance Bank's published terms or rates"**.

| File in `source/` | Covers |
| --- | --- |
| `casa_td.md` | Savings accounts, debit and credit cards, deposits |
| `assets.md` | Loans |
| `mf_insurance_3in1.md` | Mutual funds, health and life insurance, the 3-in-1 account |
| `rates_at_a_glance.csv` | Every rate and charge, effective 23 April 2026. The only place a figure may live |
| `products.csv` | Products and their feature tags, for recommendations |
| `glossary.csv` | Hindi and Hinglish terms mapped to the documents' words |

`uv run poe kb-build` validates the sources and writes `built/` (rates, a readable rates document, 57 passages, products, glossary). It fails on overlapping rate tenures, empty sections, or a product citing a missing passage.

Design: [knowledge-base.md](../docs/design/knowledge-base.md).
