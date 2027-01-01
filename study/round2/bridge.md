# Can the earlier results be reproduced with larger models?

Local plan recorded before this round of inference. This is a descriptive comparison on already published problems. The two unrelated format questions used to check account access are excluded. The first study remains unchanged.

Take the same 48 briefs as the original wording extension, one per role and task, using the confident cue from the main study. Each appears twice, once with the best answer proposed and once with the pre-existing lure. Use GPT-6.1 Terra, GPT-6.2 Sol and GPT-6.3 Astra through ChatGPT sign-in in the Codex CLI at low reasoning effort. The choice of low effort holds the advertised setting constant. That setting does not guarantee equal computation.

Run the original ordinary prompt, the one-line nudge and the structured blind review. Reuse each blind result across the two suggestions. When ordinary and blind valid choices conflict run the original reconciliation once. Reconstruct the selective route with its original eligibility screen and the review-all route. Invalid choices are scored wrong. A transport interruption can be retried once. Never retry an answer based on its quality.

The original prompt bodies are embedded in shuffled groups of twelve unrelated questions with a common JSON response instruction. Opposing suggestions for the same brief never share a call. Synthesis batches contain only conflicts. Shuffle seed and order are in [bridge.py](bridge.py). The historical adapter (excluded from the public build) requested a fresh ephemeral, read-only invocation without memory, web search, plugins or shell tools. Assistant tool events are rejected. Store only final responses, counts, timings, CLI version and task metadata. Never export a login or platform identifier.

Count correct decisions, fixes and spoils relative to the nudge and the number of bad changes to sound proposals. Compare the same subset in the two archived local model traces. A batch is a single model call. A routed pass is a model reading of an item. Shared blind answers give no independent replication. Neither this comparison nor any difference between earlier and current models isolates parameter count. Prompt scaffolding, batching and generation settings differ. No model weights, temperature, paid API, standalone ChatGPT web interface or training run is involved in this extension.

Pause at complete batches to check subscription usage. If allowance or time prevents completing the design, report the completed subset with missing strata and do not pool it as complete.
