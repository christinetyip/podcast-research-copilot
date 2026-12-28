# Editorial evaluation and episode retrieval

## Reproduce the comparison

Use an idle machine with [Flint configured](../docs/setup.md#live-inference-with-llamacpp). Keep the extension's live analysis off while running this standalone comparison. The [comparison script](compare.py) starts one session, uses only synthetic inputs and loads the [reference extractor](baseline/inference.py) bundled with this checkout. Run from the repository root.

```sh
python3 -m unittest tests.test_editorial
python3 -B -m evaluations.compare
```

For the second command, export `FLINT_LAUNCHER=llama.cpp` or set it to the absolute path of a compatible launcher. The comparison also needs the server’s `usage` and `timings` fields. It will write a local rerun alongside the frozen results. [heldout.json](heldout.json) contains the answer key in the order decision, target pitch, episode reference, source text. Blank means no match expected. [candidates.json](candidates.json) contains two neighboring review questions and one recovery question. Their IDs identify questions in this test only. Cases 2–4, 7–9 and 11 receive that shortlist. All others start without ideas. Legacy extraction receives an empty taxonomy shortlist. Each post runs through both extractors in alternating order. No separate contextual follow-up or brief generation is timed.

## What happened on the RTX 4090

Twelve previously unseen inputs were written before the first run. Pilot checks used separate posts. [First run](initial.json) is the held-out result. The subsequent three runs are **regression tests on those same inputs**. They cannot establish accuracy on unseen posts. Decisions and matched references are checked against the answer key. Interpretations were also read against the sources.

| Run | Correct action | Correct pitch selection including abstention | Correct episode selection including abstention | Rejected |
|---|---:|---:|---:|---:|
| [Initial](initial.json) | 8/12 | 8/12 | 10/12 | 1 |
| [Question and overlap changes](second.json) | 11/12 | 10/12 | 11/12 | 1 |
| [Filter unrelated suggestions](third.json) | 10/12 | 10/12 | 10/12 | 2 |
| [With one prior episode passage](measured.json) | 10/12 | 10/12 | 10/12 | 2 |

The first run started three redundant pitches (2, 7, 11), accepted no false pitch merges and rejected one malformed answer (6). In case 8, memory and context incorrectly retrieved EP05 for a GPU capacity result. In 8 and 11 the model claimed a condition had gone untested despite explicit evidence about it. Asking for an open question, filtering suggestions by shared content beyond product names and resolving unambiguous high-overlap candidates locally improved continuity. Generic overlap alone now fails the episode threshold. The final prompt includes at most one short, verified show passage when available.

The final run represented all five decisions. It linked both positive episode cases (6 and 12), had zero accepted false merges or redundant pitches and missed one useful angle (1). Both rejected proposals stay retriable. Case 1 exhausted 208 output tokens. Case 9 failed the question check instead of cleanly saving as irrelevant. Cases 7 and 11 overgeneralized. One resumed job cannot establish that an API call is safe to skip, and screenshots helped one review without guaranteeing another. Generic phrases like design sliders and checkpoint appeared among the tools. Case 10 missed a compiler name and supplied a debatable category. Judges should count those as quality issues even with a correct action. The benchmark exercises prescribed candidate sets, leaving shortlist recall, evolution under larger archives and broader generalization open.

## Matched timing and scope

Flint 1.1 NVFP4 on the same warm 4090, one server slot, reasoning budget zero, temperature zero. The first run used a separate transport per request to the existing private runtime. Its wall times are unsuitable for application comparisons. The final run reused the existing tunnel and included a deliberate 100 ms delay per generation plus an idle check. The runtime stayed loaded. No cold-start measurement was taken here. The standalone script uses the configured inference session, so wall timing overhead will differ. Repeated prompt prefixes may be cached. All attempts including failures are counted. The model may produce different results across repetitions.

| Final run, 12 posts per extractor | X archive | Podcast |
|---|---:|---:|
| Generation calls | 16 | 12 |
| Prompt tokens, total | 7,703 | 4,085 |
| Completion tokens, total | 1,487 | 1,226 |
| Server time per post, median | 763 ms | 730 ms |
| Server time per post, p95 | 2,425 ms | 1,299 ms |
| Harness wall time per post, median | 1,082 ms | 961 ms |
| Harness wall time per post, p95 | 2,666 ms | 1,549 ms |
| Rejected replies | 1 | 2 |

Each inner array in the results records prompt tokens, completion tokens and server milliseconds summed across prompt processing and prediction for a single call. Server time per post adds the calls. With 12 observations nearest-rank p95 is the slowest case. The legacy and current slowest cases both failed. Wall times exclude painting, capture, queueing, real archive retrieval and hover speculation. A fast error never counts as a useful question. These results show a call-count reduction on this set only. No throughput advantage at equal quality has been established.

## Refreshing show history

[episodes.json](../copilot/episodes.json) contains brief editorial paraphrases. EP01–16 reflect the published titles and descriptions in the dated 7 November 2026 channel catalogue. EP18–23 use the [published show listing](https://superlinear.fm/episodes) checked against final description and chapter files. EP17's local URL was still a placeholder and the public listing did not include that episode. No timestamps were inferred from draft chapters. The old practices overview is useful for discovery but does not prove a conclusion. No personal notes, analytics or transcripts ship here.

Make a local copy of the JSON. For each episode, verify the video, title and content. Use a unique EP number, a direct `https://youtu.be/` link and short arrays of practices, questions, findings and open issues. Omit unknowns. Keep each entry below 220 characters. These passages can enter an inference request. Include only reviewed show material. Check the structure and inspect the match before opting in.

```sh
python3 -m copilot.catalogue copilot/episodes.json --query 'We gave the agent live sliders for typography and spacing.'
```

Replace the filename in this command with the path to your copy. To use it in the extension, put the checked file under the app's local data directory as `episodes.json` beside its database. For standalone Python runs set `PODCAST_CATALOGUE` to an absolute file path. The next lookup checks the file's modification time, rebuilding in memory only when it changes. Existing saved interpretations keep their original provenance. A malformed override yields no match.

The index requires two shared content terms with at least one beyond generic vocabulary. It normalizes by passage length and abstains on close ties. Sparse, ambiguous and paraphrased examples can be missed. A link is a lead to inspect, never a claim of exhaustive coverage.

## Information panel comparison

This was an earlier experiment in generating short, free-form panels for individual posts. It predates the podcast prompt and its JSON schema. It does not exercise Chrome, the archive, retrieval or the editorial retry.

[Prompts and ten synthetic inputs](panel-inputs.json) · [240 timing measurements](panel.csv) · [Summary script](summarize.py)

From the repository root, run `python3 evaluations/summarize.py` to recompute the medians without loading a model. Each median covers 30 requests.

| Configuration | Layout median | Plain median |
| --- | ---: | ---: |
| Flint 1.1 NVFP4 | 520.8 ms | 392.1 ms |
| Qwen4-35B-A3B UD-Q4_K_S | 682.5 ms | 699.5 ms |
| Inkling 2 Mini UD-Q4_K_M | 631.2 ms | 672.4 ms |
| Inkling 2 Mini · text prefill | 719.0 ms | 727.0 ms |

Each configuration used a warm RTX 4090, llama.cpp, one warm-up, two prompts and three repetitions of the same ten posts per prompt. Seed = 43 + post index + 100 × repetition, starting at zero. Requests streamed at temperature 0.3, top-k 20, top-p 0.95 and a cap of 1,320 output tokens. Reasoning was requested off with a budget of zero. Qwen used CPU placement for one tensor group. Both Inkling runs suppressed the thinking marker. The text-prefill variant additionally continued from a newline in the assistant channel.

`done_ms` measures client elapsed time through completion, including transport. All requests count, regardless of output quality. These preliminary measurements depend on the prompt, runtime settings and repeated inputs. They do not establish an advantage at equal quality.

## Testing the interaction

The [browser harness](../tests/hover_live.py) reads [synthetic post texts](hover-inputs.json). Its simulated mode exercises the save and cancellation paths without a model. The live mode uses the configured Flint server. See [verification](../VERIFICATION.md#checking-the-interaction) for the measurement boundaries.

The [offline replay](../docs/setup.md#no-installation) pairs selected synthetic inputs with [recorded Flint proposals](../replay/proposals.json). The examples illustrate how a question evolves as evidence arrives. Use the matched experiment above for evaluation.
