# From X archive to Podcast Research Copilot

A Superlinear host preparing a show with Brandon needs a decision worth debating and sources to check. The toolbar now opens a shortlist. A saved report can sharpen an existing question without creating another entry on the recording outline.

## Starting point

Copilot began as a general X archive. The [reference extractor](evaluations/baseline/inference.py) preserves that approach for the matched evaluation. The new extension key, native messaging name and profile directory allow isolated testing. Only one extension should capture during daily use.

| Area | Baseline | This release |
|---|---|---|
| X inspection | General context and model discussions | Podcast question, contribution, optional prior coverage, pitch contributors, selected tool's other authors |
| Toolbar | Archive statistics, subjects, topics, techniques | Episode ideas, Next episode and Saved posts |
| Evidence | Per-post labels, methods, comparisons | One primary decision, optional pitch link, attributed evidence, a proposed test and links to earlier material |
| Search & Ask | General archive and taxonomy scopes | Saved originals plus pitch scope, explicit widening, saved answers and missing-source warnings |
| Storage | Legacy machine metadata and derived labels | Clean original-based projection, separate contributions, pitch edits and outline revisions |
| Inference | Extraction plus possible repairs or comparisons | One short constrained proposal on normal success. Ranking, matching, presentation and outline assembly run locally. |

## Where to look

- `extension/capture.js`, `extension/worker.js`, `copilot/preview.py` and `host.py` handle intent, volatile work, persistence, the native transport and one-slot admission. The retained gesture is 1.5 seconds or immediate Option + X. Warm eligible hovers can start at 300 ms. Once started, generation may continue after cancellation. Contention can delay foreground work. A rejected or retired preview may need a fresh foreground attempt.
- `copilot/editorial.py`, `copilot/catalogue.py` and `copilot/episodes.json` replace broad topic and technique generation. A fresh proposal receives at most four optional pitches with one excerpt each, plus at most one locally matched episode passage. We require valid choices, source-local evidence, bounded output and allowed references. The six filters are Intent, Intelligence, Verification, Speed, Local AI and Orchestration. The current generator selects one primary filter. The data model accepts a secondary filter. Neither is required for unrelated material.
- `copilot/inference.py` retains the private runtime and explicitly initiated synthesis. Removed the old extract path, method extraction, topic suggestions and repairs, generic category generation, method candidates, interpret/connect calls, follow-up comparisons and general next-test generation. An experiment can be proposed inside the main answer. `copilot/taxonomy.py` retains source-based tool matching. `copilot/entities.py` and `copilot/languages.py` preserve aliases and local evidence about tool identity. No technique index is maintained.
- `copilot/store.py` and `copilot/pitches.py` commit version-checked evidence. Creates proposes a question. Strengthens adds a report. Challenges requires a prior claim. Background can attach without increasing the rank. Unrelated material stays searchable. One source belongs to at most one pitch. Repeated evidence receives no second vote. Same-author explicit corrections with one sufficiently specific matching claim can repair a missed link. A manual merge moves contributions. Two edited segments must be reconciled before merging. Changes to substantive evidence flag an existing outline while retaining its wording.
- The homepage prioritizes corrections, tests with measurable results and questions with several contributors and an experiment. It then uses evidence type, experiments, distinct contributors with a cap, show connections and recency. Expansion exposes less-developed candidates. A single tool or a long list of authors cannot establish independent replication. `extension/panel.js` ranks tool chips separately by distinct other authors over 48 hours, then posts and source order. The selected chip does not change the question.
- `extension/archive.js`, `archive.css` and `index.html` present the recording brief and editable outline. An explicit Ask uses the submitted scope, a one-minute bound and up to twelve originals with visible coverage. `copilot/investigation.py` and the saved-answer store retain deletion checks. Only explicit saves create answer history.
- `copilot/migrate.py` stages a read-only snapshot and a separate working copy. It rejects an existing destination, clears legacy machine fields, vectors, language spans, identity links and old taxonomy before indexing, and keeps notes, corrections, retention, source identities, saved answers and history links. Obsolete taxonomy survives only in the protected original and its backup. Migration processes pending originals oldest first, records source signatures and a run version, and rechecks edits and removals. Completed runs do not generate again. New saves after the snapshot require reconciliation before a live cutover. No automatic cross-profile synchronization is installed.

## Boundaries

The extractor sees captured text only. Proposals can overstate evidence, miss corrections or create adjacent questions. A visible connection to a previous episode is a research lead. Check both sources before recording. Ambiguous matches can stay separate. The compact catalogue covers 22 episodes with verified links and leaves EP17 out. High-volume archives can encounter the 1 MB native message limit. The current release targets a personal archive. Read [evaluation notes](evaluations/README.md) and [implementation checks](VERIFICATION.md) before citing performance.
