# Podcast Research Copilot

**Turn everyday browsing into podcast research, in real time.**

Hover over a public post on X and **Flint 1.1** can turn a reported result into a question for the show. A later correction can change the brief before we record.

I built this Chrome extension for [Superlinear](https://superlinear.fm/) to explore **continuous intelligence**. Can a local model do useful work while I’m still reading?

[**Try the offline replay**](https://github.com/christinetyip/podcast-research-copilot/releases/download/v1.1.0/Podcast-Research-Copilot.html) · [Architecture](#architecture) · [Results and limitations](VERIFICATION.md) · [Run Flint with llama.cpp](docs/setup.md#live-inference-with-llamacpp)

![A real hover over an inference benchmark opens an episode question. The recording brief suggests a comparison to run before recording, and the dashboard shows 225 analyzed posts.](docs/screenshots/hover.gif)

*18 seconds. The hover runs at actual speed, followed by excerpts from saved views. The timing labels explain the gesture. [Download the MP4](https://github.com/christinetyip/podcast-research-copilot/releases/download/v1.1.0/Copilot.mp4).*

## What it does

A developer reports a faster inference engine. The interesting question for our listeners is when they should switch. The panel proposes that question and shows who else has discussed the tools in my saved posts. The recording brief keeps the original claim beside a test we could run ourselves.

[Episode ideas](docs/screenshots/ideas.png) → [Recording brief](docs/screenshots/brief.png) → [Next episode](docs/screenshots/outline.png)

## Continuous intelligence

I co-host a podcast about building software with coding agents. By recording day I may remember a compelling claim and miss the correction three posts later.

The pattern is to give software a standing goal, let it interpret small interactions in that context, and let the evidence accumulate. Here the goal is finding a question worth debating. The software can start a pitch, strengthen it, challenge it, keep a post as background or set it aside. I decide what goes on air.

The same pattern could help a developer tool connect a new bug report to a workaround that failed last week. The engineering question is how much useful work can finish while the user is still reading.

## Why Flint 1.1?

I can write a rule to count mentions of a tool I already know. I wanted the extension to pick up a tool I’d never heard of and suggest a question specific to the claim. In the demo, Flint picks out three inference engines, the hardware they ran on and the performance difference the author reported. That gives us a comparison we can try to reproduce on the show.

The other constraint is where inference runs. A hover is tentative. I’m comfortable letting a model on my own desktop start reading a public post before I save it. I wouldn’t send every tentative hover to a hosted model provider.

Could a local model finish a useful first pass during a hover? I started with a smaller task on one RTX 4090. Each model generated a short information panel for the same ten synthetic posts, three times each.

| Model · layout prompt | Median response time |
| --- | ---: |
| Flint 1.1 NVFP4 | 521 ms |
| Inkling 2 Mini | 631 ms |
| Qwen4 35B A3B | 683 ms |
| Inkling 2 Mini · text prefill | 719 ms |

That gave me a reason to try Flint inside the extension. These are preliminary generation timings. Output quality varied, and the timings alone can’t tell us which model makes a better editor. [Timing data and both prompts](evaluations/README.md#information-panel-comparison) · [What happened in the browser](#what-i-learned)

## Speculative inference

A deliberate hover takes **1.5 seconds**. After **300 ms** over the same eligible post, an already warm, idle Flint session can start working. That leaves up to **1.2 seconds** to prepare a question.

- **Move away, scroll or press Escape** and the preview is discarded. A running model call can still consume GPU time.
- **Complete the hover or press Option + X** and the original is saved locally, even if the model is offline. Only a matching source version can use the preview.
- **If Flint is cold or busy**, the save takes priority. A passing hover never starts a cold model.

With analysis enabled, visible text can reach the configured Flint server before the save. The preview stays out of persistent storage. [Privacy and storage](docs/setup.md#what-stays-private) · [Hover model and cancellation tests](docs/flows/hover/README.md)

## Architecture

Follow one hover from the [Chrome extension](extension/) through the [native messaging host](host.py) into the [Python package](copilot/). Flint proposes an interpretation. Only the host can attach it to a saved source.

| Stage | What to look for |
| --- | --- |
| [Capture](extension/capture.js) → [worker](extension/worker.js) | Recheck the post under the pointer. Queue confirmed saves until the host acknowledges them. |
| [Preview](copilot/preview.py) → [retrieval](copilot/catalogue.py) | Keep speculative work in memory. Look for relevant existing pitches and at most one matching passage from the show. |
| [Editorial prompt](copilot/editorial.py) → [inference](copilot/inference.py) | Request one structured proposal. A copied suggestion can trigger one retry without the list of pitches. |
| [Validation](copilot/editorial.py) → [storage](copilot/store.py) | Check references and source revisions. Keep original text, model output and manual edits separate. |
| [Pitch assembly](copilot/pitches.py) → [dashboard](extension/archive.js) | Group contributions into questions, surface corrections and keep the recording outline editable. |

**One path worth tracing.** Move away halfway through a hover. The [preview controller](copilot/preview.py) drops the candidate. If the model replies while you’re reading the next post, that reply must never appear under the new post. A [regression test](tests/test_preview.py) switches posts mid-request and checks both records in SQLite.

The [replay builder](replay/), [experiments](evaluations/) and [tests](tests/) run separately from the extension.

[Design evolution](PIVOT.md) · [Quint models and counterexamples](docs/flows/README.md) · [Editorial TLA+ specification](docs/flows/editorial/Editorial.tla)

## What I learned

**The gesture gives the model time to work.** I originally thought about speed in tokens per second. Then I noticed that the pause I needed to distinguish reading from scrolling also gave Flint time to prepare a question. Moving the start of inference earlier meant I could keep the full 1.5 seconds for the reader to change their mind.

**A correction can be more valuable than a new idea.** In the [offline replay](docs/setup.md#no-installation), an engineer credits a new test method with catching an expired-card bug. Then they fix the date in the old test and it catches the bug too. Flint links the correction to the original question. When I open the brief, I can see exactly why the takeaway changed.

**Give the model a narrow job.** Flint proposes how a post changes the story. The application owns the source, checks which pitch a reply refers to and keeps my edits intact. That separation also makes recovery testable. The [Quint model](docs/flows/proposal/README.md) checks what happens if I delete a post during a retry.

## Try it yourself

1. **[Download the standalone HTML replay](https://github.com/christinetyip/podcast-research-copilot/releases/download/v1.1.0/Podcast-Research-Copilot.html)** and open it locally. No account, extension, GPU or installation required.
2. Hover over the first post for **two seconds** or tap it. Choose **Open pitch**. Compare the corrected expired-card test with the original report in **Source notes**.
3. Add the idea to **Next episode** and edit the question. Reload to start over.

The replay uses synthetic posts and recorded Flint results. The [macOS extension demo](docs/setup.md) uses authored examples.

### Run a live example with llama.cpp

The [included adapter](copilot/llama_cpp.py) connects to a running `llama-server`. You supply the Flint 1.1 weights and server. [Start the server](docs/setup.md#live-inference-with-llamacpp) with the alias `flint` on `127.0.0.1:8080`, then run this from the repository root with Python 3.11+.

```sh
python3 -m copilot.llama_cpp
```

This sends one synthetic post through the same editorial prompt and validation code as the extension. It prints Flint’s decision and any proposed question without opening Chrome or your archive. [Connect the macOS extension](docs/setup.md#connect-chrome-on-macos) once the check passes.

<details>
<summary><strong>Run Flint on your own hardware</strong> · Prompt for your coding agent</summary>

I tested this with Chrome and the native host on macOS, connected through a private tunnel to Flint 1.1 NVFP4 on an RTX 4090.

Open the repository in your coding agent and paste this prompt.

```text
Help me run Podcast Research Copilot with Flint 1.1
on my own hardware.

Read README.md, docs/setup.md, copilot/llama_cpp.py,
copilot/inference.py and install.py first.

1. Inspect my operating system, GPU, available memory
   and existing inference runtimes.

2. Recommend a compatible Flint 1.1 configuration.
   Explain any hardware or platform limitations.

3. Use the included llama.cpp adapter. Start or connect
   to a trusted llama-server with the alias flint.
   Keep the server on loopback. Use a private tunnel
   if the GPU is on another machine.

4. Keep machine-specific configuration outside Git.
   Preserve local processing and privacy guarantees.

5. Run python3 -m copilot.llama_cpp with the synthetic
   post. Leave personal capture off. Ask me before
   replacing any existing Chrome bridge registration.

6. Run the existing automated tests and explain
   how to launch the extension.

Preserve the existing application behavior.
Do not substitute another model without asking me.
Clearly distinguish simulated results from live inference.
```

</details>

## Verification and limitations

**113 Python tests** run alongside worker and Chromium checks. TLC explored **3,418 distinct states** in the editorial TLA+ model. The Quint models separately check behaviors such as cancellation, deletion during inference and recovery after storage failure.

These checks cover modeled behavior under explicit assumptions. They cannot establish that two sources belong together or that a model’s interpretation is true. Read the original before using a claim on air.

```sh
python3 evaluations/summarize.py
```

Recompute the response-time medians with the Python standard library. [Run the test suite](VERIFICATION.md#repeat-the-checks) · [Inspect evaluation data](evaluations/README.md) · [Recheck the formal models](docs/flows/README.md#recheck)

## License

The original code and documentation are available under the [MIT License](LICENSE). Superlinear branding, recordings, screenshots and third-party material are excluded from that grant. [Inter has its own license](extension/fonts/LICENSE-Inter.txt). Model weights are distributed separately.
