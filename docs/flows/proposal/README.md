# When Flint copies a suggested episode question

[Quint model](proposal.qnt) · [TLC report](report.md) · [Chart](proposal.svg) · [Injected failures](counterexamples.txt) · [Worker tests](../../../tests/test_proposal.py)

A saved post can fail even with a healthy desktop. Flint returned a well-formed proposal that classified an existing question as new. Rejecting that proposal protected the dashboard. Ending the investigation there stranded the post.

The earlier [recovery model](../recovery/recovery.qnt) treated an online reply as success. The [editorial model](../editorial/Editorial.tla) considered the five decisions after validation. Neither represented the rejected reply. This model checks the step between them.

## Guarantees

| Rule | What a user can expect |
|---|---|
| RecoverEcho | An otherwise valid new pitch that copies a suggestion gets another chance while the save is current. |
| BoundedRetry | There is at most one repair per uninterrupted analysis. It omits all pitch suggestions. |
| VerifiedOnly | Copied questions and invalid results cannot appear as successful decisions. The original shortlist still checks the repair locally. |
| UseValid | A valid reply completes analysis. A background decision is a valid outcome. A second invalid answer leaves analysis visibly failed. |
| Preserve | A failed analysis keeps the saved post. A late reply cannot publish after removal or replacement. |
| Settles | If the worker keeps running and requests return, analysis reaches a decision, failure or retirement. |

TLC explored 60 states and 121 steps. All six rules and deadlock checking passed. Eight disposable faults reproduced counterexamples. The first is the old two-step path from an online reply through rejection to immediate failure. The [tests](../../../tests/test_proposal.py) replay this with synthetic model replies, including a preview completed before commitment, a promoted preview and deletion during the repair.

## Boundaries

One analysis of one committed revision. A matching hover can supply the first reply. The worker waits for the save before retrying. It checks revision ownership again at publication. The display groups states by the visible decision or stage, merging superseded and removed work by cause. TLC checks every state before display grouping.

The model treats responses as outcomes of validation. It cannot determine whether a discussion is interesting, catch every paraphrase, prove the validator correct, or guarantee a successful generation. An echo means a new question exactly matches a suggestion ignoring case. A correctly attributed contribution can use an existing question. The repair keeps the post and relevant episode context. It can miss a genuine connection in exchange for an independent attempt. A retry costs one more inference. A fresh request, process restart or transport interruption can start a separate analysis. [Connectivity](../recovery/README.md), [storage](../storage/README.md) and [hover eligibility](../hover/README.md) are checked separately.

## Reproduce

With the [local toolchain](../README.md#recheck) configured, run from the project root.

```sh
out=$(mktemp -d)
"$SKILLS/flow-promises/scripts/check" docs/flows/proposal/proposal.qnt --view docs/flows/proposal/view.mts --out "$out"
python3 docs/flows/check_proposal_negative.py
uv run --offline --python 3.13 --with pillow==13.0.0 python -m unittest -q tests.test_proposal
```
