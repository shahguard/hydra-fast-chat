---
id: math.school.algebra.quadratic_equations
level: school
class_range: "Class 10-11"
subject: algebra
topic: "Quadratic Equations"
knowledge_type: method
title: "Solving Quadratic Equations ax^2 + bx + c = 0"
assumptions:
  - "a, b, c are real (or rational) numbers"
  - "a != 0 (otherwise the equation is linear, not quadratic)"
conditions_of_validity:
  - "Discriminant Delta = b^2 - 4ac determines root nature over R"
  - "Delta > 0: two distinct real roots; Delta = 0: one repeated real root; Delta < 0: complex conjugate roots"
verification_rule: "Substitute every candidate root r back into a*r^2 + b*r + c using exact Fraction/Rational arithmetic and verify == 0, plus Vieta checks: r_1 + r_2 == -b/a and r_1 * r_2 == c/a."
source: "HYDRA Original (Authored)"
license: "CC-BY-4.0 (HYDRA-Original)"
verification_status: VERIFIED
verification_evidence:
  check_method: "sympy_symbolic_substitution_and_vieta"
  passed: true
  details: "Verified (-b +/- sqrt(b^2 - 4ac))/(2a) satisfies a*x^2 + b*x + c == 0 and Vieta relations r1+r2 = -b/a, r1*r2 = c/a symbolically for a != 0."
  exact_arithmetic: true
prerequisites:
  - math.foundations.arithmetic.fractions_ratios
  - math.school.algebra.linear_equations
---

## Standard Form and Discriminant

A quadratic equation in $x$ has the form:

$$ax^2 + bx + c = 0 \quad (a \neq 0)$$

with discriminant $\Delta = b^2 - 4ac$.

## Three Core Solving Methods

1. **Factorization (Splitting the middle term):** Find $p, q$ such that $p + q = b$ and $pq = ac$, rewrite $ax^2 + px + qx + c = 0$, and factor by grouping.
2. **Completing the square:** Divide by $a$, move $c/a$ to the RHS, and add $(b/(2a))^2$ to both sides to obtain $\left(x + \frac{b}{2a}\right)^2 = \frac{b^2 - 4ac}{4a^2}$.
3. **Quadratic formula:**

$$x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}$$

## Common Mistakes
- Forgetting the $\pm$ sign when taking square roots.
- Dividing by $2$ instead of $2a$ when $a \neq 1$.
- Dividing both sides by $x$ (which loses the root $x = 0$ when $c = 0$).
