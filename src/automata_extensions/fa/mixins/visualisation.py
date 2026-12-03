"""Visual output: DOT, SVG/PNG/PDF (Graphviz), TikZ, LaTeX and HTML animation (objectives 40–41)."""

from __future__ import annotations

import html
import json
import math
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

from automata_extensions.utils.naming import natural_key, state_name

_TEX_SPECIAL = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def _tex(text: str) -> str:
    return "".join(_TEX_SPECIAL.get(c, c) for c in text)


def _edge_label(symbol: str) -> str:
    return "ε" if symbol == "" else symbol


class VisualisationMixin:
    """Everything is built on :meth:`graph`; TikZ and the animation are pure Python."""

    __slots__ = ()

    def _grouped_edges(self) -> Dict[Tuple[Any, Any], List[str]]:
        groups: Dict[Tuple[Any, Any], List[str]] = defaultdict(list)
        for p, q, a in self.iter_transitions():
            groups[(p, q)].append(_edge_label(a))
        return {k: sorted(v, key=natural_key) for k, v in groups.items()}

    # ------------------------------------------------------------------- DOT
    def graph(self) -> Any:
        """``graphviz.Digraph`` of the automaton (no Graphviz binary needed to build it).

        Complexity
        ----------
        O(|Q| + |E|).
        """
        import graphviz

        states = self._sorted_states()
        ident = {q: f"s{i}" for i, q in enumerate(states)}
        g = graphviz.Digraph()
        g.attr(rankdir="LR")
        g.node("__start__", shape="point", style="invis")
        g.edge("__start__", ident[self.initial_state])
        for q in states:
            shape = "doublecircle" if q in self.final_states else "circle"
            g.node(ident[q], label=state_name(q), shape=shape)
        groups = self._grouped_edges()
        for p, q in sorted(groups, key=lambda e: (natural_key(e[0]), natural_key(e[1]))):
            g.edge(ident[p], ident[q], label=",".join(groups[(p, q)]))
        return g

    def dot(self) -> str:
        """DOT source of the diagram (pure text; Graphviz is only needed to render it).

        Complexity
        ----------
        O(|Q| + |E|).
        """
        return self.graph().source

    def _render(self, fmt: str, path: Optional[str]) -> bytes:
        data = self.graph().pipe(format=fmt)
        if path is not None:
            with open(path, "wb") as handle:
                handle.write(data)
        return data

    def svg(self, path: Optional[str] = None) -> str:
        """SVG text of the diagram (needs the ``dot`` binary); optionally written to ``path``.

        Complexity
        ----------
        O(|Q| + |E|) to build the graph, plus the Graphviz layout.
        """
        return self._render("svg", path).decode("utf-8")

    def png(self, path: Optional[str] = None) -> bytes:
        """PNG bytes of the diagram (needs the ``dot`` binary); optionally written to ``path``.

        Complexity
        ----------
        O(|Q| + |E|) to build the graph, plus the Graphviz layout.
        """
        return self._render("png", path)

    def pdf(self, path: Optional[str] = None) -> bytes:
        """PDF bytes of the diagram (needs the ``dot`` binary); optionally written to ``path``.

        Complexity
        ----------
        O(|Q| + |E|) to build the graph, plus the Graphviz layout.
        """
        return self._render("pdf", path)

    def export_image(self, path: str) -> Any:
        """Draw the diagram to ``<path>.png`` with pygraphviz and return it as a PIL image."""
        import PIL.Image

        self.show_diagram().draw(f"{path}.png")
        return PIL.Image.open(f"{path}.png")

    # ------------------------------------------------------------------ TikZ
    def tikz(self) -> str:
        """``tikzpicture`` code laid out on a circle (pure Python, no Graphviz).

        Needs ``\\usetikzlibrary{automata,positioning,arrows.meta}``.

        Complexity
        ----------
        O(|Q| + |E|).
        """
        states = self._sorted_states()
        n = len(states)
        radius = max(2.0, 0.8 * n)
        ident = {q: f"s{i}" for i, q in enumerate(states)}
        lines = ["\\begin{tikzpicture}[->,>=Stealth,auto,node distance=2.5cm,semithick]"]
        for i, q in enumerate(states):
            angle = math.pi / 2 - 2 * math.pi * i / max(n, 1)
            x, y = (0.0, 0.0) if n == 1 else (radius * math.cos(angle), radius * math.sin(angle))
            options = ["state"]
            if q == self.initial_state:
                options.append("initial")
            if q in self.final_states:
                options.append("accepting")
            lines.append(
                f"  \\node[{', '.join(options)}] ({ident[q]}) at ({x:.2f},{y:.2f}) {{{_tex(state_name(q))}}};"
            )
        groups = self._grouped_edges()
        lines.append("  \\path")
        for p, q in sorted(groups, key=lambda e: (natural_key(e[0]), natural_key(e[1]))):
            label = _tex(",".join(groups[(p, q)])).replace("ε", r"$\varepsilon$")
            if p == q:
                style = "loop above"
            elif (q, p) in groups:
                style = "bend left"
            else:
                style = ""
            options = f"[{style}]" if style else ""
            lines.append(f"    ({ident[p]}) edge{options} node {{{label}}} ({ident[q]})")
        lines.append("  ;")
        lines.append("\\end{tikzpicture}")
        return "\n".join(lines)

    def latex(self) -> str:
        """Standalone LaTeX document drawing the automaton with TikZ.

        Complexity
        ----------
        O(|Q| + |E|).
        """
        return (
            "\\documentclass[tikz,border=5pt]{standalone}\n"
            "\\usetikzlibrary{automata,positioning,arrows.meta}\n"
            "\\begin{document}\n" + self.tikz() + "\n\\end{document}\n"
        )

    # -------------------------------------------------------------- animation
    def animate(self, word: str, path: Optional[str] = None) -> str:
        """Self-contained interactive HTML page replaying the run on ``word``.

        The automaton is drawn as inline SVG (circular layout, no external tool);
        buttons step through the reading and highlight the active states (a *set* of
        states for an NFA). Returns the HTML and writes it to ``path`` if given.

        Complexity
        ----------
        O(|w|·|E| + |Q|²) to build the page.
        """
        base = self._plain()
        configs = self._active_configurations(word)
        states = base._sorted_states()
        ident = {q: f"s{i}" for i, q in enumerate(states)}
        n = len(states)
        r = 22.0
        big = max(110.0, 42.0 * n)
        cx = cy = big + 90
        pos = {}
        for i, q in enumerate(states):
            angle = -math.pi / 2 + 2 * math.pi * i / max(n, 1)
            pos[q] = (
                (cx, cy) if n == 1 else (cx + big * math.cos(angle), cy + big * math.sin(angle))
            )

        def outward(q: Any) -> Tuple[float, float]:
            dx, dy = pos[q][0] - cx, pos[q][1] - cy
            norm = math.hypot(dx, dy)
            return (0.0, -1.0) if norm < 1e-9 else (dx / norm, dy / norm)

        groups = {}
        for p, q, a in base.iter_transitions():
            groups.setdefault((p, q), []).append(_edge_label(a))
        svg: List[str] = []
        for (p, q), labels in groups.items():
            label = html.escape(",".join(sorted(labels, key=natural_key)))
            (x1, y1), (x2, y2) = pos[p], pos[q]
            if p == q:
                ox, oy = outward(p)
                px, py = -oy, ox
                s = (x1 + ox * r + px * 8, y1 + oy * r + py * 8)
                e = (x1 + ox * r - px * 8, y1 + oy * r - py * 8)
                c1 = (x1 + ox * (r + 42) + px * 26, y1 + oy * (r + 42) + py * 26)
                c2 = (x1 + ox * (r + 42) - px * 26, y1 + oy * (r + 42) - py * 26)
                path_d = f"M{s[0]:.1f},{s[1]:.1f} C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {e[0]:.1f},{e[1]:.1f}"
                lx, ly = x1 + ox * (r + 46), y1 + oy * (r + 46)
            else:
                dx, dy = x2 - x1, y2 - y1
                d = math.hypot(dx, dy)
                ux, uy = dx / d, dy / d
                px, py = -uy, ux
                curved = (q, p) in groups
                bend = 28.0 if curved else 0.0
                s = (x1 + ux * r + px * bend * 0.35, y1 + uy * r + py * bend * 0.35)
                e = (x2 - ux * r + px * bend * 0.35, y2 - uy * r + py * bend * 0.35)
                mx, my = (x1 + x2) / 2 + px * bend, (y1 + y2) / 2 + py * bend
                if curved:
                    path_d = f"M{s[0]:.1f},{s[1]:.1f} Q{mx:.1f},{my:.1f} {e[0]:.1f},{e[1]:.1f}"
                else:  # a plain segment (a degenerate quadratic confuses some renderers)
                    path_d = f"M{s[0]:.1f},{s[1]:.1f} L{e[0]:.1f},{e[1]:.1f}"
                lx, ly = (s[0] + 2 * mx + e[0]) / 4 + px * 11, (s[1] + 2 * my + e[1]) / 4 + py * 11
            svg.append(f'<path d="{path_d}" class="edge" marker-end="url(#arrow)"/>')
            svg.append(f'<text x="{lx:.1f}" y="{ly:.1f}" class="elabel">{label}</text>')
        for q in states:
            x, y = pos[q]
            svg.append(f'<circle id="{ident[q]}" cx="{x:.1f}" cy="{y:.1f}" r="{r}" class="state"/>')
            if q in base.final_states:
                svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r - 4}" class="inner"/>')
            svg.append(
                f'<text x="{x:.1f}" y="{y + 4:.1f}" class="slabel">{html.escape(state_name(q))}</text>'
            )
        # the "start" arrow comes in at 60° from the outward direction, away from a possible loop
        ox, oy = outward(base.initial_state)
        angle = math.radians(-60)
        ix = ox * math.cos(angle) - oy * math.sin(angle)
        iy = ox * math.sin(angle) + oy * math.cos(angle)
        x0, y0 = pos[base.initial_state]
        svg.append(
            f'<line x1="{x0 + ix * (r + 36):.1f}" y1="{y0 + iy * (r + 36):.1f}" '
            f'x2="{x0 + ix * r:.1f}" y2="{y0 + iy * r:.1f}" class="edge" marker-end="url(#arrow)"/>'
        )
        size = 2 * (big + 90)
        data = json.dumps(
            {
                "word": word,
                "accepted": bool(configs[-1] & base.final_states),
                "steps": [[ident[q] for q in sorted(c, key=natural_key)] for c in configs],
                "ids": list(ident.values()),
            }
        )
        page = (
            _ANIMATION_TEMPLATE.replace("__SVG__", "\n".join(svg))
            .replace("__SIZE__", f"{size:.0f}")
            .replace("__DATA__", data)
        )
        if path is not None:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(page)
        return page


_ANIMATION_TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Automaton animation</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{--bg:#fff;--fg:#1a1a1a;--line:#555;--hi:#f5b301;--ok:#2e9e4f;--ko:#d6453d}
@media (prefers-color-scheme: dark){:root{--bg:#1c1c1c;--fg:#eee;--line:#aaa;--hi:#e0a100;--ok:#4cc16f;--ko:#ff6b61}}
body{font-family:system-ui,sans-serif;background:var(--bg);color:var(--fg);margin:0;padding:12px;text-align:center}
svg{max-width:100%;height:auto}
.state{fill:var(--bg);stroke:var(--fg);stroke-width:2}.inner{fill:none;stroke:var(--fg);stroke-width:1.5}
.state.active{fill:var(--hi)}.edge{fill:none;stroke:var(--line);stroke-width:1.5}
.slabel,.elabel{fill:var(--fg);font-size:13px;text-anchor:middle}.elabel{font-size:12px}
#word span{display:inline-block;min-width:1.1em;padding:2px 4px;border-bottom:2px solid transparent;font:20px monospace}
#word span.done{border-color:var(--ok)}#word span.cur{background:var(--hi);color:#000}
button{font-size:15px;margin:4px;padding:6px 14px;cursor:pointer}
#status{font-weight:bold;min-height:1.4em}
</style></head><body>
<div id="word"></div><div id="status"></div>
<svg viewBox="0 0 __SIZE__ __SIZE__" role="img" aria-label="automaton diagram">
<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
<path d="M0,0 L10,5 L0,10 z" fill="currentColor" style="color:var(--line)"/></marker></defs>
__SVG__
</svg>
<div><button id="reset">⏮ Reset</button><button id="prev">◀ Prev</button><button id="play">▶ Play</button><button id="next">Next ▶</button></div>
<script>
const D=__DATA__;let k=0,timer=null;
const wordEl=document.getElementById('word'),status=document.getElementById('status');
D.word.split('').forEach((c,i)=>{const s=document.createElement('span');s.textContent=c;wordEl.appendChild(s)});
if(!D.word){wordEl.textContent='ε (empty word)'}
function render(){
  D.ids.forEach(id=>document.getElementById(id).classList.remove('active'));
  D.steps[k].forEach(id=>document.getElementById(id).classList.add('active'));
  [...wordEl.children].forEach((s,i)=>{s.className=i<k?'done':(i===k?'cur':'')});
  if(k===D.steps.length-1){status.textContent=D.accepted?'accepted ✓':'rejected ✗';status.style.color=D.accepted?'var(--ok)':'var(--ko)'}
  else{status.textContent='step '+k+' / '+(D.steps.length-1);status.style.color=''}
}
function stop(){if(timer){clearInterval(timer);timer=null;document.getElementById('play').textContent='▶ Play'}}
document.getElementById('next').onclick=()=>{stop();if(k<D.steps.length-1){k++;render()}};
document.getElementById('prev').onclick=()=>{stop();if(k>0){k--;render()}};
document.getElementById('reset').onclick=()=>{stop();k=0;render()};
document.getElementById('play').onclick=()=>{if(timer){stop();return}
  document.getElementById('play').textContent='⏸ Pause';if(k===D.steps.length-1)k=0;render();
  timer=setInterval(()=>{if(k<D.steps.length-1){k++;render()}else stop()},900)};
render();
</script></body></html>
"""
