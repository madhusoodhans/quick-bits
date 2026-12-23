# Engine API (http://127.0.0.1:8610)

The engine serves the built UI from `web/` at `/` and this API. One build runs at a time; others wait in a queue.

| Call | Body | Returns |
|---|---|---|
| GET /api/config | | `Config` |
| GET /api/session | | every build since the session began: `{since, builds, d3_questions, requests, savings}` |
| POST /api/session/new | | starts a new session; builds are kept |
| GET /api/builds | | `[{id, prompt, title, status, created, ms}]`, newest first |
| POST /api/builds | `{prompt, rules: [string]}` | `Build`, or 400 `{error}` |
| GET /api/builds/{id} | | `Build` |
| GET /api/builds/{id}/files?v=N | | `{"index.html": "...", "styles.css": "...", "app.js": "..."}` |
| GET /api/builds/{id}/events | | SSE, below |
| POST /api/builds/{id}/change | `{text}` | `Build`: runs a follow-up change on a finished build (409 while running) |
| POST /api/builds/{id}/rules | `{text}` | `Build`, or 400 `{error}` like /api/rules/check: adds a rule. On a finished build it is checked at once and fixed if broken |
| DELETE /api/builds/{id}/rules/{ruleId} | | `Build` |
| POST /api/builds/{id}/stop | | `Build` |
| POST /api/rules/check | `{text, have: [string]}` | `{text, how}`, or 400 `{error}` if it is not a rule, can't be checked on the page, or is a repeat. For rules of a session that has not started |
| GET /apps/{id}/{version}/ | | the generated app, for the preview iframe |

## SSE: /api/builds/{id}/events
Each message is `data: {json}` with a `type`:
- `build`: `{type, build: Build}` the full object, sent on connect and on every change (replace your state with it)
- `code`: `{type, file, text, reset}` text to append to that file in the live code view; `reset: true` clears it first
- `ping`: every 15 s, ignore

The stream stays open after a build ends, because changes and rules can start more work.

## Types
```ts
interface Config {
  limit_s: number;                       // 600
  cutoff: number;                        // D3 score at or above this sends new code to Glimmer (read from router/make_config.py)
  models: { key: "qwen4" | "glimmer" | "d3"; name: string; role: string; live: boolean; standin?: string }[];
  // glimmer.live === false: Qwen4 fills its role for now and `standin` holds the name of the model really answering
  examples: { prompt: string; level: "simple" | "medium" | "hard"; label: string }[];
  prices: Record<string, { in: number; out: number }>;   // USD per million tokens
}
type Status = "queued" | "running" | "done" | "issues" | "failed" | "stopped";
// done = every check passed. issues = finished, some checks still fail. failed = no working app.
interface Build {
  id: string; prompt: string; title: string | null; status: Status; error: string | null;
  queue_position: number | null;         // when queued: 1 = next
  created: number; started: number | null; ended: number | null;   // epoch seconds
  limit_s: number;
  brief: { name: string; summary: string; features: string[] } | null;
  design: { palette, shape, layout, focus, components, details, empty, colours } | null;   // decided by Qwen4 before any code
  steps: Step[];                         // oldest first; follow-up work keeps appending
  version: number;                       // 0 = nothing to preview yet; the iframe shows /apps/{id}/{version}/
  versions: { n: number; note: string }[];
  checks: Check[];
  rules: Rule[];
  totals: { ms: number; calls: number; tokens_in: number; tokens_out: number; d3_questions: number; cost_usd: number;
            by_model: { key: string; name: string; calls: number; tokens_in: number; tokens_out: number; ms: number; cost_usd: number }[] };
  requests: Req[];                       // every request to the router, oldest first; drives the flowchart and timeline
  savings: { usd; baseline_usd; cost_pct; ms; baseline_ms; time_pct };   // against Glimmer for everything. Cost: same tokens at list prices. Time is null until Glimmer itself has answered
}
interface Step {
  id: number; kind: "brief" | "design" | "write" | "check" | "fix" | "change" | "done";
  round: number;                         // 0 for the first build; +1 per follow-up change or added rule
  status: "running" | "done" | "failed" | "stopped";
  title: string;                         // "Writing the app"
  reason: string;                        // why it went where it went, one plain sentence
  started: number; ms: number | null;
  call: null | { model: "qwen4" | "glimmer"; name: string; standin: string | null; route: string;
                 tokens_in: number; tokens_out: number; ttft_ms: number | null; tok_s: number | null; cost_usd: number };
  notes?: { text: string; status?: string }[];   // features, failed checks, results
  skills?: string[];                              // design guides picked (brief) or used (design, write, change, fix_look). Texts: /api/config skills
  decisions: { question: string; answer: string; p: number; ms: number; at?: number;
    how?: { asked, read, kind, options: { name, p, text }[], zones: { to, name }[] } }[];   // what D3 was asked, what it read, how likely it found each answer, and the cut-offs.   // D3 answers used in this step
}
interface Req {
  id: number; step: number; round: number; at: number; ms: number | null;
  op: "brief" | "design" | "write" | "change" | "change_again" | "test" | "referee" | "recheck" | "fix_look" | "fix_code" | "fix_hard";
  status: "routing" | "answering" | "done" | "failed" | "stopped";   // routing -> answering the moment the router has decided
  route: string | null; model: "qwen4" | "glimmer" | null; name; standin: string | null;
  score: number | null;                  // D3's score from the router's own record. Only new code is routed by it
  thinking: boolean; route_ms: number | null; ttft_ms; tok_s; tokens_in; tokens_out; cached;   // cached: input tokens the server still had. Prefill = ttft_ms - route_ms
  cost_usd;
}
interface Check { id: string; group: "works" | "does"; text: string; status: "pending" | "pass" | "fail" | "unsure"; evidence: string; by: "code" | "d3"; fixed: boolean }
interface Rule  { id: string; text: string; status: "pending" | "pass" | "fail" | "unsure" | "cant_check"; evidence: string; by: "code" | "d3" | null; fixed: boolean }
// fixed: it failed earlier in this build and passes now
```

## iPhone view
`GET /apps/{id}/{n}/?device=iphone` serves the same app for the phone frame: `--safe-bottom` is 34 px, scroll bars are hidden, and the page tells the frame the colour behind the status bar
with `postMessage({screen: "<css colour>"})`. The frame gives the app 402 x 812 points (iPhone 17 Pro without the status bar), the same size the hidden browser tests with.
Check `w2` ("Fits the iPhone screen") is measured by code. The engine, not the model, writes `BASE` at the top of styles.css and the iPhone tags in index.html.
