# Phase 1 summary — What transaction order adds to mule detection

**Reading time — about 8–10 minutes, including the example and results.**

The original behavioural model knew how much money moved each day and week. It could miss a useful distinction. Did an account receive money and almost immediately send a similar amount out, or did the outgoing payment happen first?

Phase 1 preserves the original 42 Markov features and adds seven measurements from the transaction sequence. Across six tests between synthetic files, **false alarms fell from 700 to 579 and missed mules fell from 98 to 77**. The model also ranked accounts better. On a separate stress test it missed 18 more mules. That trade-off is why the change remains optional.

This guide covers Stage 1, the behavioural part of the detector. Within that stage, the code calls the original model Phase 0 and the seven new measurements Phase 1. Later experiments have their own results below. The [detailed guide](PHASE1_DETAILED.md) includes the calculations, implementation, individual transfers and reproduction steps.

## 1. What the original model sees

Imagine reviewing a statement containing hundreds of payments. The original method creates two calendars for each account. On each day and each week it totals money received, money sent and the number of transactions. It fills gaps between the first and last observed periods with inactivity.

Each period gets one of five descriptions, called states.

| State | Meaning |
|---|---|
| S1 | Ordinary activity |
| S2 | High incoming amount |
| S3 | High outgoing amount |
| S4 | High transaction count |
| S5 | No transactions |

“High” means above the 85th percentile learned from active periods in the training accounts. The model learns separate limits for days and weeks. When several limits are exceeded, incoming takes priority, followed by outgoing, then transaction count. This rule can hide simultaneous activity.

The model then counts transitions between states. For example, how often does a high-inflow day lead to a high-outflow day? Those probabilities form a **transition probability matrix**, or TPM. Each row describes the possible next states given the current state.

**There are two TPMs and two steady-state vectors per account.** One pair describes days and one describes weeks. Each vector contains five numbers that sum to one. They estimate how much time the fitted chain would spend in each state if its transition pattern continued for a long time. They do not give the probability that the owner is a mule.

Each calendar contributes 21 measurements, including those five numbers, seven selected transitions, inactivity, bursts and variability. A logistic regression model learns how the 42 measurements relate to labelled accounts and produces one risk score.

## 2. What gets lost when transactions are added up

Consider two accounts with identical histories except for these two entries.

| Time | Account A | Account B |
|---|---|---|
| 10:00 | Receives ₹10,000 | Sends ₹9,800 |
| 10:15 | Sends ₹9,800 | Receives ₹10,000 |

Both accounts have the same daily and weekly totals, transaction counts and active periods. Their original Markov inputs are identical. Account A shows a possible rapid onward payment. Account B's earlier payment could not have been funded by that later receipt.

Phase 1 looks at consecutive entries on each account's statement before that ordering information disappears. It keeps the two original calendars intact. It adds the following information once per account.

| New measurement | What it tells a reviewer |
|---|---|
| Incoming share | How often the account receives money among all its entries |
| Incoming followed by outgoing | How often the next entry after a receipt is a later outgoing payment |
| Forwarding within 1 hour | How frequently receipts are followed by a rapid payment |
| Forwarding within 6 hours | How much additional activity appears over several hours |
| Forwarding within 24 hours | How often this happens within a full day, including across midnight |
| Similar amount within 24 hours | How often the smaller amount exceeds 80% of the larger one in such a pair |
| Log entry count | How much history supports these measurements, with very large counts compressed |

The time windows overlap. A payment after 15 minutes contributes to all three. The model can learn whether most of the activity happens immediately or over a longer period.

## 3. Follow one account through the calculation

| Time | Direction | Amount |
|---|---|---:|
| Monday 09:00 | In | ₹10,000 |
| Monday 09:15 | Out | ₹9,800 |
| Monday 11:00 | In | ₹5,000 |
| Monday 16:00 | Out | ₹2,000 |
| Tuesday 08:00 | In | ₹3,000 |

Three of five entries are receipts, so incoming share is **60%**. Two receipts have a next entry. Both are followed by outgoing payments at a later time, so the direction-change rate is **100%**.

The time-window calculations use all three receipts. One is followed by a payment within an hour, giving **33.3%**. Two are followed by payments within six hours, giving **66.7%**. The 24-hour figure is also **66.7%**.

Only the first pair has similar amounts. ₹9,800 is 98% of ₹10,000, while ₹2,000 is only 40% of ₹5,000. The similar-forwarding feature is therefore **33.3%**. The final feature is the natural logarithm of six, about **1.79**.

The last receipt illustrates an important limitation. It has no next entry, so it is excluded from the direction-change denominator. It still counts in the time-window denominators. A file that ends immediately after many receipts can make forwarding appear less common.

These measurements describe a sequence. A legitimate business can exhibit the same sequence. The model cannot establish the source of funds, identify intent or prove wrongdoing from these entries.

## 4. Did the change help on unfamiliar files?

We trained on each of three synthetic datasets, D2, Small and Matched, then evaluated on the other two. This gives six directions. Each model learned its decision cutoff from its own training scores. It did not tune that cutoff using the target audit labels.

| Measure | Original Phase 0 | Phase 1 |
|---|---:|---:|
| Behavioural inputs | 42 | 49 |
| Accuracy | 76.57% | 81.39% |
| Precision | 64.92% | 69.48% |
| Recall | 95.66% | 96.58% |
| F2 | 85.68% | 88.80% |
| False alarms | 700 | 579 |
| Missed mules | 98 | 77 |
| Average precision | 88.59% | 90.99% |
| Brier score, lower is better | 0.1692 | 0.1473 |

Rates are averages across the six directions. Counts sum 3,458 decisions. The same target account can be evaluated by two source models, so these are repeated decisions.

For an analyst, fewer false alarms means fewer legitimate accounts in the review queue. Precision measures how often a flag was correct. Recall measures how many labelled mules were caught. F2 gives recall more weight than precision.

The improvement extended beyond the chosen cutoff. Average precision measures how effectively the model puts mules near the top of the queue across thresholds. Brier score measures the average squared distance between a predicted probability and the actual zero-or-one label. Both improved. That gives us evidence that the new inputs helped the score itself.

## 5. Where it struggled

The biggest reduction in false alarms came from training on Small and testing on Matched. False alarms fell from 276 to 207, but misses rose from 11 to 16. Training on D2 and testing on Matched made both counts worse. The average benefit hides meaningful differences between populations.

In 18 additional tests on generated populations with different observation lengths and mule prevalence, accuracy rose from 55.13% to 57.91%. Recall fell from 50.89% to 47.33%, and misses rose from 249 to 267. When mules are rare, a model can improve accuracy simply by flagging fewer accounts. The stress results make that risk concrete.

There are practical limits too. Equal timestamps give no evidence of order. A receipt followed by another receipt and then a payment only creates one adjacent incoming-to-outgoing pair. Several payments that together redistribute one receipt are also poorly represented. More sophisticated matching belongs to the proposed financial-flow work.

## 6. What came after Phase 1?

These follow-up studies help explain which changes are worth keeping separate.

- **Phase 2** let training data select up to 12 more transition probabilities. It missed four fewer mules than Phase 1 but generated nine more false alarms.
- **Phases 3 and 4** represented overlapping activities with nine states and added separate duration matrices. These larger models performed worse on the six transfers. Many possible state changes had little supporting history.
- **Phase 5** grouped similar accounts to adjust risk scores. K-means on Phase 2 reduced false alarms to 496 and misses to 71. Its probability error was higher than raw Phase 2, so the better decisions did not guarantee more reliable probabilities.
- **Focused duration experiments** returned to five states and tested which holding times to keep, how to stabilise rare observations and how to compare them with the training population.
- **State-wise entropy** measured how varied the paths into and out of each state were. Adding both directions to Phase 2 produced 447 false alarms and 73 misses on the original transfers. Recall declined on the additional generated populations.

## 7. What to take away

Phase 1 is a useful, compact improvement over the original behavioural baseline on the uploaded files. It recovers transaction timing without changing how the daily and weekly Markov models work. Its strongest evidence is the combination of fewer false alarms, fewer misses and better probability scores on the six transfers.

The original full pipeline can also use financial flow and network features. Its GMM cutoff produced fewer false alarms and more misses than this standalone Phase 1 experiment. A fair adoption decision requires comparing candidates at the same recall on independent data. The default detector remains unchanged.

For the underlying evidence, see the [per-transfer results](detection/stage1_results.csv), [duration comparisons](detection/COMBINED_DURATIONS.md) and [entropy comparisons](detection/ENTROPY.md).
