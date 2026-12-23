import type { ReactNode } from "react";
import { AppWindow, ArrowLeftRight, CalendarCheck, ChartColumn, ChefHat, ChevronRight, CircleDot, Grid2x2, Grid3x3, Hash, HandCoins, HeartPulse, Lightbulb, ListTodo, LoaderCircle, Percent, Plus, SquareKanban, Timer, type LucideIcon } from "lucide-react";
import { Button } from "../components/arc/button/button";
import { Tooltip } from "../components/arc/tooltip/tooltip";
import { dur } from "../format";
import type { BuildRow, Config, Status } from "../types";

const ICONS: Record<string, LucideIcon> = { Tip: Percent, Timer, Converter: ArrowLeftRight, Quiz: Lightbulb, Expenses: HandCoins, Habits: CalendarCheck, Kanban: SquareKanban, Memory: Grid2x2, Sudoku: Grid3x3, Tasks: ListTodo, BMI: HeartPulse, Recipe: ChefHat, Budget: ChartColumn, "Tic tac toe": Hash, "Connect four": CircleDot };
const LEVELS = [["simple", "Easy"], ["medium", "Medium"], ["hard", "Hard"]] as const;
export const STATUS_WORD: Record<Status, string> = { queued: "Queued", running: "Building", done: "Done", issues: "Has issues", failed: "Failed", stopped: "Stopped" };
export type Folds = Record<string, boolean>;

function Fold({ id, name, n, folds, setFolds, children }: { id: string; name: string; n: number; folds: Folds; setFolds: (f: Folds) => void; children: ReactNode }) {
  const open = folds[id] ?? false;
  return (
    <section className="fold">
      <h3><button type="button" className="foldhead" aria-expanded={open} aria-controls={`fold-${id}`} onClick={() => setFolds({ ...folds, [id]: !open })}>
        <ChevronRight size={14} className="chev" aria-hidden="true" />{name}<span className="num">{n}</span></button></h3>
      <ul id={`fold-${id}`} hidden={!open}>{children}</ul>
    </section>
  );
}

export function Sessions({ config, builds, current, prompt, folds, setFolds, onNew, onExample, onPick }: {
  config: Config | null; builds: BuildRow[]; current: string | null; prompt: string; folds: Folds; setFolds: (f: Folds) => void;
  onNew: () => void; onExample: (p: string) => void; onPick: (id: string) => void;
}) {
  return (
    <aside className="pane card sessions" aria-label="Sessions">
      <header className="cardhead"><h2>Sessions</h2></header>
      <div className="newbox"><Button type="button" size="sm" className="wide" onClick={onNew}><Plus size={14} aria-hidden="true" />New session</Button></div>
      <div className="foldlist scroll">
        {LEVELS.map(([level, name]) => { const list = config?.examples.filter(e => e.level === level) ?? []; return (
          <Fold key={level} id={level} name={name} n={list.length} folds={folds} setFolds={setFolds}>
            {list.map(e => { const I = ICONS[e.label] ?? AppWindow; return (
              <li key={e.prompt}><Tooltip side="right" content={e.prompt}><button type="button" className="row" aria-label={e.prompt} aria-pressed={!current && prompt === e.prompt} onClick={() => onExample(e.prompt)}><I size={15} aria-hidden="true" /><span className="pt">{e.label}</span></button></Tooltip></li>); })}
          </Fold>); })}
        <Fold id="recent" name="Recent" n={builds.length} folds={folds} setFolds={setFolds}>
          {builds.map(b => (
            <li key={b.id}><button type="button" className="row" aria-current={b.id === current} onClick={() => onPick(b.id)} title={b.prompt}>
              {b.status === "running" ? <LoaderCircle size={13} className="spin" aria-label="Building" /> : <i className={`sdot ${b.status}`} role="img" aria-label={STATUS_WORD[b.status]} />}<span className="pt">{b.title || b.prompt}</span><span className="pm num">{b.ms ? dur(b.ms) : ""}</span>
            </button></li>))}
        </Fold>
      </div>
    </aside>
  );
}
