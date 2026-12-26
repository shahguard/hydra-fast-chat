---
id: math.school.calculus.power_rule
level: school
class_range: "Class 11-12"
subject: calculus
topic: "Differentiation Power Rule"
knowledge_type: theorem
title: "Power Rule for Derivatives"
assumptions:
  - "n is a real constant"
  - "x > 0 when n is non-integer; x != 0 when n <= 0"
conditions_of_validity:
  - "For integer n >= 1, valid for all x in R"
  - "For n = 0, derivative of constant x^0 = 1 is 0"
verification_rule: "Verify symbolically via SymPy diff(x**n, x) - n * x**(n - 1) == 0."
source: "HYDRA Original (Authored)"
license: "CC-BY-4.0 (HYDRA-Original)"
verification_status: VERIFIED
verification_evidence:
  check_method: "sympy_symbolic_diff"
  passed: true
  details: "Verified d/dx(x^n) = n*x^(n-1) symbolically for rational n and integer n."
  exact_arithmetic: true
prerequisites:
  - math.school.algebra.polynomials
---

## Power Rule

For any constant $n \in \mathbb{R}$ on the domain where $x^n$ and $x^{n-1}$ are differentiable:

$$\frac{d}{dx}\left(x^n\right) = n x^{n-1}$$

### Common Mistake
- Applying the power rule to $a^x$ (exponential function, where the variable is in the exponent rather than the base).
