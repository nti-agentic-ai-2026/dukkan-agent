# Lab 1b notes

One line per change you made to the prompt or settings, and the score after it.

| Run | What I changed | Passed (out of 12) |
| --- | --- | --- |
| 1 | Baseline (starter prompt as given, temperature 0.7) | [your run 1 score] |
| 2 | Added one-line definitions for every label: intent, language, order_id (normalised to DK-12345) and urgency | 11 |
| 3 | Added three few-shot examples: one Franco-Arabic, one Egyptian dialect, one with no order ID | 11 |
| 4 | Lowered temperature from 0.7 to 0.0 | 11 |

## What I noticed

- The same message failed in runs 2, 3 and 4: M55 ("refund el DK-10490 please, el jacket msh 3agbny"). The expected language is `mixed`, but the model answered `franco`. Intent, order ID and urgency were all correct.
- The label definitions gave the biggest jump from the baseline. The few-shot examples and the lower temperature did not change the score further, because the remaining error is about how the labels are defined and not about randomness.
- Urgency matched on 12/12 in the last three runs, and no run returned invalid JSON.
- The model returned Google 503 "high demand" errors during some runs, so I added retry options to the agent's config. They only make the call wait and retry, so they do not affect scores.

## Why M55 fails and what I would try next

The message has English words ("refund", "please") next to Franco-Arabic words. My `mixed` definition says "English with Arabic script or Franco-Arabic", but the model treats Franco-Arabic with a few English words as plain `franco`. A fix would be to state that English words together with Franco-Arabic count as `mixed`, and to add one few-shot example of that case (a new message, not copied from the test set).