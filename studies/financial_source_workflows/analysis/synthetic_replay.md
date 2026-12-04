# SYNTHETIC FIXTURE — NOT MEASUREMENTS

Primary contrast: gpt-6-luna, official SWE-agent minus direct, whole-program correctness on 12 fixed cases.

| Model | Method | Attempts /12 | Delivered /12 | Verified correct /12 | Repairs /6 | Preserved /6 | New errors | Invalid | Ungraded | Missing |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| gpt-6-luna | direct | 12 | 12 | 8 | 2 | 6 | 0 | 0 | 0 | 0 |
| gpt-6-luna | react | 12 | 12 | 9 | 3 | 6 | 0 | 0 | 0 | 0 |
| gpt-6-luna | self_debugging | 12 | 12 | 10 | 4 | 6 | 0 | 0 | 0 | 0 |
| gpt-6-luna | swe_agent_official | 12 | 12 | 9 | 4 | 5 | 1 | 0 | 0 | 0 |
| gpt-6.2-sol | direct | 12 | 12 | 8 | 2 | 6 | 0 | 0 | 0 | 0 |
| gpt-6.2-sol | react | 12 | 12 | 9 | 3 | 6 | 0 | 0 | 0 | 0 |
| gpt-6.2-sol | self_debugging | 12 | 12 | 10 | 4 | 6 | 0 | 0 | 0 | 0 |
| gpt-6.2-sol | swe_agent_official | 12 | 12 | 9 | 4 | 5 | 1 | 0 | 0 | 0 |

Correct, repairs and preservation above are observed successful counts against scheduled denominators; missing or ungraded cases are not classified as economic failures. Consult graded denominators and operational statuses in the JSON.

Primary status: complete.
Sharp observed bounds with ungraded finals: [+8.333, +8.333] percentage points; absent finals can have either economic outcome.
Observed difference: +8.333 percentage points. Conditional family-label enumeration: {"enumerated_assignments": 64, "family_differences": [1, 0, 1, 0, -1, 0], "interpretation": "Conditional label-swap reference requiring exchangeability of method labels within family; descriptive on this fixed authored corpus, not a population p-value or interval.", "observed_difference_cases": 1, "observed_difference_percentage_points": 8.333333333333334, "one_sided_tail_fraction": 0.5, "two_sided_tail_fraction": 1.0}

Resources (known totals; ? means incomplete total):

| Model | Method | Model calls | Tool calls | Seconds | List-price nanoUSD | Held nanoUSD |
|---|---|---:|---:|---:|---:|---:|
| gpt-6-luna | direct | 12 (12/12 scheduled recorded) | 0 (12/12 scheduled recorded) | 15.0 (12/12 scheduled recorded) | 11000000 ? (11/12 scheduled recorded) | 0 (12/12 scheduled recorded) |
| gpt-6-luna | react | 36 (12/12 scheduled recorded) | 24 (12/12 scheduled recorded) | 15.0 (12/12 scheduled recorded) | 11000000 ? (11/12 scheduled recorded) | 0 (12/12 scheduled recorded) |
| gpt-6-luna | self_debugging | 36 (12/12 scheduled recorded) | 24 (12/12 scheduled recorded) | 15.0 (12/12 scheduled recorded) | 11000000 ? (11/12 scheduled recorded) | 0 (12/12 scheduled recorded) |
| gpt-6-luna | swe_agent_official | 36 (12/12 scheduled recorded) | 24 (12/12 scheduled recorded) | 15.0 (12/12 scheduled recorded) | 11000000 ? (11/12 scheduled recorded) | 0 (12/12 scheduled recorded) |
| gpt-6.2-sol | direct | 12 (12/12 scheduled recorded) | 0 (12/12 scheduled recorded) | 15.0 (12/12 scheduled recorded) | 11000000 ? (11/12 scheduled recorded) | 0 (12/12 scheduled recorded) |
| gpt-6.2-sol | react | 36 (12/12 scheduled recorded) | 24 (12/12 scheduled recorded) | 15.0 (12/12 scheduled recorded) | 11000000 ? (11/12 scheduled recorded) | 0 (12/12 scheduled recorded) |
| gpt-6.2-sol | self_debugging | 36 (12/12 scheduled recorded) | 24 (12/12 scheduled recorded) | 15.0 (12/12 scheduled recorded) | 11000000 ? (11/12 scheduled recorded) | 0 (12/12 scheduled recorded) |
| gpt-6.2-sol | swe_agent_official | 36 (12/12 scheduled recorded) | 24 (12/12 scheduled recorded) | 15.0 (12/12 scheduled recorded) | 11000000 ? (11/12 scheduled recorded) | 0 (12/12 scheduled recorded) |

- Fixed small authored corpus, no population generalization or profitability claim.
- Missing/ungraded assignments remain missing; operational unknown or incomplete pairs suspend contrasts.
- Numerical failure and regression failure may overlap and must not be added.
- Resources are saved per-assignment totals; unknown values remain unknown. Cost is usage priced at published list prices, not an invoice or confirmed billed charge. Held amounts remain separate; invoice amount is unknown. Both are nanodollar ledgers; 1 USD = 1,000,000,000 nanodollars.
- Conditional enumeration assumes family-level method-label exchangeability; no independence assumption across the two cases in a family.
