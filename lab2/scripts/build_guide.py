"""Rebuild the offline guide: pip install -r lab2/requirements-docs.txt."""

import os
from pathlib import Path

import markdown

LAB = Path(__file__).resolve().parents[1]
STYLE = """
body{font:17px/1.65 system-ui,sans-serif;color:#162334;background:#f3f5f8;margin:0}
main{max-width:1000px;margin:24px auto;background:white;padding:36px;border-radius:12px}
h1,h2,h3{line-height:1.25;scroll-margin-top:20px}h2{margin-top:2.2em}
a{color:#155ac5}pre{background:#142334;color:#eef5ff;padding:18px;overflow:auto;border-radius:8px}
code{font:14px/1.6 ui-monospace,monospace}p code,li code{background:#edf1f6;padding:2px 4px}
table{border-collapse:collapse;width:100%;font-size:15px;display:block;overflow:auto}
th,td{padding:10px 14px;border:1px solid #d7dfeb;text-align:left;vertical-align:top}
th{background:#edf3fb}blockquote{border-left:4px solid #4481d2;margin-left:0;padding-left:18px}
.toc{background:#f1f5fb;padding:18px 24px;border-radius:8px}
@media(max-width:700px){main{margin:0;padding:20px}body{font-size:16px}}
@media print{body{background:white}main{margin:0;padding:0}
pre{white-space:pre-wrap}a{color:inherit}}
"""
for source in [LAB / "README.md", *sorted((LAB / "docs").glob("*.md"))]:
    title = source.read_text().splitlines()[0].removeprefix("# ")
    body = markdown.markdown(
        "[TOC]\n\n" + source.read_text(), extensions=["tables", "fenced_code", "toc"]
    )
    # Only manual pages are mirrored to HTML; application documentation stays Markdown.
    for target in [LAB / "README.md", *sorted((LAB / "docs").glob("*.md"))]:
        relative = Path(os.path.relpath(target, source.parent)).as_posix()
        body = body.replace(f'href="{relative}"', f'href="{relative[:-3]}.html"')
    home = "README.html" if source.parent == LAB else "../README.html"
    source.with_suffix(".html").write_text(
        '<!doctype html><html lang="ru"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{title}</title><style>{STYLE}</style><main>"
        f'<nav><a href="{home}">Инструкция лабораторной работы 2</a></nav>'
        f"{body}</main></html>"
    )
    print(source.with_suffix(".html").relative_to(LAB.parent))
