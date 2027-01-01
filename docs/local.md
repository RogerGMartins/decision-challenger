# Local inference for the first study

Use Python 3.11 or later from the source root. Work in a private sibling directory. The external benchmark is only a reference for an extension. It is unnecessary for the primary experiment.

The Python package does not download software. Download the runtime and weights separately into a local folder **outside the release**. Verify file hashes before use. Check the upstream license and model limitations for any distribution or deployment. A GPU is useful but optional.

| Component | Pinned artifact and source | SHA-256 |
|---|---|---|
| Server | [llama.cpp b13844, Windows Vulkan x64](https://github.com/ggml-org/llama.cpp/releases/tag/b13844), file `llama-b13844-bin-win-vulkan-x64.zip` | `c6d1879e9a408fc00db48ab6059a3d40fab4e6b6939f051e049366747f611ad0` |
| qwen | [Unsloth Qwen3-4B-Instruct-2507 Q4_K_M](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/blob/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_K_M.gguf) | `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597` |
| phi | [Bartowski Phi-3.5-mini-instruct Q4_K_M](https://huggingface.co/bartowski/Phi-3.5-mini-instruct-GGUF/blob/6d70da17e749a471ccb62ade694486011a75cda3/Phi-3.5-mini-instruct-Q4_K_M.gguf) | `e4165e3a71af97f1b4820da61079826d8752a2088e313af0c7d346796c38eff5` |
| External source | [BBH three-object JSON, original bytes](https://raw.githubusercontent.com/suzgunmirac/BIG-Bench-Hard/9ee07bd481feebf959a6b59d61ea57bdcf30964d/bbh/logical_deduction_three_objects.json), save as `../three.json` | `e590fae72e3a6041fbd23bd8ff6b74baf44ca563f6ba40a041c55e7b867c1681` |

Check a file with `Get-FileHash -Algorithm SHA256 -LiteralPath path/to/file` in PowerShell or `sha256sum path/to/file` on Linux. Upstream model documentation is available for [Qwen](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) and [Phi](https://huggingface.co/microsoft/Phi-3.5-mini-instruct). The driver uses the local [llama.cpp server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md), including its grammar and prefix caching support.

Use one local server at a time. Example for Qwen, with the server available on PATH and the weights renamed for convenience.

```sh
llama-server -m ../qwen4.gguf --alias qwen --host 127.0.0.1 --port 18581 -np 1 -c 3072 -t 5 -ngl 99 --offline --no-ui --no-slots --no-warmup --cache-ram 128 --reasoning off --log-disable
```

Switch to `-m ../phi.gguf --alias phi` for Phi. Wait for the weights to finish loading before starting a client. If the initial model list returns HTTP 503 during startup, let the server finish loading and start the same command again. The recorded run used Vulkan GPU offload. Set `-ngl 0` for CPU execution. Backend changes, chat templates, rounding, prompt-cache state, kernel selection and inference builds can change outputs even at zero temperature. Model aliases are checked before a run. They are labels, so independently check your local file. Never expose the server on a public interface.

Each request is a fresh one-message chat. The primary grammar asks for a one-line finding, then a choice. The total generation cap is 88 tokens. Sampling uses temperature 0 and seed 2029. The open extension has its own 160-token cap and a single-line response with an action first. Token counts are actual server-reported counts. Input counts include cached tokens, which are recorded separately in the main trace. Server elapsed times are contextual and should not be used as portable latency guarantees.


### Main experiment

Load Qwen as above. In a second terminal run the first command. Stop that server after the run finishes, load Phi with its own alias and file, then run the second command and score the completed pair.

```sh
python -B -m study.run --model qwen --out ../replication/main/qwen.jsonl
python -B -m study.run --model phi --out ../replication/main/phi.jsonl
python -B -m study.analysis --evidence ../replication --out ../new-scores
```

Use a fresh directory for each independent run. The runner resumes validated, complete records if interrupted. Preserve malformed results and document any transport failures. New traces and decision tables are private. Compare the resulting primary.json with the released summary. Never copy the additional files into the public repository. The extension statistics are provided for inspection. Their historical reply-dependent grading and routing cannot be reconstructed here.
