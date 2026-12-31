"""Self-contained HTML for the local dashboard. No external assets."""

import html

_STYLE = """
body { font-family: system-ui, sans-serif; margin: 2rem auto; max-width: 56rem;
       padding: 0 1rem; line-height: 1.5; color: #1a1a1a; background: #fdfdfd; }
a { color: #0b5394; }
table { border-collapse: collapse; width: 100%; }
th, td { border: 1px solid #ccc; padding: 0.4rem 0.6rem; text-align: left; }
.badge { font-weight: 600; }
.counterexample { color: #a50e0e; }
.proved { color: #137333; }
.error { color: #b06000; }
.skipped { color: #5f6368; }
code { background: #f1f3f4; padding: 0.1rem 0.3rem; border-radius: 0.25rem; }
nav { margin-bottom: 1rem; }
a.button { display: inline-block; padding: 0.4rem 0.9rem; border: 1px solid #0b5394;
           border-radius: 0.25rem; text-decoration: none; font-weight: 600; }
a.button:focus-visible { outline: 3px solid #0b5394; outline-offset: 2px; }
""".strip()


def esc(value: object) -> str:
    """Escape saved-result text before it reaches a dashboard page."""
    return html.escape(str(value), quote=True)


def badge(outcome: str) -> str:
    return f'<span class="badge {esc(outcome)}">{esc(outcome.upper())}</span>'


def page(title: str, body: str) -> str:
    """Wrap page content in a complete document with inline styling only."""
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{esc(title)} - Refutal dashboard</title>\n"
        f"<style>{_STYLE}</style>\n</head>\n<body>\n"
        '<nav aria-label="Dashboard"><a href="/">Refutal dashboard</a></nav>\n'
        f"{body}\n</body>\n</html>\n"
    )
