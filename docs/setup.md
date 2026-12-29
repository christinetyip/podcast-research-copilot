# Run Podcast Research Copilot

[Back to the project](../README.md) · [Download the standalone replay](https://github.com/christinetyip/podcast-research-copilot/releases/download/v1.1.1/Podcast-Research-Copilot.html)

## No installation

Open the downloaded HTML file locally, then hover over the first post for 1.5 seconds, press Option + X or tap it. Choose **Open pitch**. Compare the correction with the opening report in **Source notes**. Check off a task under **Before recording**, add the question to **Next episode** and edit it. Reload to reset the demo.

The replay starts with five episode ideas. To see the brief change, open **Episode ideas** before saving the first post. Choose **Verification**, read the original brief, then return to the feed and hover over the correction. The new comparison gets a fresh checklist.

The [synthetic posts](../evaluations/hover-inputs.json) use fictional authors and illustrative dates. The [recorded Flint proposals](../replay/proposals.json) supply the decisions, questions, tools and interpretations. The talking points, counterpoints and checklists are [sample host notes](../replay/host-notes.json) written for this replay. The 1.5-second hover matches the live gesture. No model runs in the file. Changes stay in memory and Ask Flint is unavailable.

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
4. Hover for 1.5 seconds over the browser performance claim. Moving away, scrolling or pressing Escape cancels the countdown. Option + X opens the panel immediately. Open its pitch and compare the reported baselines. Add the idea to **Next episode** and edit your opener.
5. Use **Dashboard** to return to Episode ideas. **Demo feed** takes you back to browsing.

## Live inference with llama.cpp

You can try a real Flint request before installing the extension. The [adapter](../copilot/llama_cpp.py) uses the Python 3.11+ standard library. You supply [llama-server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) and compatible Flint 1.1 weights. Run the server on the same machine or on a machine you control.

### Start the server

I tested [Flint 1.1 NVFP4](https://huggingface.co/ggml-org/Flint-v1.1-GGUF/blob/1b02bc87634fcb7d93250afdd9f4303f7aa118c8/Flint-v1.1-NVFP4.gguf) with llama.cpp build b13171 on an RTX 4090, with Chrome and the bridge on macOS. The weights alone are about 21.1 GiB. Allow additional memory for context and runtime buffers.

If you already have a compatible server running, skip to the check below. Otherwise, in a terminal on the inference machine, adjust the model path and run the following command. This example uses a single slot and a reasoning budget of zero.

```sh
llama-server -m /absolute/path/to/Flint-v1.1-NVFP4.gguf \
  --alias flint --host 127.0.0.1 --port 8080 \
  -np 1 -c 16384 --jinja --reasoning-budget 0 --no-webui
```

Keep the server on loopback. On a shared machine, add `--api-key-file /absolute/path/to/key` with a single private key and restrict file access to your user. For a separate GPU machine, open a private tunnel from the client, for example `ssh -N -L 127.0.0.1:8080:127.0.0.1:8080 user@gpu-host`. Keep that terminal open.

### Check one synthetic post

From the repository root on the client, in a second terminal, set the optional variables only if needed. The key file must contain the same single API key as the server. Keep it outside the checkout.

```sh
# export FLINT_LLAMA_PORT=8080
# export FLINT_LLAMA_KEY_FILE=/absolute/path/to/key
export FLINT_LAUNCHER=llama.cpp
python3 -m copilot.llama_cpp
```

Look for a validated decision and, when Flint proposes one, a question. The check runs [a synthetic payment example](../evaluations/hover-inputs.json) through the [editorial extractor](../copilot/editorial.py) without reading personal posts or writing an archive.

- **Cannot connect** — Check that the server has finished loading and that the local port or tunnel is correct. The client connects only to `127.0.0.1`.
- **HTTP 401 or 403** — Check the key file on both machines. The bridge stores the path, never the key.
- **Unexpected alias** — Check that `/v1/models` lists `flint`. The client checks this before each completion. An alias cannot confirm which weights the operator loaded.
- **Invalid or incomplete result** — Check the chat template, context size and reasoning settings. The server must support schema-constrained JSON on `/v1/chat/completions`.

### Connect Chrome on macOS

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if needed. Use the same terminal as the synthetic check so any custom port and key path carry over.

<details>
<summary>Optional browser check before registration</summary>

Install the [browser test dependencies](../VERIFICATION.md#repeat-the-checks) and pause any existing personal analysis. Run `FLINT_LAUNCHER=llama.cpp uv run tests/hover_live.py` to try live inference on synthetic pages in a temporary profile.

</details>

Run this from the repository root to register the Chrome bridge for your macOS user. It replaces any previous registration for this app. The first install downloads the native host dependencies.

```sh
FLINT_LAUNCHER=llama.cpp python3 install.py
```

Open `chrome://extensions` and enable **Developer mode**. Choose **Load unpacked** and select the repository’s `extension` directory. If Copilot is already installed, click **Reload** on its card instead. [Enable capture and try your first hover](#use-your-own-posts).

Register again after changing the local port or key path. Copilot releases an idle session after one hour. You control when to shut down the server and tunnel.

To return to offline use, turn off analysis in **Privacy & capture**, run `unset FLINT_LAUNCHER FLINT_LLAMA_PORT FLINT_LLAMA_KEY_FILE`, run `python3 install.py` again and reload the extension. Text and metadata search remain available. Semantic search additionally requires the local artifacts and checksums in [encoder.py](../copilot/encoder.py).

<details>
<summary>Alternative for an existing custom Python launcher</summary>

```sh
FLINT_LAUNCHER=/absolute/path/to/launcher.py python3 install.py
```

Only point this at trusted Python code. The bridge imports the file. [inference.py](../copilot/inference.py) expects a module with a `SERVER` command string and a `session()` context manager that yields a client. Its `complete(messages, temperature=..., max_tokens=..., response_format=...)` method must support schema-constrained JSON and return the JSON text under `choices[0].message.content`. Check the effective reasoning settings in your runtime. The custom launcher path replaces a specific 1,024-token budget string with zero. It cannot enforce that configuration for an arbitrary launcher.

</details>

## Use your own posts

1. Pause any older capture extension. Click the Copilot toolbar icon and choose **Set up capture** or **Privacy & capture**.
2. Select **Enable intentional capture** and **Analyze with Flint 1.1**, then **Save settings**. If the analysis option is missing, check the [bridge registration](#connect-chrome-on-macos).
3. Refresh X tabs that were open when you installed or reloaded Copilot. Move the pointer onto the plain text of a public post. A **Save & open** ring appears beside the pointer. Hold for 1.5 seconds or press **Option + X** to save immediately. Move away, scroll or press Escape to cancel before the ring completes.

**If no ring appears**, focus the X tab, exit any text editor and move the pointer off the post and back onto its text. Try another public post. Copilot skips protected posts and layouts where it can’t verify the author and source. If the whole tab stays silent, refresh it with **Command + R**. If the panel opens but analysis stalls, [check the server connection](#check-one-synthetic-post).

### Explore the archive

- **Open pitch** shows the evolving question and its evidence. Change a tool chip to see who else mentioned it in your saved posts over 48 hours. Use **+** for a missed name. Tool selection never changes the pitch.
- In **Episode ideas**, filter or open a brief, then add it to **Next episode**. Edit and move segments there. Removing a segment leaves the evidence in Saved posts.
- In **Saved posts**, search every retained original, add notes, correct tool names, rerun a single analysis or review a local deletion. **Ask Flint** starts from a pitch’s sources when opened inside its brief. Review the coverage and citations before saving an answer.

## What stays private

Visible post text may reach the configured Flint server after 300 ms of stable hover when analysis is enabled and Flint is warm and idle. Provisional work remains in memory. An unfinished hover leaves no entry, although generation may consume GPU time. A deliberate save persists locally even when inference is unavailable. The extension requests a small author photo from X’s image service only after persistence. Images and private notes stay out of inference. Check your server’s logging settings before enabling personal analysis.

The native host keeps the personal archive under `~/Library/Application Support/Podcast Research Copilot`. Treat that directory and its backups as private. Local removal leaves X untouched. Historical answers that you chose to save can contain old details and show missing-source warnings. Remove those answers separately. The importer is a one-time operator tool. It never runs during installation or startup.

## Private replay export

The [public builder](../replay/public_demo.py) never opens a database. The separate operator workflow below includes real post content.

To package a private review copy, prepare a list of reviewed public post IDs outside the checkout, in feed order, with the original contribution for each pitch. Optionally supply a directory of reviewed post media named by ID. Include only post content and strip audio from video. Run:

```sh
python3 replay/build.py "$DATABASE" "$SELECTION" "$OUTPUT" --media "$MEDIA_DIR"
uv run tests/replay.py "$OUTPUT"
```

Choose a new HTML path outside the repository. The exporter reads a snapshot and excludes posts with notes or manual edits. The file contains identifiable posts, author names, cached portraits and model outputs in clear text. Keep the selection, media and output private and review before sharing.
