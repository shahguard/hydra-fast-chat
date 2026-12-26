---
id: math.example.school.quadratic_2x2_7x_3
level: school
class_range: "Class 10"
subject: algebra
topic: "Quadratic Equations"
problem: "Solve 2x^2 - 7x + 3 = 0 over the real numbers."
methods:
  - name: "Factorization (Splitting the Middle Term)"
    steps:
      - "Identify a = 2, b = -7, c = 3, so a*c = 6."
      - "Find two integers summing to -7 with product 6: -6 and -1."
      - "Rewrite: 2x^2 - 6x - x + 3 = 0."
      - "Factor by grouping: 2x(x - 3) - 1(x - 3) = 0 -> (2x - 1)(x - 3) = 0."
      - "Set each factor to 0: x = 1/2 or x = 3."
  - name: "Completing the Square"
    steps:
      - "Divide by 2: x^2 - (7/2)x + 3/2 = 0."
      - "Move constant: x^2 - (7/2)x = -3/2."
      - "Add (7/4)^2 = 49/16 to both sides: (x - 7/4)^2 = -24/16 + 49/16 = 25/16."
      - "Take square roots: x - 7/4 = +/- 5/4."
      - "Solve: x = 12/4 = 3 or x = 2/4 = 1/2."
  - name: "Quadratic Formula"
    steps:
      - "Compute discriminant: Delta = (-7)^2 - 4(2)(3) = 49 - 24 = 25."
      - "Apply formula: x = (7 +/- sqrt(25)) / (2 * 2) = (7 +/- 5) / 4."
      - "Compute roots: x_1 = 12/4 = 3, x_2 = 2/4 = 1/2."
expected_answer: "x = 1/2, 3"
verification_params:
  a: "2"
  b: "-7"
  c: "3"
  roots: ["1/2", "3"]
source: "HYDRA Original (Authored)"
license: "CC-BY-4.0 (HYDRA-Original)"
verification_status: VERIFIED
verification_evidence:
  check_method: "verify_quadratic_roots_exact"
  passed: true
  details: "2*(1/2)^2 - 7*(1/2) + 3 = 0; 2*(3)^2 - 7*(3) + 3 = 0; Vieta sum = 7/2, product = 3/2."
  exact_arithmetic: true
---

# Worked Example: $2x^2 - 7x + 3 = 0$

Exact rational roots: $x = \frac{1}{2}$ and $x = 3$, independently verified by exact `Fraction` substitution and Vieta's formulas.
