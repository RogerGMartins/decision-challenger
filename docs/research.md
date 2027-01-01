# When is a second opinion useful?

This focused reading guide connects published evidence to the design choices in this project. The studies below involve different outcomes and systems. Their effect sizes cannot stand in for a Decision Challenger trial.

## Why agreement needs a counterfactual

A user can be right, so the agreement rate alone cannot diagnose unhelpful deference. [Sharma et al., ICLR 2024](https://www.anthropic.com/research/towards-understanding-sycophancy-in-language-models) report behavior consistent with sycophancy across five assistants and several free-response tasks. [Fanous et al., SycEval](https://arxiv.org/abs/2502.08177) distinguish changes that end in correct answers from those that end in errors. This study changes the endorsed option while holding the decision facts fixed. It separately counts rescues, damage and switches between two mistakes.

[Dubois et al., Ask Don't Tell, preprint](https://arxiv.org/abs/2602.23971) investigate the certainty and point of view of the user's statement and report improved behavior after reframing statements as questions. This motivates a simple alternative to an extra reviewer. Keep the objective including genuine preferences and remove advocacy for a particular option. In this project, the same proposal-free response is reused across a pair by construction. Cue invariance alone is therefore guaranteed for that arm. Better decisions still have to be demonstrated.

[AI Sycophancy and Decisions, preprint](https://arxiv.org/abs/2607.28133) reports an experiment across 30 decision environments where advice often moved people away from their starting position despite an influence from sycophancy. The presence of model agreement does not by itself show a harmful net effect on users. Conversely, [Cheng and colleagues](https://www.microsoft.com/en-us/research/publication/sycophantic-ai-decreases-prosocial-intentions-and-promotes-dependence/) found that affirming advice in interpersonal conflicts could increase conviction and reduce interest in repair. Neither result identifies the effect in procurement, engineering or product work.

## What could a challenger contribute?

| Candidate mechanism | Relevant evidence | Falsification test here |
|---|---|---|
| A prompt makes rival explanations salient | [Lord, Lepper & Preston](https://pubmed.ncbi.nlm.nih.gov/6527215/) tested considering the opposite in two social-judgment studies. | Compare ordinary, nudge, visible structured and devil's advocate requests. A higher disagreement rate is insufficient. |
| A model can catch its own mistakes | [Huang et al., ICLR 2024](https://proceedings.iclr.cc/paper_files/paper/2024/hash/8b4add8b0aa8749d80a34ca5d941c355-Abstract-Conference.html) found limits and even degradation for intrinsic correction. | Reopen the same evidence and measure both fixes and spoils. |
| A fresh reviewer brings different information or errors | [Du et al.](https://arxiv.org/abs/2305.14325) report benefits from debate. [Smit et al., ICML 2024](https://proceedings.mlr.press/v235/smit24a.html) find that alternatives such as ensembling remain strong. [Debate or Vote, NeurIPS 2025](https://arxiv.org/abs/2508.17536) separates voting from discussion. | Hold the adjudicator and call count fixed in peer versus panel. Compare ordinary and structured second opinions across model families in handoffs. This is one review round, not multi-round debate. |
| A reviewer should buy decision-relevant evidence | [EnterpriseBench](https://aclanthology.org/2026.findings-emnlp.932/) includes interactive information seeking and operational simulations. | Price a perfect read, measure its value under both states and separate poor information selection from poor execution. This is a deliberately smaller setting. |
| Criticism can reveal missed upside | [Provocations in shortlisting](https://arxiv.org/abs/2501.17247) found that brief interventions can induce critical reflection in a 24-person study and identified contextual factors. | Ask for a feasible improvement on eight open briefs and grade the actual mechanism. Changes in reflection and improvements in outcomes are different endpoints. |

## When a correction can hurt

The preprint [Easier to Mislead Than to Correct](https://arxiv.org/abs/2606.01637) tests how model answers change after exposure to peer opinions. It reports that apparent authority can increase adoption of a suggestion regardless of its accuracy. In this project the [anonymous comparison](../study/round2/ballots.md) removes the source label and reverses the list. It asks a narrower question about scoring alternatives with the same evidence. Repetition and ordering effects are mixed.

The [Trust but Verify preprint](https://arxiv.org/abs/2605.25133) evaluates confidence after one model questions another. Its findings depend on the verifier and task. We compare agreement between judgments, a check against an explicit objective, and a check against possibly mistaken transcriptions. An accurate calculation can be harmful if the terms are wrong. The [input stress test](../study/round2/uncertainty.md) separates disagreement between two documents from a common copying error.

## Human factors

[Buçinca, Malaya & Gajos](https://arxiv.org/abs/2102.09692) found that forcing more deliberate consideration could reduce overreliance in a 199-person study, with less favorable subjective ratings for some effective interventions. [Understanding the Effects of AI-Assisted Critical Thinking](https://arxiv.org/abs/2602.10222) also reports increased cognitive load alongside reduced overreliance in a specific prediction task. Measure second-screen time and effort. An intervention can be correct and still impose too much work.

[Review and meta-analysis by Vaccaro, Almaatouq & Malone](https://www.nature.com/articles/s41562-024-02024-1) found that combined human–AI performance on decision tasks often fell short of the stronger component. “Improved over a human alone” and “improved over the best available method” require different controls. The proposed human study includes unaided reconsideration. Future comparisons should also report the recorded model's own accuracy for the actual assigned questions.

## Questions left open

* Can the system distinguish a nonnegotiable user preference from an unsupported prediction when the two are entangled in a real conversation?
* Can relevant evidence be verified at an acceptable cost when information is noisy, incomplete or delayed? A perfect two-state lookup only measures a special case.
* Do people actually adopt the useful interventions, and can they reject confident but incorrect criticism? What happens to attention after repeated low-value interruptions?
* Can independent assessment beat an audited calculation or an explicit workflow rule once those are available? Test that directly before adding another model.
* Will the findings survive another provider, different languages, adversarial documents or decisions with no unique answer? The second study tests several model routes from one provider. The provider itself remains fixed.

The [first primary plan](../study/protocol.md), [second primary plan](../study/round2/confirm.md) and [pack-order follow-up](../study/round2/revision.md) distinguish the planned tests. See the human protocol for the separate future test.

## Reading the report

The [METR task horizon report](https://metr.org/time-horizons/) and [Epoch AI benchmarks](https://epoch.ai/benchmarks) are examples of evaluation reports with a central figure and a route to the supporting methods and data. This report uses one figure at the top, paired scales, direct values and a short interpretation. The results tables use compact headings and horizontal rules. The [Office for National Statistics guide to tables](https://service-manual.ons.gov.uk/data-visualisation/guidance/tables) and its [guidance on uncertainty](https://service-manual.ons.gov.uk/data-visualisation/guidance/showing-uncertainty-in-charts) informed how to display counts and limits. These are presentation references. None evaluated or endorsed this project.
