"""Rebuild each standalone tool and the offline switcher from checked-in data."""
from pathlib import Path
import html
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
TOOLS = {
    "forecast-duel": ["build.py"],
    "vintage-gap": ["vintage.py", "--build"],
    "intent-atlas": ["atlas.py", "build"]
}
PAGE = """<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Forecasting tools</title>
<style>
*{box-sizing:border-box}body{margin:0;height:100vh;height:100dvh;display:flex;flex-direction:column}
nav{background:#111627;display:flex;gap:12px;justify-content:center}
a{color:#cbd1dc;padding:13px 14px;font:600 14px -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;text-decoration:none}
a[aria-current]{background:#2c344c;color:white;box-shadow:inset 0 -3px #c6d7fe}
a:focus-visible{outline:2px solid #b5d6fa;outline-offset:-3px}
a:hover{color:white}
iframe{display:block;border:0;flex:1;width:100%;min-height:0}
[hidden]{display:none}
@media(max-width:550px){nav{gap:0;justify-content:space-evenly}a{font-size:12px;padding:14px 4px}}
</style></head><body>
<nav aria-label="Choose an app">{{NAV}}</nav>
{{FRAMES}}
<script>
function show(){
  const links=[...document.querySelectorAll("a")];
  const selected=links.find(link=>link.hash===location.hash) || links[0];
  for(const link of links){
    const frame=document.getElementById("tool-"+link.hash.slice(1));
    frame.hidden=link!==selected;
    if(link===selected)link.setAttribute("aria-current","page");
    else link.removeAttribute("aria-current");
  }
  document.title=selected.textContent+" | Forecasting tools";
}
window.addEventListener("hashchange",show);
show();
</script></body></html>"""


def main():
    links, frames = [], []
    for slug, command in TOOLS.items():
        folder = ROOT / slug
        subprocess.run([sys.executable, *command], cwd=folder, check=True)
        name = slug.replace("-", " ").title()
        links.append(f'<a href="#{slug}">{name}</a>')
        src = html.escape((folder / "index.html").read_text(encoding="utf-8"), quote=True)
        frames.append(f'<iframe hidden title="{name}" id="tool-{slug}" srcdoc="{src}"></iframe>')
    out = PAGE.replace("{{NAV}}", "".join(links)).replace("{{FRAMES}}", "\n".join(frames))
    (ROOT / "index.html").write_bytes(out.encode("utf-8"))


if __name__ == "__main__":
    main()
