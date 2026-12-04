# Evaluation harness and failure analysis

The harness is `tests/golden/banking_golden.json` (12 real evaluation rows: 6 where only the specialist is right, 3 where both are, 3 where the specialist is wrong) checked by `tests/test_banking.py::test_golden_cases_reproduce`, plus the full locked evaluation in `taskforge analyze`. Only recorded outputs are used; no model is called and no paid API is touched.

## Specialist errors (6 of 71, all gold `contactless_not_working`)

3 went to `cancel_transfer`, 2 to `pending_top_up`, 1 to `get_physical_card`. Examples are messages like "what is required documents for new card process ?" and "For some reason my contactless has stopped working", which are short or generic. The 17-row class has the lowest recall (0.647), and `contactless_not_working` is the class the specialist trains on least cleanly (few distinctive words beyond "contactless").

## General model (gpt-4o-mini) failures (24 unrouted of 71)

All 19 `get_physical_card` rows got `change_pin` or `passcode_forgotten` (16), `card_arrival` (2) or `card_delivery_estimate` (1). Those intents exist in the 77-way prompt. This is dataset label convention plus a 77-way prompt, not a defect in the harness. The other 5 unrouted: 3 `pending_top_up` answered `top_up_failed`, 1 `cancel_transfer` answered `request_refund`, 1 `contactless_not_working` answered `apple_pay_or_google_pay`.

## Consequence

The headline macro-F1 gap (0.20) is dominated by one class. Read it as "a specialist trained on the dataset's convention beats a general model prompted without it", not "small models understand banking better".
