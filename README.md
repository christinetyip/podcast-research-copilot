# Podcast Research Copilot

**Turn everyday browsing into podcast research, in real time.**

Hover over a public post on X and **Flint 1.1** can turn a reported result into a question for the show. A later correction can change the brief before we record.

I built this Chrome extension for [Superlinear](https://superlinear.fm/) to explore **continuous intelligence**. Can a local model do useful work while I’m still reading?

[**Try the offline replay**](https://github.com/christinetyip/podcast-research-copilot/releases/download/v1.1.1/Podcast-Research-Copilot.html) · [Architecture](#architecture) · [Results and limitations](VERIFICATION.md) · [Run Flint with llama.cpp](docs/setup.md#live-inference-with-llamacpp)

![A real hover over an inference benchmark opens an episode question. The recording brief suggests a comparison to run before recording, and the dashboard shows 225 analyzed posts.](docs/screenshots/hover.gif)

*18 seconds. The hover runs at actual speed, followed by excerpts from saved views. The timing labels explain the gesture. [Download the MP4](https://github.com/christinetyip/podcast-research-copilot/releases/download/v1.1.1/Copilot.mp4).*

## What it does

A developer reports a faster inference engine. The interesting question for our listeners is when they should switch. The panel proposes that question and shows who else has discussed the tools in my saved posts. The recording brief keeps the original claim beside a test we could run ourselves.

[Episode ideas](docs/screenshots/ideas.png) → [Recording brief](docs/screenshots/brief.png) → [Next episode](docs/screenshots/outline.png)

## Continuous intelligence

I co-host a podcast about building software with coding agents. By recording day I may remember a compelling claim and miss the correction three posts later.

The pattern is to give software a standing goal, let it interpret small interactions in that context, and let the evidence accumulate. Here the goal is finding a question worth debating. The software can start a pitch, strengthen it, challenge it, keep a post as background or set it aside. I decide what goes on air.

The same pattern could help a developer tool connect a new bug report to a workaround that failed last week. The engineering question is how much useful work can finish while the user is still reading.

## Why Flint 1.1?

### Open-ended extraction

I can write a rule to count mentions of a tool I already know. I wanted the extension to pick up a tool I’d never heard of and suggest a question specific to the claim. In the demo, Flint picks out three inference engines, the hardware they ran on and the performance difference the author reported. That gives us a comparison we can try to reproduce on the show.

### Privacy

The other constraint is where inference runs. A hover is tentative. I’m comfortable letting a model on my own desktop start reading a public post before I save it. I wouldn’t send every tentative hover to a hosted model provider.

### Speed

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

### Install the Chrome extension on macOS

I ran Chrome on my Mac and Flint 1.1 NVFP4 on a desktop RTX 4090 with **24 GB of GPU memory**. The two machines connected over a private tunnel.

If you have access to a compatible GPU, give your coding agent [this repository link](https://github.com/christinetyip/podcast-research-copilot). Ask it to follow the [setup guide](docs/setup.md#live-inference-with-llamacpp), check your hardware, test Flint with a synthetic post and install the extension. Leave personal capture off until you’re ready to save posts.

Prefer to [set it up manually](#run-a-live-example-with-llamacpp)? Start with the llama.cpp example below.

### Try the offline demo

If you don’t have compatible hardware or can’t install an extension, you can still explore the full recording brief in your browser.

1. **[Download the standalone HTML replay](https://github.com/christinetyip/podcast-research-copilot/releases/download/v1.1.1/Podcast-Research-Copilot.html)** and open it locally. No account, extension, GPU or installation required.
2. Hover over the first post for **1.5 seconds** or tap it. Choose **Open pitch**. Compare the corrected expired-card test with the original report in **Source notes**.
3. Check off a task under **Before recording**. Add the idea to **Next episode** and edit the question. Your checklist follows the idea. Reload to start over.

The replay pairs synthetic posts and [recorded Flint proposals](replay/proposals.json) with [sample host notes](replay/host-notes.json) written for the demo. The [macOS extension demo](docs/setup.md#try-the-synthetic-example-on-macos) uses a separate set of authored examples.

### Run a live example with llama.cpp

The [included adapter](copilot/llama_cpp.py) needs Python 3.11+ and a running `llama-server` with Flint 1.1 weights.

[Start the server](docs/setup.md#start-the-server) with the alias `flint` on `127.0.0.1:8080`. Then run this in a second terminal.

```sh
git clone https://github.com/christinetyip/podcast-research-copilot.git
cd podcast-research-copilot
python3 -m copilot.llama_cpp
```

The check sends one synthetic post through the extension’s editorial prompt and validator. It prints Flint’s decision and any proposed question without opening Chrome or your archive. [Using a different port or an API key?](docs/setup.md#check-one-synthetic-post)

Once the check passes, [connect Chrome on macOS](docs/setup.md#connect-chrome-on-macos), enable capture and analysis, then refresh any open X tabs. Hover over the text of a public post for **1.5 seconds** to save it and open the panel.

## Verification and limitations

**113 Python tests** run alongside worker and Chromium checks. TLC explored **3,418 distinct states** in the editorial TLA+ model. The Quint models separately check behaviors such as cancellation, deletion during inference and recovery after storage failure.

These checks cover modeled behavior under explicit assumptions. They cannot establish that two sources belong together or that a model’s interpretation is true. Read the original before using a claim on air.

```sh
python3 evaluations/summarize.py
```

Recompute the response-time medians with the Python standard library. [Run the test suite](VERIFICATION.md#repeat-the-checks) · [Inspect evaluation data](evaluations/README.md) · [Recheck the formal models](docs/flows/README.md#recheck)

## License

The original code and documentation are available under the [MIT License](LICENSE). Superlinear branding, recordings, screenshots and third-party material are excluded from that grant. [Inter has its own license](extension/fonts/LICENSE-Inter.txt). Model weights are distributed separately.
