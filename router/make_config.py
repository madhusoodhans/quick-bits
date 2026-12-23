"""Writes the demo's vLLM-SR v0.5 config: python make_config.py config.yaml

The engine never names a model. It calls two entrypoints:
  quickbits/build   chat API      every LLM step. metadata.op_step says which step it is; for "write" and "change" D3 reads the request.
  quickbits/decide  Decision API  the engine's own D3 questions (rules, checks).

GLIMMER=standin sends Glimmer's steps to Qwen4 under Glimmer's name, so the demo also runs, and routes, with one model.
"""
import os
import sys

import yaml

LIVE = os.environ.get("GLIMMER", "live") != "standin"
LOGIC_AT = 0.06     # D3 p(needs real logic) at or above this goes to Glimmer. evals/router_eval.py: simple apps <= 0.025, complex >= 0.114 (32 prompts)


# Glimmer always thinks. The level is low for normal work and high for escalations.
GLIMMER_THINKING = {"type": "reasoning_effort", "parameter": "reasoning_effort", "levels": ["low", "medium", "high", "xhigh"], "default": "low"}


def model(name, mid, endpoint, size, reasoning):
    return {"name": name, "provider_model_id": mid, "param_size": size,
            "capabilities": ["chat", "code", "reasoning", "structured_output"], "context_window_size": 131072,
            "max_output_tokens": 32768, "reasoning": reasoning,
            "modalities": {"input": ["text"], "output": ["text"]},
            "backend_refs": [{"name": name, "endpoint": endpoint, "protocol": "http", "provider": "vllm", "weight": 100}]}


def step(name):
    return {"type": "metadata", "name": name}


def ref(m, hard=False):
    """hard: Qwen4 thinks (it answers at once otherwise), and Glimmer thinks at its high level instead of low."""
    if m == G and LIVE:
        return {"model": m, "use_reasoning": True, "reasoning_effort": "high" if hard else "low"}
    return {"model": m, "use_reasoning": hard}


def rules(op, *conds):
    return {"operator": op, "on_unknown": "no_match", "conditions": list(conds)}


Q, G = "qwen4", "glimmer"
STEPS = {"brief": "Turning the prompt into a short plan.", "design": "Deciding the layout and look.", "write": "Writing the whole app.", "change": "A change the user asked for.", "change_again": "The user says the last change is still not right.",
         "referee": "Deciding whether the app or the test is wrong.", "test": "Planning how to try the app out.", "fix_look": "Fixing text or style.", "fix_code": "Fixing behaviour, first try.",
         "fix_hard": "Fixing something after a failed try.", "recheck": "A short answer after the second opinion thought for too long."}
c = {
    "version": "v0.5",
    "listeners": [{"name": "http-8899", "address": "127.0.0.1", "port": 8899, "timeout": "600s",
                   "apis": {"chat_completions": {}, "systemone": {"models": ["quickbits/decide"], "schema": "vllm-sr/4.0"}}}],
    "providers": {
        "defaults": {"model": Q, "reasoning_min_output_tokens": 1024},
        "models": [
            model(Q, "qwen4-35b-a3b", "quickbits-qwen4:8000", "35B-A3B", {"family": "qwen3"}),
            model(G, "muse-glimmer-1.5-30b", "quickbits-glimmer:8000", "30B", GLIMMER_THINKING) if LIVE else
            model(G, "qwen4-35b-a3b", "quickbits-qwen4:8000", "30B", {"family": "qwen3"}),
            {"name": "vllm-sr/d3-lite-cpu", "description": "D3 decisions: d3-lite on the CPU, inside the router", "deployment": "d3-cpu", "api_format": "systemone"},
        ]},
    "global": {
        "router": {"headers": {"debug": "any"}},
        "model_catalog": {
            "deployments": {"d3-cpu": {"artifact": "vllm-sr/d3-lite", "revision": "a8d25a91ef75552803f7009d25b7bd435991abd9",
                                       "provider": "model_runtime", "device": "cpu"}},
            "system": {"decision_model": {"deployment": "d3-cpu"}}}},
    "recipes": [{
        "name": "quickbits-build",
        "description": "Small steps go to Qwen4. Apps and changes with real programming logic, and broken behaviour, go to Glimmer.",
        "strategy": "priority",
        "candidate_requirements": {"capabilities": "declared", "context": "known_limits"},
        "fallback": {"enabled": True, "max_attempts": 2, "per_attempt_timeout": "300s", "total_timeout": "420s", "retryable_status_codes": [502, 503, 504]},
        "signals": {
            "metadata": [{"name": k, "description": d, "key": "op_step", "predicate": {"equals": k}} for k, d in STEPS.items()],
            "systemone": [{
                "name": "logic", "description": "The request needs real programming logic.",
                "question": {"type": "noul", "instructions": "Does this web app need complex programming logic?",
                             "choices": [{"key": "false", "description": "No: a form, a list, a converter, a timer or a display with a few lines of logic"},
                                         {"key": "true", "description": "Yes: drag and drop, a game with rules, an algorithm, charts, or many linked pieces of state"}]},
                "predicate": {"gte": LOGIC_AT}}]},
        "decisions": [
            {"name": "second-opinion", "description": "A result was not what was expected: Glimmer thinks it through.", "priority": 320,
             "rules": rules("AND", step("referee")), "modelRefs": [ref(G, True), ref(Q, True)]},
            {"name": "not-settled", "description": "The user says the last change is still not right: Glimmer, thinking hard.", "priority": 315,
             "rules": rules("AND", step("change_again")), "modelRefs": [ref(G, True), ref(Q, True)]},
            {"name": "deep-repair", "description": "A fix already failed: Glimmer, thinking hard.", "priority": 310,
             "rules": rules("AND", step("fix_hard")), "modelRefs": [ref(G, True), ref(Q, True)]},
            {"name": "repair", "description": "Something in the app does not work: Glimmer.", "priority": 300,
             "rules": rules("OR", step("fix_code"), step("recheck")), "modelRefs": [ref(G), ref(Q)]},
            {"name": "complex-app", "description": "D3 says the app needs real logic: Glimmer.", "priority": 200,
             "rules": rules("AND", {"operator": "OR", "conditions": [step("write"), step("change")]}, {"type": "systemone", "name": "logic"}),
             "modelRefs": [ref(G), ref(Q)]},
            {"name": "quick", "description": "Plans, design, simple apps, text and style: Qwen4, thinking off.", "priority": 100,
             "rules": {"operator": "AND", "conditions": []}, "modelRefs": [ref(Q), ref(G)]},
        ]}, {
        "name": "quickbits-decide", "description": "Rules and checks: d3-lite.", "strategy": "priority",
        "decisions": [{"name": "decide", "description": "d3-lite answers.", "priority": 100, "rules": {"operator": "AND", "conditions": []},
                       "modelRefs": [{"model": "vllm-sr/d3-lite-cpu"}],
                       "algorithm": {"type": "escalate", "on_error": "fail", "budget": {"deadline": "30s", "max_calls": 1},
                                     "escalate": {"stages": [{"model": "vllm-sr/d3-lite-cpu"}]}}}]}],
    "entrypoints": [{"model_names": ["quickbits/build"], "recipe": "quickbits-build", "default": True},
                    {"api": "systemone", "model_names": ["quickbits/decide"], "recipe": "quickbits-decide"}],
}
yaml.safe_dump(c, open(sys.argv[1], "w"), sort_keys=False, width=200)
print("wrote", sys.argv[1], "| glimmer:", "live" if LIVE else "stand-in (Qwen4)")
