# Knowledge base

How the agent answers product, policy, eligibility, rate and card-benefit questions without inventing anything. This is Task 3 of the brief. Research behind it: [llm-and-knowledge-base.md](../research/llm-and-knowledge-base.md).

**We do not have the documents yet.** Their size and format decide one open choice below. Put them in `kb/source/` exactly as received.

## Sources

| Document | Covers |
| --- | --- |
| CASA + TD KB | Savings accounts and term deposits |
| Assets KB | Loans |
| MF, HI, LI and 3-in-1 KB | Mutual funds, health insurance, life insurance, the 3-in-1 account |
| Rates at a Glance (PDF, effective 23 April 2026) | Interest rates and charges |

Nothing else is approved content. The agent does not use general knowledge about AU products, even where it is probably right.

## Two kinds of question, two paths

| Question type | Example | Path |
| --- | --- | --- |
| **A specific figure** | "1 saal ki FD par kitna byaj?" "Senior citizen rate?" | `get_rate` against a structured table |
| **Everything else** | "Zero balance account kaunsa hai?" "Lounge access kis card par?" "3-in-1 account kya hota hai?" | Approved passages |

### Rates table

The rates PDF is converted once, by hand-checked script, into a table:

| Column | Example |
| --- | --- |
| `product` | Fixed deposit |
| `variant` | Regular, senior citizen |
| `tenure_min_days`, `tenure_max_days` | 365, 455 |
| `amount_band` | Below ₹3 crore |
| `rate_pct` | 7.25 |
| `effective_date` | 23 April 2026 |
| `source_ref` | Page and row in the PDF |

`get_rate(product, variant?, tenure?, amount?)` returns matching rows. If the question does not pin down a single row (no tenure given, for example), it returns `needs_clarification` with the choices, so the agent asks instead of picking one.

Why a table and not text search: a rate has one right answer, and a lookup makes it checkable. The pre-speech check can compare the spoken figure with this turn's tool result, which is a much tighter test than "the number appears somewhere in the documents". Every row is verified against the PDF by a person before the benchmark runs.

### Approved passages

The three narrative documents are split into passages along their own headings: one product, one topic, a few sentences. Each passage keeps its document, section and a stable ID, and a short English summary line.

**Open choice, decided by measurement on the day the documents arrive:**

| Option | How it works | Choose it when |
| --- | --- | --- |
| **A. In the prompt** | All passages sit in the cached system prompt | The three documents total under about 40K tokens and LLM first-token time from Mumbai stays in budget |
| **B. Retrieval tool** | `search_knowledge(query)` returns the top passages from an in-process index | The documents are larger, or option A slows the first token |

- **Option A** needs one LLM pass and cannot miss a passage. Cached input is cheap (about a tenth of the normal price), and Anthropic's own guidance is to skip retrieval for small knowledge bases.
- **Option B** costs a second LLM pass. The index runs inside the bank service (BM25 keyword search, with BGE-M3 embeddings added only if keyword search misses), because a remote vector database adds delay that four documents do not justify.
- **For option B the LLM writes the search query in English.** No public benchmark shows how well embeddings match romanised Hinglish to English documents, and this sidesteps the problem.

Either way, the test is the same knowledge-base eval set, so the choice is made on accuracy and latency numbers, not preference.

## Grounding rules

| Rule | Enforced by |
| --- | --- |
| Figures only from `get_rate` or approved passages | Pre-speech number check |
| If the content does not cover it, say so and offer a human | Prompt rule, tested in the eval set with unanswerable questions |
| Profile-dependent terms carry the caveat | Fixed caveat line; checked by the eval judge |
| Rates quote their effective date when asked | `effective_date` in the tool result |
| No investment advice | Mutual fund and insurance questions get facts only; suitability goes to the wealth desk |

The audit log records which rate rows or passage IDs backed each answer, so a reviewer can trace any spoken claim to its source.

## Recommendations

"I want a zero-balance account" and "a card with lounge access" are the brief's own examples. They are answered from a small product-feature table extracted from the documents:

| Column | Example |
| --- | --- |
| `product` | AU Digital Savings Account |
| `features` | zero_balance, video_kyc |
| `eligibility_note` | Text from the source |
| `source_ref` | Passage ID |

The agent asks at most one qualifying question, recommends one or two products with the reason, and adds the profile caveat. Product names come from the documents, not from memory; if the organisers' documents and AU's public website disagree, the documents win.

## Hindi and Hinglish

- Questions arrive in any of the three languages; the content is in English.
- The LLM answers in the caller's language and keeps product names and banking terms in English.
- A glossary maps common Hindi terms to the documents' vocabulary (khata → account, byaj → interest, jama → deposit, karz → loan). It feeds the speech model's keyterms and, for option B, the search query.

## Ingestion steps

1. Copy the source files to `kb/source/` unchanged.
2. Extract text and tables; keep headings.
3. Build `rates.csv` and have one person check every row against the PDF.
4. Split the narrative documents into passages with IDs.
5. Build the product-feature table.
6. Count tokens and choose option A or B.
7. Write the knowledge-base eval set from the passages: answerable questions with gold answers, and unanswerable ones.
