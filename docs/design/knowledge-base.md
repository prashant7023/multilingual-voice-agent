# Knowledge base

How the agent answers product, policy, eligibility, rate and card-benefit questions without inventing anything. This is Task 3 of the brief. Research behind it: [llm-and-knowledge-base.md](../research/llm-and-knowledge-base.md).

**We author the knowledge base ourselves;** the organisers do not supply it. Every document is marked "SIMULATED — illustrative content, not AU Small Finance Bank's published terms or rates" (decision 40).

## Sources

All in `kb/source/`:

| File | Covers |
| --- | --- |
| `casa_td.md` | Six savings accounts, debit and credit cards, lounge access, card controls and blocking, fixed and recurring deposits, TDS, deposit insurance, complaints |
| `assets.md` | Home, property, car, two-wheeler, personal, gold and business loans; EMIs, prepayment, missed EMIs, closure |
| `mf_insurance_3in1.md` | Mutual funds, health and life insurance, the 3-in-1 account, and what the phone agent can and cannot do |
| `rates_at_a_glance.csv` | Every rate and charge: 69 rows, effective 23 April 2026 |
| `products.csv` | 28 products with feature tags, for recommendations |
| `glossary.csv` | Hindi and Hinglish banking words mapped to the documents' vocabulary |

These are the agent's only approved content. It does not answer from general knowledge about AU, even where that is probably right.

## One source for every figure

The rates CSV is the single source for rates and charges (decision 47). The narrative documents point to Rates at a Glance instead of repeating figures, and the data generator reads the same CSV for each customer's fixed deposit rate, so the agent's quoted rate and a customer's own deposit can never disagree.

CSV columns: `id`, `category` (savings, FD, RD and loan interest, card fees, service charges), `product`, `variant`, `tenure_min_days`, `tenure_max_days`, `amount_min`, `amount_max`, `value_min`, `value_max`, `unit`, `effective_date`, `note`.

The build rejects duplicate IDs, reversed ranges and overlapping tenures, so any tenure matches at most one row.

## Two kinds of question

| Question type | Example | Path |
| --- | --- | --- |
| **A specific figure** | "1 saal ki FD par kitna byaj?" "Senior citizen rate?" | `get_rate`, a lookup in the rates table |
| **Everything else** | "Zero balance account kaunsa hai?" "Lounge access kis card par?" "3-in-1 account kya hota hai?" | Approved passages in the cached system prompt |

`get_rate` returns the matching rows with their IDs. If the question does not pin down one row (no tenure, say), it returns `needs_clarification` with the choices, so the agent asks instead of picking. The pre-speech check compares spoken figures with this turn's rows.

## Passages in the prompt

The whole knowledge base is about **6,300 tokens** (measured 11 December), far under the 40K threshold. So it goes in the cached system prompt: one LLM pass, no retrieval misses, no vector database (decision 46).

`uv run poe kb-build` writes `kb/built/`:

| File | Contents |
| --- | --- |
| `passages.jsonl` | 57 passages, one per `##` section, each with an ID such as `casa_td#airport-lounge-access`, its section, text and a one-line summary |
| `rates_at_a_glance.md` | The CSV rendered as a readable document, also split into passages |
| `rates.csv`, `products.csv`, `glossary.csv` | Validated copies |

If the knowledge base later grows past about 40K tokens, the fallback is an in-process keyword search tool, with Supabase `pgvector` only if keyword search misses.

## Grounding rules

| Rule | Enforced by |
| --- | --- |
| Figures only from `get_rate` or approved passages | Pre-speech number check |
| If the content does not cover it, say so and offer a human | Prompt rule, tested with unanswerable questions |
| Profile-dependent terms carry the caveat | Fixed caveat line; checked by the eval judge |
| Rates quote their effective date when asked | `effective_date` in every row |
| No investment advice | Facts only; suitability goes to the wealth desk |

The audit log records which rate rows or passage IDs backed each answer.

## Recommendations

"A zero-balance account" and "a card with lounge access" are the brief's own examples. `products.csv` tags each product with features (`zero_balance`, `lounge_domestic`, `lounge_international`, `tax_saving`, `senior_citizen`…) and cites its passage. The agent asks at most one qualifying question, recommends one or two products with the reason, and adds the profile caveat.

## Hindi and Hinglish

- Questions arrive in any of the three languages; the content is in English.
- The LLM answers in the caller's language and keeps product names and banking terms in English.
- The glossary maps common Hindi terms (खाता, ब्याज, सावधि जमा, किस्त…) to the documents' words. It feeds the speech model's keyterms and the prompt.

## Changing the content

1. Edit the files in `kb/source/`. Put every figure in the rates CSV, never in a narrative document.
2. Run `uv run poe kb-build`; it fails on overlapping tenures, empty sections, or a product citing a missing passage.
3. Re-run the knowledge-base eval set.
