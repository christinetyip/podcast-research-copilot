# Run Podcast Research Copilot

[Back to the project](../README.md) · [Download the standalone replay](https://github.com/christinetyip/podcast-research-copilot/releases/download/v1.0.0/Podcast-Research-Copilot.html)

## No installation

Open the downloaded HTML file locally, then hover over the first post for two seconds, press Option + X or tap it. Choose **Open pitch**. Compare the correction with the opening report in **Source notes**. Add the question to **Next episode** and edit it. Reload to reset the demo.

This file combines [synthetic posts](../evaluations/hover-inputs.json) and [recorded Flint proposals](../replay/proposals.json) with fictional names, illustrative dates and editorial categories. The examples use the original actions, questions, tools and interpretations. The replay omits fields such as experiments and full episode passages. The two-second timer gives you time to cancel. It is independent of model speed. Changes stay in memory and Ask Flint is unavailable.

Build the same file with Python 3.11+ from the repository root. Choose a new output path.

```sh
python3 replay/public_demo.py /tmp/Copilot.html
uv run tests/replay.py /tmp/Copilot.html
```

The optional second command requires [Playwright Chromium setup](../VERIFICATION.md#repeat-the-checks). It exercises desktop and touch interactions with the browser offline and fails on HTTP requests.

## Try the synthetic example on macOS

Use Chrome, Python 3.11 or newer and uv. The first setup needs internet access to install the pinned native host dependencies. The example runs without an X account or GPU.

1. Clone the repository to a stable location and run `python3 install.py` from its root. This registers a local Chrome native messaging bridge for the current macOS user. Moving the checkout requires re-registration.
2. Open `chrome://extensions`, enable Developer mode and choose **Load unpacked**. Select the `extension` directory. Leave personal capture off for the demo.
3. Click the extension icon, then **Try demo**. The separate demo database contains synthetic originals and explicitly authored interpretations.
4. Hover for two seconds over the browser performance claim. Moving away, scrolling or pressing Escape cancels the countdown. Option + X opens the panel immediately. Open its pitch and compare the reported baselines. Add the idea to **Next episode** and edit your opener.
5. Use **Dashboard** to return to Episode ideas. **Demo feed** takes you back to browsing.

## Live inference on a private desktop

The public checkout does not include a launcher or model weights. A stock llama.cpp endpoint alone will not enable inference. To use an existing compatible launcher, set its absolute path **at registration time**.

```sh
FLINT_LAUNCHER=/absolute/path/to/launcher.py python3 install.py
```

Only point this at trusted Python code. The bridge imports the file. [inference.py](../copilot/inference.py) expects a module with a `SERVER` command string and a `session()` context manager that yields a client. Its `complete(messages, temperature=..., max_tokens=..., response_format=...)` method must support schema-constrained JSON and return the JSON text under `choices[0].message.content`. Check the effective reasoning settings in your runtime. The adapter replaces a specific 1,024-token budget string with zero. It cannot enforce that configuration for an arbitrary launcher.

The tested setup used Flint 1.1 NVFP4 with llama.cpp on a private RTX 4090 desktop. The Mac runs Chrome, the bridge and SQLite. A portable adapter for a user-configured llama.cpp server is a next step. Without the launcher, use the demo and text or metadata search. Semantic search additionally requires the local artifacts and checksums in [encoder.py](../copilot/encoder.py).

Pause the old extension first. Only one capture extension and one private launcher should be active. Enable intentional capture and analysis under **Privacy & capture**. Refresh any X tabs that predate the install.

- Hold the pointer over verified public post text for 1.5 seconds or press Option + X. Move away, scroll or press Escape to cancel before the ring completes. Hovering a verified embedded post targets its author.
- **Open pitch** shows the evolving question and its evidence. Change a tool chip to see who else mentioned it in your saved posts over 48 hours. Use **+** for a missed name. Tool selection never changes the pitch.
- In **Episode ideas**, filter or open a brief, then add it to **Next episode**. Edit and move segments there. Removing a segment leaves the evidence in Saved posts.
- In **Saved posts**, search every retained original, add notes, correct tool names, rerun a single analysis or review a local deletion. **Ask Flint** starts from a pitch’s sources when opened inside its brief. Review the coverage and citations before saving an answer.

## What stays private

Visible post text may reach the configured private desktop after 300 ms of stable hover when analysis is enabled and Flint is warm and idle. Provisional work remains in memory. An unfinished hover leaves no entry, although generation may consume GPU time. A deliberate save persists locally even when inference is unavailable. The extension requests a small author photo from X’s image service only after persistence. Images and private notes stay out of inference. The model may stay loaded for one idle hour.

The native host keeps the personal archive under `~/Library/Application Support/Podcast Research Copilot`. Treat that directory and its backups as private. Local removal leaves X untouched. Historical answers that you chose to save can contain old details and show missing-source warnings. Remove those answers separately. The importer is a one-time operator tool. It never runs during installation or startup.

## Private replay export

The [public builder](../replay/public_demo.py) never opens a database. The separate operator workflow below includes real post content.

To package a private review copy, prepare a list of reviewed public post IDs outside the checkout, in feed order, with the original contribution for each pitch. Optionally supply a directory of reviewed post media named by ID. Include only post content and strip audio from video. Run:

```sh
python3 replay/build.py "$DATABASE" "$SELECTION" "$OUTPUT" --media "$MEDIA_DIR"
uv run tests/replay.py "$OUTPUT"
```

Choose a new HTML path outside the repository. The exporter reads a snapshot and excludes posts with notes or manual edits. The file contains identifiable posts, author names, cached portraits and model outputs in clear text. Keep the selection, media and output private and review before sharing.
