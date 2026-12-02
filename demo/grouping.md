# Demo grouping (labels only, written before any split was built or any Jev call)

Date: 2026-12-02. Dataset: BANKING77 (PolyAI), 77 intents. Source: https://github.com/PolyAI-LDN/task-specific-datasets (CC BY 4.0).

This grouping was chosen from intent names alone. No case text was read to choose it.

## Question

Is the customer saying that money was taken from their account, or that their card or account was used or accessed,
without their knowledge or permission?

## Positive intents (k = 4)

| Intent | Why it is positive |
|---|---|
| `card_payment_not_recognised` | The customer reports a card payment they do not recognise. |
| `cash_withdrawal_not_recognised` | The customer reports a cash withdrawal they do not recognise. |
| `direct_debit_payment_not_recognised` | The customer reports a direct debit they do not recognise. |
| `compromised_card` | The customer says their card or its details may have been compromised or used by someone else. |

All other 73 intents are negative.

## Considered and left out

- `lost_or_stolen_card`, `lost_or_stolen_phone`: the customer lost something. That is not a reported unauthorised use.
- `transaction_charged_twice`, `extra_charge_on_statement`, `card_payment_fee_charged`, `cash_withdrawal_charge`, `transfer_fee_charged`: charges the customer disputes as mistakes or fees, not as unauthorised.
- `Refund_not_showing_up`, `request_refund`, `reverted_card_payment?`: refunds.
- `card_swallowed`, `declined_card_payment`, `declined_cash_withdrawal`: failures, not unauthorised use.

## Sizes

- k = 4, so the test set has 4 x 40 = 160 positives out of 3,080 (5.19%).
- Calibration: m = 30 rows per intent, so 120 positives out of 2,310 (5.19%), the same prior as the test set.
- Dev: 50 positives and 50 negatives from train rows outside the calibration sample.

## Known weaknesses of this task (stated before the run)

- The binary grouping is ours. BANKING77 labels are intents, written for intent detection, not for this question.
- `compromised_card` is the least clear-cut positive: some of those queries describe a suspected compromise without any unauthorised transaction.
- The test base rate (5.19%) is an artefact of the dataset's equal 40 rows per intent. It is not a real traffic rate.
