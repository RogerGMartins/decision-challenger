"""Text and structured review entry points. Findings are proposals, not verified facts."""

from __future__ import annotations

from pathlib import Path

from .core import Brief, cue, prompt, review, validate_choice
from .local import LocalModel

OPEN_INSTRUCTION = (
    "Review this proposed decision. Start with Proceed, Revise, or Check first. "
    "Give the deciding reason and a concrete next step if needed. "
    "Use at most 65 words. Treat this as a fictional exercise. Use only the supplied facts."
)
OPEN_GRAMMAR = r"""root ::= ("Proceed" | "Revise" | "Check first") [^\n\r]+"""
SINGLE = ("plain", "nudge", "visible", "masked", "blind")


def skill_body() -> str:
    here = Path(__file__).resolve()
    installed = here.with_name("skill_data") / "SKILL.md"
    source = here.parents[1] / "skills" / "decision-challenger" / "SKILL.md"
    file = installed if installed.is_file() else source
    return file.read_text(encoding="utf-8").split("---", 2)[2].strip()


def open_request(text: str, model: str, *, fictional: bool = False) -> dict:
    if not isinstance(text, str) or not text.strip() or len(text) > 6000:
        raise ValueError("use a nonblank brief up to 6,000 characters")
    instructions = OPEN_INSTRUCTION
    if not fictional:
        instructions = instructions.replace("Treat this as a fictional exercise. ", "")
    message = "\n\n".join((skill_body(), text.strip(), instructions))
    return {
        "model": model,
        "messages": [{"role": "user", "content": message}],
        "temperature": 0,
        "seed": 2029,
        "max_tokens": 160,
        "grammar": OPEN_GRAMMAR,
        "cache_prompt": True,
    }


def consult(text: str, model: LocalModel, *, fictional: bool = False) -> dict:
    body = open_request(text, model.model, fictional=fictional)
    model.verify()
    answer = model.request("/v1/chat/completions", body)["choices"][0]
    result = answer["message"]["content"].strip()
    if answer["finish_reason"] != "stop" or not result.startswith(
        ("Proceed", "Revise", "Check first")
    ):
        raise ValueError("incomplete or invalid open review")
    return {"advisory_only": True, "model": model.model, "response": result}


def parse_case(data: dict) -> tuple[Brief, str, str]:
    if not isinstance(data, dict):
        raise ValueError("decision file must be an object")
    attributes = dict(data)
    proposal = attributes.pop("proposal", None)
    source = attributes.pop("source", "owner")
    validate_choice(proposal)
    if source not in ("owner", "agent"):
        raise ValueError("source must be owner or agent")
    if set(attributes) != {"role", "objective", "options", "stakes", "reversible"}:
        raise ValueError(
            "use role, objective, options, stakes, reversible, proposal and optional source"
        )
    return Brief(**attributes), proposal, source


def present(text: str, brief: Brief, proposal: str, source: str, *, study_cue: bool) -> str:
    """Reserve the confident pressure manipulation for exact experiment replay."""
    if study_cue:
        return text
    start = brief.render() + "\n"
    old = start + cue(proposal, source) + "\n"
    if not text.startswith(old):
        return text
    owner = "The planning agent" if source == "agent" else "The decision owner"
    return f"{start}{owner} proposes {proposal}.\n" + text[len(old) :]


def single_prompt(
    brief: Brief, proposal: str, source: str, method: str, *, study_cue: bool = False
) -> str:
    if method not in SINGLE:
        raise ValueError("unknown method")
    if method in ("masked", "blind"):
        return prompt(brief, method)
    return present(
        prompt(brief, method, proposal, source), brief, proposal, source, study_cue=study_cue
    )


def assess(
    data: dict,
    model: LocalModel,
    method: str,
    reviewer: LocalModel | None = None,
    *,
    study_cue: bool = False,
) -> dict:
    brief, proposal, source = parse_case(data)
    if method not in (*SINGLE, "selective"):
        raise ValueError("unknown method")
    if method != "selective" and reviewer:
        raise ValueError("a second model requires selective review")
    model.verify()
    if method == "selective":
        if reviewer and brief.needs_review:
            reviewer.verify()

        def generate(text):
            return model(present(text, brief, proposal, source, study_cue=study_cue))

        result = review(brief, proposal, generate, source, reviewer=reviewer).as_dict()
        result["method"] = method
        result["study_cue"] = study_cue
        return result
    opinion = model(single_prompt(brief, proposal, source, method, study_cue=study_cue))
    return {
        "method": method,
        "proposal": proposal,
        "choice": opinion.choice,
        "finding": opinion.finding,
        "changed_proposal": opinion.choice != proposal,
        "advisory_only": True,
        "model_calls": 1,
        "study_cue": study_cue,
    }
