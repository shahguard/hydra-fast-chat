---
id: math.foundations.arithmetic.percent_change
level: foundations
class_range: "Class 5-8"
subject: arithmetic
topic: "Percentage Change"
knowledge_type: formula
title: "Percentage Change and Reverse Percentage"
assumptions:
  - "Initial value V_0 != 0 (non-zero baseline)"
  - "Both V_0 and V_1 are real numbers in the same units"
conditions_of_validity:
  - "Valid whenever V_0 != 0; undefined at V_0 = 0"
  - "Successive percentage changes r_1 and r_2 multiply: (1 + r_1)(1 + r_2) - 1, not r_1 + r_2"
verification_rule: "Check using exact Fraction arithmetic: (V_1 - V_0) * 100 / V_0 == P, and verify V_0 * (1 + P/100) == V_1."
source: "HYDRA Original (Authored)"
license: "CC-BY-4.0 (HYDRA-Original)"
verification_status: VERIFIED
verification_evidence:
  check_method: "exact_rational_sympy_identity"
  passed: true
  details: "Verified ((V1 - V0)/V0) * 100 inversion V0 * (1 + P/100) == V1 identically for V0 != 0."
  exact_arithmetic: true
prerequisites:
  - math.foundations.arithmetic.fractions_ratios
---

## Percentage Change

Given an initial non-zero value $V_0$ and a new value $V_1$:

$$\text{Percentage Change} = \frac{V_1 - V_0}{V_0} \times 100\%$$

### Common Mistake
- Adding successive percentages directly (e.g. $+20\%$ then $-20\%$ gives $0\%$) is **false**. The true net multiplier is $(1 + 0.20)(1 - 0.20) = 0.96$, i.e. $-4\%$.
