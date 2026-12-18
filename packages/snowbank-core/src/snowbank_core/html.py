"""HTML rendering for product reports and the local web console.

Reports embed third-party text (contract rules, paper passages, API fields), so raw HTML inside
the Markdown is escaped, never rendered. Data-status words (LIVE, CACHED, FIXTURE, UNAVAILABLE,
STALE, ...) become colour-coded badges so a reader can see provenance at a glance.
"""

from __future__ import annotations

import html as _html
import re
from typing import Any

import markdown
from markdown.extensions import Extension

_BADGES = {
    "LIVE": "live",
    "CACHED": "cached",
    "FIXTURE": "fixture",
    "SYNTHETIC": "synthetic",
    "UNAVAILABLE": "unavailable",
    "STALE": "stale",
    "FRESH": "fresh",
    "CONFLICT": "conflict",
    "PAPER": "paper",
    "TESTNET": "testnet",
    "VERIFIED": "fresh",
    "WITHHELD": "conflict",
    "REJECTED": "unavailable",
}
_BADGE_RE = re.compile(r"\b(" + "|".join(_BADGES) + r")\b")
_TEXT_NODE_RE = re.compile(r">([^<]+)<")

CSS = """
:root{--bg:#0b0f14;--panel:#111821;--ink:#d7e0ea;--muted:#8aa0b4;--line:#22303d;--acc:#f5a524;
--live:#16a34a;--cached:#2563eb;--fixture:#7c3aed;--synthetic:#a21caf;--unavail:#b91c1c;--stale:#d97706;}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:14px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
header{display:flex;gap:16px;align-items:baseline;padding:14px 24px;border-bottom:1px solid var(--line);
background:#0d131a;position:sticky;top:0}
header .brand{color:var(--acc);font-weight:700;letter-spacing:.08em}header .meta{color:var(--muted)}
main{max-width:1280px;margin:0 auto;padding:20px 24px 64px}
h1{font-size:20px;color:#fff;margin:8px 0 12px}h2{font-size:15px;color:var(--acc);margin:28px 0 8px;
text-transform:uppercase;letter-spacing:.06em;border-bottom:1px solid var(--line);padding-bottom:4px}
h3{font-size:14px;color:#fff;margin:18px 0 6px}a{color:#7cc4ff}
table{border-collapse:collapse;width:100%;margin:8px 0 14px;background:var(--panel)}
th,td{border:1px solid var(--line);padding:5px 8px;text-align:left;vertical-align:top}
th{background:#16202b;color:var(--muted);font-weight:600}tr:hover td{background:#16212c}
code{background:#16202b;padding:1px 4px;border-radius:3px}pre{background:var(--panel);padding:12px;
overflow:auto;border:1px solid var(--line)}blockquote{border-left:3px solid var(--acc);margin:8px 0;
padding:4px 12px;color:var(--muted);background:var(--panel)}
.badge{display:inline-block;padding:0 6px;border-radius:3px;font-size:11px;font-weight:700;color:#fff;
letter-spacing:.04em}.badge-live,.badge-fresh{background:var(--live)}.badge-cached{background:var(--cached)}
.badge-fixture{background:var(--fixture)}.badge-synthetic{background:var(--synthetic)}
.badge-unavailable,.badge-conflict{background:var(--unavail)}.badge-stale{background:var(--stale)}
.badge-paper,.badge-testnet{background:#334155}
"""


class _EscapeRawHtml(Extension):
    """Treat raw HTML in Markdown as text (escaped), never as markup."""

    def extendMarkdown(self, md: Any) -> None:
        md.preprocessors.deregister("html_block")
        md.inlinePatterns.deregister("html")


def _badge_text(segment: str) -> str:
    return _BADGE_RE.sub(lambda m: f'<span class="badge badge-{_BADGES[m.group(1)]}">{m.group(1)}</span>', segment)


_TABLE_ROW_RE = re.compile(r"^\s*\|.*\|\s*$")
_CELL_BADGE_RE = re.compile(
    r"<td>(live|cached|fixture|synthetic|unavailable|stale|fresh|conflict|agrees|non_comparable|paper|testnet)"
    r"( \([^<]*\))?</td>"
)
_CELL_CLASS = {"agrees": "fresh", "non_comparable": "cached"}


def _separate_tables(md_text: str) -> str:
    """Python-Markdown needs a blank line before a table; GitHub-style reports often omit it."""
    lines = md_text.splitlines()
    out: list[str] = []
    in_fence = False
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        starts_table = (
            not in_fence
            and _TABLE_ROW_RE.match(line)
            and i + 1 < len(lines)
            and re.match(r"^\s*\|?\s*:?-{3,}", lines[i + 1])
        )
        if starts_table and out and out[-1].strip() and not _TABLE_ROW_RE.match(out[-1]):
            out.append("")
        out.append(line)
    return "\n".join(out)


def markdown_to_html(md_text: str) -> str:
    md_text = _separate_tables(md_text)
    body = markdown.markdown(
        md_text,
        extensions=["tables", "fenced_code", "sane_lists", _EscapeRawHtml()],
        output_format="html",
    )
    # Badges only inside text nodes outside <code>/<pre> blocks.
    parts = re.split(r"(<pre>.*?</pre>|<code>.*?</code>)", body, flags=re.S)
    out = []
    for part in parts:
        if part.startswith(("<pre>", "<code>")):
            out.append(part)
        else:
            part = _TEXT_NODE_RE.sub(lambda m: ">" + _badge_text(m.group(1)) + "<", part)
            part = _CELL_BADGE_RE.sub(
                lambda m: (
                    f'<td><span class="badge badge-{_CELL_CLASS.get(m.group(1), m.group(1))}">'
                    f"{m.group(1).upper()}</span>{_html.escape(m.group(2) or '')}</td>"
                ),
                part,
            )
            out.append(part)
    return "".join(out)


def report_page(md_text: str, *, title: str, product: str, subtitle: str = "") -> str:
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>{_html.escape(title)}</title><style>{CSS}</style></head><body>"
        f"<header><span class='brand'>SNOWBANK · {_html.escape(product.upper())}</span>"
        f"<span class='meta'>{_html.escape(subtitle)}</span></header>"
        f"<main>{markdown_to_html(md_text)}</main></body></html>"
    )


def console_page(*, product: str, description: str, health: dict[str, Any], examples: list[str]) -> str:
    """Single-page local console: ask a question or paste a JSON request, see the HTML report."""
    options = "".join(f"<option value='{_html.escape(e)}'>{_html.escape(e)}</option>" for e in examples)
    facts = " · ".join(
        _html.escape(f"{k}: {health.get(k)}") for k in ("version", "data_mode", "inference_mode", "bedrock_model_id")
    )
    return f"""<!doctype html><html lang='en'><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>{_html.escape(product)} console</title>
<style>{CSS}
textarea{{width:100%;height:180px;background:var(--panel);color:var(--ink);border:1px solid var(--line);
padding:10px;font:inherit}}button,select{{background:var(--acc);color:#111;border:0;padding:8px 14px;
font:inherit;font-weight:700;cursor:pointer;margin-right:8px}}select{{background:var(--panel);color:var(--ink);
border:1px solid var(--line)}}iframe{{width:100%;height:78vh;border:1px solid var(--line);background:var(--bg);
margin-top:14px}}.row{{display:flex;gap:8px;align-items:center;margin:10px 0}}#status{{color:var(--muted)}}
</style></head><body><header><span class='brand'>SNOWBANK · {_html.escape(product.upper())}</span>
<span class='meta'>{facts}</span></header><main>
<p>{_html.escape(description)}</p>
<p class='meta'>Type a question, or paste a JSON request (<a href='/v1/schema/request'>request schema</a>,
<a href='/v1/schema/response'>response schema</a>, <a href='/docs'>API docs</a>). Execution is paper/testnet only.</p>
<div class='row'><select id='ex'><option value=''>load an example request…</option>{options}</select></div>
<textarea id='q' placeholder='Question or JSON request'></textarea>
<div class='row'><button id='run'>Run</button><span id='status'></span></div>
<iframe id='out' title='report'></iframe>
<script>
const q=document.getElementById('q'),st=document.getElementById('status'),out=document.getElementById('out');
document.getElementById('ex').onchange=async e=>{{if(!e.target.value)return;
 const r=await fetch('/v1/examples/'+encodeURIComponent(e.target.value));q.value=await r.text();}};
document.getElementById('run').onclick=async()=>{{
 const text=q.value.trim(); if(!text)return; st.textContent='running…'; const t0=performance.now();
 let r; if(text.startsWith('{{')){{r=await fetch('/v1/run?format=html',{{method:'POST',body:text}});}}
 else{{r=await fetch('/v1/ask?format=html',{{method:'POST',headers:{{'content-type':'application/json'}},
 body:JSON.stringify({{text}})}});}}
 const body=await r.text(); out.srcdoc=r.headers.get('content-type','').includes('html')?body:
 '<pre style="color:#d7e0ea;white-space:pre-wrap">'+body.replace(/[&<>]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;'}}[c]))+'</pre>';
 st.textContent=r.status+' · '+Math.round(performance.now()-t0)+' ms';}};
</script></main></body></html>"""
