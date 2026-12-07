# Lab 1b notes

One line per change you made to the prompt or settings, and the score after it.

| Run | Wrote the agent instructions, defined all labels, added three few-shot examples, and set the temperature to 0.0. | Passed (out of 12) |

| 1 | i wrote messages with all details | 10/12 | M08: The agent failed to extract the order ID because it was written in lowercase without a hyphen. It also classified the urgency as normal instead of high.

M55: The agent classified the language as Franco instead of mixed because it did not recognize the combination of English and Franco Arabic.

| 2 | Added order ID normalization rules, clarified high urgency conditions, and improved the distinction between Franco and mixed languages.

, temp 0.0 | 12/12 | all is correct |
