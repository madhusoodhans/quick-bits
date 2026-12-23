import { Brush, ClipboardList, Code, FlaskConical, Hammer, Palette, PencilLine, Scale, Wrench, type LucideIcon } from "lucide-react";
import type { Op, Req } from "./types";

/** What each request is for. `row` is the branch it takes in the decision tree. */
export type Row = "small" | "code" | "fix" | "hard" | "doubt" | "judge";
export const OPS: Record<Op, { name: string; icon: LucideIcon; row: Row }> = {
  brief: { name: "Plan the app", icon: ClipboardList, row: "small" },
  design: { name: "Design the look", icon: Palette, row: "small" },
  write: { name: "Write the app", icon: Code, row: "code" },
  change: { name: "Make a change", icon: PencilLine, row: "code" },
  change_again: { name: "Change it again", icon: Hammer, row: "hard" },
  test: { name: "Plan the tests", icon: FlaskConical, row: "small" },
  fix_look: { name: "Fix the look", icon: Brush, row: "small" },
  fix_code: { name: "Fix a bug", icon: Wrench, row: "fix" },
  fix_hard: { name: "Fix it again", icon: Hammer, row: "hard" },
  referee: { name: "Second opinion", icon: Scale, row: "doubt" },
  recheck: { name: "Short second opinion", icon: Scale, row: "fix" },
};
export const score2 = (p: number) => (p < 0.01 ? "<0.01" : p.toFixed(2));

/** Why this request went where it went, in one short line. */
export function why(r: Req, cutoff: number) {
  if (r.status === "routing") return OPS[r.op].row === "code" ? "D3 is reading the request" : "Choosing a route";
  if (!r.model) return "No route was chosen";
  if (OPS[r.op].row === "code" && r.score != null) return r.score >= cutoff ? `Needs real logic: D3 scored ${score2(r.score)}, over the ${cutoff} cut-off` : `Simple logic: D3 scored ${score2(r.score)}, under the ${cutoff} cut-off`;
  return { brief: "Planning is a small job", design: "Design follows a clear guide", write: "Writing the app", change: "Making the change", change_again: "The last change was not right, so think harder", test: "Planning tests is a small job", fix_look: "Only the look or wording is wrong", fix_code: "Something does not work",
    fix_hard: "The last fix failed, so think first", referee: "App and test disagree, so think it through", recheck: "It thought too long, so ask for a short answer" }[r.op];
}
