# Saved posts and recovery

[Proposal validation](../proposal/README.md) covers the separate case where the connection works but the first answer copies an existing pitch. One automatic retry omits the suggestions while retaining local checks. The network model below abstracts a usable response as a successful reply.

[Walkthrough](mocks/index.html) · [TLC report](report.md) · [Quint](recovery.qnt) · [Worker tests](../../../tests/test_recovery.py)

TLC passed three promises across 46 states and 194 steps.

| # | Promise | Evidence |
|---|---|---|
| 10 | A shorter observation cannot overwrite expanded text. | Pass. Capturing a short variant after expansion retains the full body. Reversing this rule fails in two saves. |
| 11 | A removed and recaptured post never inherits obsolete analysis. | Pass. The worker must still own the current revision when completing, failing or requeuing a claim. A stale completion breaks the model after a version change. The implementation test also deletes, deliberately recaptures and delivers the old result and old retry. |
| 13 | Intentional saves work during a Flint outage and pending analysis resumes once service returns. | Fixed. The old failure path left work stuck after reconnection. Temporary connection errors now requeue the same valid claim. Retries wait 2, 4, 8, 16, 32, then 60 seconds between attempts, resetting after successful analysis. These are delays, not completion deadlines. |

The model represents one source with two lengths and one inference slot. It distinguishes revision equality, including after deletion with an outstanding job. The chart groups revisions, body length, connectivity and pending callbacks by stage. The progress check assumes inference stays enabled, the worker and queue keep getting turns, service returns and a request can complete. Chrome and the local archive must be available to confirm a save. A closed host resumes durable jobs when started again.

The controlled outage test uses the real worker, in-memory SQLite and synthetic launcher and inference responses. It simulates time without sleeping. A startup failure, dropped connection, timeout, temporary HTTP failure and repeated connection errors precede recovery. Two posts remain searchable and both complete without manual intervention. Invalid output, configuration errors and prior failed items still require review or manual retry. No live desktop outage was induced.

[Run the checks](../README.md#capture-release-check)
