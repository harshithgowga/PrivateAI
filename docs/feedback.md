# Preview 0.10.1 • AI-assisted QA report

Baseline commit 4a3726a. These are reproducible software checks by Codex. No external users or physical hardware were involved. The previous 16 tests passed. Four new cases failed before the patch and passed after it.

| Check | What happened before | Fix |
| --- | --- | --- |
| Type a draft and finish a voice turn | The transcript erased unsent text | Pass recognised speech directly to the request handler and preserve the entry |
| Submit speech when both request slots are busy | The status said it was sent | Display a retry notice if no slot is available |
| Lock after a response is queued | The old reply was hidden but remained in the queue until polling | Replace the session mailbox on lock and isolate old workers |
| Compare “please do not open the file” against “please do open the file” | A fuzzy match suppressed the correction | Skip fuzzy suppression for selected negative or interruption words |

## Assessment

The scripted demo makes first use easy. The biggest remaining uncertainty is real speaker feedback during live conversation. Transcript matching can still suppress genuine repeats or miss an echo. The negation check covers selected words only. Chat clearing is not secure erasure.

Run the suite with `python -m unittest discover -s tests -v`. Next, try [manual checks](checks.md) on Windows. Suggested first comparison: headphones versus speakers at the same volume, counting repeated replies and lost interruptions over five turns. Report failures without personal recordings or chat logs.
