# Knowledge base

We author the knowledge base ourselves; the organisers do not supply it. Every document is marked **"SIMULATED — illustrative content, not AU Small Finance Bank's published terms or rates"**.

`source/` holds the four documents the brief names:

| Document | Covers |
| --- | --- |
| `casa_td.md` | Savings accounts and term deposits |
| `assets.md` | Loans |
| `mf_insurance_3in1.md` | Mutual funds, health and life insurance, the 3-in-1 account |
| `rates_at_a_glance.md` | Interest rates and charges, with an effective date |

The ingestion scripts write their output to `built/`:

| File | Contents |
| --- | --- |
| `rates.csv` | The rates sheet as a table |
| `passages.jsonl` | The narrative documents split into identified passages |
| `products.csv` | Product features for recommendations |
| `glossary.csv` | Hindi terms mapped to the documents' vocabulary |

These documents are the agent's only approved content. It does not answer from general knowledge. Design: [knowledge-base.md](../docs/design/knowledge-base.md).
