"""Reads files and edit blocks out of a model's answer."""
import re

NAMES = ("index.html", "styles.css", "app.js")
MARK = re.compile(r"^\s*(?:#+\s*)?={3,}\s*(index\.html|styles\.css|app\.js|end)\s*={3,}\s*$", re.M)


def parts(text):
    m = list(MARK.finditer(text))
    return [(x.group(1), text[x.end():(m[i + 1].start() if i + 1 < len(m) else len(text))].strip("\n")) for i, x in enumerate(m) if x.group(1) != "end"]      # text after the end line is chat, not code


def unfence(t):
    return re.sub(r"^[ \t]*```[a-z]*[ \t]*$\n?", "", t, flags=re.M).strip("\n") + "\n"      # a line with only a code fence is never code


def parse_files(text):
    return {n: unfence(b) for n, b in parts(text) if b.strip()}


BLOCK = re.compile(r"<{5,}\s*SEARCH\s*\n(.*?)\n?={5,}\s*\n(.*?)\n?>{5,}\s*REPLACE", re.S)


def apply_edits(files, text):
    """Returns (new files, applied, missed)."""
    out, ok, bad = dict(files), 0, 0
    for name, body in parts(text):
        for a, b in BLOCK.findall(body):
            cur = out.get(name, "")
            if a.strip() and cur.count(a) == 1:
                out[name] = cur.replace(a, b)
                ok += 1
                continue
            loose = r"\n".join(r"[ \t]*" + re.escape(l.strip()) + r"[ \t]*" for l in a.strip("\n").split("\n"))   # same lines, other indentation
            hits = list(re.finditer(loose, cur)) if a.strip() else []
            if len(hits) == 1:
                out[name] = cur[:hits[0].start()] + b + cur[hits[0].end():]
                ok += 1
            else:
                bad += 1
    return out, ok, bad


def show(files):
    return "\n".join(f"=== {n} ===\n{files.get(n, '')}" for n in NAMES) + "\n=== end ==="


class Live:
    """Turns the streamed answer into (file, text, reset) pieces for the code view."""
    def __init__(self, emit):
        self.emit, self.buf, self.file = emit, "", None

    def __call__(self, t):
        self.buf += t
        while "\n" in self.buf:
            line, self.buf = self.buf.split("\n", 1)
            m = MARK.match(line)
            if m:
                self.file = m.group(1) if m.group(1) != "end" else None
                if self.file:
                    self.emit(self.file, "", True)
            elif self.file and not line.startswith("```"):
                self.emit(self.file, line + "\n", False)

    def end(self):
        if self.file and self.buf and not self.buf.startswith(("```", "===")):
            self.emit(self.file, self.buf, False)
        self.buf = ""
