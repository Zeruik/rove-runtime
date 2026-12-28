#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise the bundled viewer in a trusted local Chromium/Edge executable."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", type=Path, required=True)
    parser.add_argument("--width", type=int, choices=(320,390,768,1440))
    args = parser.parse_args()
    browser = args.browser.resolve(strict=True)
    (ROOT/"build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"build",prefix="ui-check-") as tmp:
        local = Path(tmp)
        text = (ROOT/"site/index.html").read_text(encoding="utf-8")
        for key in ("sample.js","app.js","results.js","style.css"):
            text = text.replace('"'+key+'"','"../../site/'+key+'"')
        text = text.replace("../brand/", "../../brand/")
        text = text.replace("</head>",'<script src="../../tests/viewer.js" defer></script></head>')
        page = local/"test.html"
        page.write_text(text,encoding="utf-8")
        widths = (args.width,) if args.width else (1440,768,390,320)
        harness = local/"harness.html"
        shell = """<!doctype html><style>*{margin:0;border:0}iframe{position:absolute;left:0;top:0;height:950px}</style><body>
        <script>window.addEventListener("message",event=>{
          const target=document.getElementById("v"+event.data.width);
          if(target && target.contentWindow === event.source)
            target.dataset.result=event.data.result;
        });</script>"""
        harness.write_text(shell+"".join(
            f'<iframe id="v{w}" width="{w}" src="test.html?{w}"></iframe>' for w in widths),
            encoding="utf-8")
        command = [browser,"--headless=new","--no-first-run","--disable-extensions",
                   "--disable-background-networking","--disable-sync","--disable-gpu",
                   "--no-default-browser-check","--disable-component-update",
                   "--disable-default-apps","--host-resolver-rules=MAP * ~NOTFOUND",
                   "--user-data-dir="+str(local/"profile"),"--window-size=1440,1000",
                   "--force-device-scale-factor=1","--virtual-time-budget=20000",
                   "--disable-background-timer-throttling","--hide-scrollbars",
                   "--dump-dom",harness.as_uri()]
        p = subprocess.run(command,timeout=180,check=True,capture_output=True,
                           creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        for width in widths:
            pattern = rb'id="v'+str(width).encode()+rb'"[^>]*data-result="([^"]+)"'
            result = re.search(pattern,p.stdout)
            if not result or not result[1].startswith(b"pass-"):
                raise RuntimeError((width,result[1] if result else "viewer did not finish"))
            print("Browser",width,result[1].decode())


if __name__ == "__main__":
    main()
