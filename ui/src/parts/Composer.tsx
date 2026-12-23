import type { FormEvent, KeyboardEvent, ReactNode } from "react";
import { Rocket } from "lucide-react";
import { Button } from "../components/arc/button/button";
import { Textarea } from "../components/arc/textarea/textarea";

/** A session that has not started: one prompt and its rules. */
export function Composer({ prompt, setPrompt, ready, sending, error, onBuild, rules }: { prompt: string; setPrompt: (p: string) => void; ready: boolean; sending: boolean; error: string; onBuild: () => void; rules: ReactNode }) {
  const submit = (e: FormEvent) => { e.preventDefault(); if (prompt.trim() && ready && !sending) onBuild(); };
  const key = (e: KeyboardEvent<HTMLTextAreaElement>) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit(e); } };
  return (
    <section className="card hero composer" aria-label="New session">
      <div className="composebox">
        <p className="display">What should we build?</p>
        <form onSubmit={submit}>
          <Textarea label="Describe your app" rows={3} maxLength={500} value={prompt} placeholder="A tip calculator that splits the bill" onChange={e => setPrompt(e.target.value)} onKeyDown={key} />
          <Button type="submit" loading={sending} disabled={!prompt.trim() || !ready}><Rocket size={15} aria-hidden="true" />Build</Button>
        </form>
        {error && <p className="err" role="alert">{error}</p>}
        {rules}
      </div>
    </section>
  );
}
