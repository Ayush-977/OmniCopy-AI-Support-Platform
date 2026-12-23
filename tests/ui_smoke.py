"""Optional browser smoke test. Only uses a temporary database and demo messages."""

import os
import secrets
import socket
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from subprocess import Popen, run
from uuid import uuid4

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as work, socket.socket() as port_picker:
    port_picker.bind(("127.0.0.1", 0))
    port = port_picker.getsockname()[1]
    port_picker.close()
    url = f"http://127.0.0.1:{port}/"
    env = dict(
        os.environ,
        DATABASE_URL="sqlite+aiosqlite:///" + (Path(work) / "test.db").as_posix(),
        SECRET_KEY=secrets.token_urlsafe(48),
        GROQ_API_KEY="",
    )
    run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        check=True,
        cwd=root,
        env=env,
    )
    svc = Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        cwd=root,
        env=env,
    )
    errors = []
    try:
        for _ in range(120):
            if svc.poll() is not None:
                raise RuntimeError("Test server stopped.")
            try:
                with urllib.request.urlopen(
                    url + "health/ready", timeout=1
                ) as response:
                    if response.status == 200:
                        break
            except OSError:
                time.sleep(0.25)
        else:
            raise TimeoutError("Test server failed to start")
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
            p = b.new_page(viewport={"width": 1366, "height": 850})
            p.on("pageerror", lambda e: errors.append(str(e)))
            p.set_default_timeout(8000)

            def click(sel):
                p.locator(sel).first.click()

            def fill(sel, txt):
                p.locator(sel).fill(txt)

            def act(name):
                click(f'[data-action="{name}"]')

            def wait(sel):
                p.wait_for_selector(sel)

            def has(text):
                p.get_by_text(text, exact=True).first.wait_for()

            def submit():
                click("dialog form button:not([type=button])")

            try:
                password = secrets.token_urlsafe(20)
                p.goto(url)
                act("register")
                email = uuid4().hex + "@example.com"
                fill("[name=name]", "Test Person")
                fill("[name=email]", email)
                fill("[name=password]", password)
                click("#register button.primary")
                has("No tickets yet")
                act("new")
                fill("[name=title]", "Production outage")
                fill(
                    "[name=description]",
                    "Desktop not responding when uploading a file.",
                )
                submit()
                has("Issue description")
                has("Urgent")
                act("edit")
                fill("[name=title]", "Upload error <example>")
                p.select_option("[name=priority]", "HIGH")
                submit()
                has("High")
                act("status")
                p.select_option("[name=status]", "IN_PROGRESS")
                submit()
                wait(".pill.IN_PROGRESS")
                act("resolve")
                fill("[name=resolution]", "Reconnected and confirmed the upload.")
                submit()
                wait(".pill.RESOLVED")

                click('a[href$="/feedback"]')
                act("feedback")
                fill("[name=selected_suggestion]", "Use the service page")
                p.select_option("[name=worked]", "yes")
                submit()
                has("Feedback recorded")
                click("[data-nav=analytics]")
                wait(".performance")
                assert "Use the service page" in p.locator(".performance").inner_text()
                click("[data-nav=tickets]")
                fill("#query", "upload")
                has("Upload error <example>")
                with p.expect_download() as dl:
                    act("csv")
                assert "Upload error" in dl.value.path().read_text()
                p.keyboard.press("Control+k")
                fill("#lookup", "Upload")
                p.keyboard.press("Enter")
                wait(".pill.RESOLVED")
                p.reload()
                wait(".pill.RESOLVED")
                act("clarify")
                wait("#op-clarify")
                p.keyboard.press("Escape")
                click("[data-nav=benchmarks]")
                wait("#hits")
                p.select_option("#caseSelect", "12")
                for width in (320, 390, 768, 1440):
                    p.set_viewport_size({"width": width, "height": 860})
                    assert (
                        p.evaluate("document.documentElement.scrollWidth") <= width
                    ), width
                click("[data-nav=knowledge]")
                act("addArticle")
                p.locator("#kb-file").set_input_files(
                    {
                        "name": "Incident handbook.md",
                        "mimeType": "text/markdown",
                        "buffer": b"Calendar synchronization guide. Compare the exported records before restarting synchronization.",
                    }
                )
                p.wait_for_function(
                    "document.querySelector('#kb-add textarea').value.length>30"
                )
                submit()
                has("Incident handbook")
                fill("#kb-search input", "Calendar")
                click("#kb-search button")
                click("#kb-results [data-action=readArticle]")
                wait(".kb-reader .target")
                p.keyboard.press("Escape")
                act("deleteArticle")
                submit()
                has("No articles yet")
                print("Private Markdown import, search, passage and deletion OK")
                click("[data-nav=team]")
                act("createTeam")
                fill("dialog [name=name]", "Help desk")
                submit()
                act("shareTeam")
                submit()
                wait("[data-action=privateTeam]")
                act("inviteTeam")
                submit()
                wait("dialog input[readonly]")
                p.keyboard.press("Escape")
                click("[data-nav=operations]")
                has("Recent activity")
                act("profile")
                click("dialog [data-action=exit]")
                fill("[name=email]", email)
                fill("[name=password]", password)
                click("#login button.primary")
                wait("tbody tr")
                click("tbody tr")
                act("delete")
                submit()
                has("No tickets yet")
                print(
                    "Live register, login, CRUD, priority, status, resolution, feedback, analytics, CSV and search OK"
                )
                act("profile")
                click("dialog [data-action=exit]")
                act("demo")
                click("tbody tr")
                click('a[href$="/report"]')
                act("generate")
                has("Incident summary")
                assert p.locator(".diagnostic[open]").count() == 1
                act("toggleSteps")
                assert p.locator(".diagnostic[open]").count() == 3
                act("toggleSteps")
                assert p.locator(".diagnostic[open]").count() == 0
                p.locator(".diagnostic summary").nth(1).click()
                p.locator('[data-action="rateStep"]').nth(1).click()
                assert (
                    "sign-in event" in p.locator("#selected-suggestion").input_value()
                )
                p.keyboard.press("Escape")
                p.pdf(path=str(Path(work) / "report.pdf"), format="A4")
                assert p.locator(".diagnostic[open]").count() == 1
                p.set_viewport_size({"width": 375, "height": 820})
                wait("#inline-score .evidence-panel")
                assert p.evaluate("document.documentElement.scrollWidth") <= 375
                p.set_viewport_size({"width": 1366, "height": 850})
                wait(".ticket-rail .evidence-panel")
                print("Report layout, diagnostic steps, print and feedback OK")
                with p.expect_download() as dl:
                    act("json")
                act("feedback")
                p.select_option("#suggestion", index=1)
                p.select_option("[name=worked]", "no")
                submit()
                has("Feedback recorded")
                click('a[href$="/chat"]')
                fill("#chat textarea", "How should I start?")
                click("#chat button")
                p.wait_for_function(
                    "document.querySelector('#thread').options.length===2"
                )
                act("newchat")
                p.select_option("#thread", index=1)
                wait(".message.mine")
                assert "How should I start?" in p.locator(".message.mine").inner_text()

                click("[data-nav=tickets]")
                p.select_option("#filter-priority", "URGENT")
                p.select_option("#filter-status", "OPEN")
                has("No matches")
                act("clear")
                wait("tbody tr")
                p.set_viewport_size({"width": 375, "height": 820})
                p.wait_for_timeout(300)
                assert p.evaluate("document.documentElement.scrollWidth") <= 375
                click("tbody tr")
                act("edit")
                act("close")
                click("header [data-action=menu]")
                click("[data-nav=analytics]")
                wait(".performance")
                assert p.evaluate("document.documentElement.scrollWidth") <= 375
                print(
                    "Demo report, export, feedback, chat history, filters, mobile navigation OK"
                )
                assert not errors, errors
            finally:
                b.close()
    finally:
        svc.terminate()
        svc.wait()
