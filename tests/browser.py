#!/usr/bin/env python3
"""The pages in a real browser, served by nginx with box/nginx.conf, from a stand-in box. With NEXTCLOUD=folder (a Nextcloud
that tests/nextcloud.sh has set up), the shared files come from it. With SHOTS=folder, it keeps pictures of the pages."""
import os
import shutil
import socket
import subprocess
import tempfile
import urllib.error
import urllib.request

from playwright.sync_api import sync_playwright

import box

ROOT = box.ROOT
NEXTCLOUD, SHOTS = os.environ.get("NEXTCLOUD"), os.environ.get("SHOTS")
folder = tempfile.mkdtemp()
os.chmod(folder, 0o755)
root = folder + "/box"
os.mkdir(root)
box.make(root)
box.fill(root)
box.install(root)
if NEXTCLOUD:
    os.makedirs(root + "/library/www/nextcloud")
    open(root + "/library/www/nextcloud/occ", "w").close()
    with open(root + "/etc/offline-downloads/settings.conf", "a") as f:
        f.write("SHARED_FILES=nextcloud\n")
    box.run(root, "python3", root + "/usr/local/lib/offline-downloads/main.py", "page")
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
with open(ROOT + "/box/nginx.conf", encoding="utf-8") as f:
    ours = f.read().replace("alias /library/", "alias %s/library/" % root)
with open(folder + "/nginx.conf", "w", encoding="utf-8") as f:
    f.write("""%(user)s events {} pid %(d)s/pid; error_log %(d)s/error.log;
http { include /etc/nginx/mime.types; access_log off;
  client_body_temp_path %(d)s/1; proxy_temp_path %(d)s/2; fastcgi_temp_path %(d)s/3; uwsgi_temp_path %(d)s/4; scgi_temp_path %(d)s/5;
  server { listen 127.0.0.1:%(p)d; root /var/empty;
%(ours)s
  location /nextcloud/ { proxy_pass http://127.0.0.1:%(n)s; proxy_set_header Host $http_host; }
  } }""" % {"d": folder, "p": port, "ours": ours, "n": os.environ.get("NEXTCLOUD_PORT", "9"), "user": "user root;" if os.geteuid() == 0 else ""})
nginx = ["nginx", "-e", folder + "/error.log", "-c", folder + "/nginx.conf"]
subprocess.run(nginx, check=True)
web = "http://127.0.0.1:%d" % port


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def get(path, **headers):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)
    try:
        with opener.open(urllib.request.Request(web + path, headers=headers), timeout=20) as answer:
            return answer.status, answer.headers, answer.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, b""


def server():
    for path in ("/downloads/", "/downloads/files/", "/downloads/kiwix/"):
        status, headers, _ = get(path)
        assert (status, headers["Location"]) == (301, path[:-1]), (path, status, headers["Location"])
    zim = "/downloads/kiwix/files/wikipedia_en_for-schools.zim"
    status, headers, body = get(zim)
    assert status == 200 and "attachment" in headers["Content-Disposition"] and len(body) == 24 * 300
    assert get(zim, Range="bytes=5-")[0] == 206, "a download that was cut off should carry on"
    for path in ("/downloads/kiwix/files/library.xml", "/downloads/kiwix/files/..%2flibrary.xml", "/downloads/files/folder/.hidden",
                 "/downloads/files/folder/..%2fzims/library.xml", "/downloads/other", "/downloads/files/folder/none.pdf"):
        assert get(path)[0] in (400, 404), path
    status, headers, _ = get("/downloads/files/folder/page.html")
    assert headers["Content-Disposition"] == "attachment" and headers["X-Content-Type-Options"] == "nosniff"
    print("- addresses, whole and continued downloads, and what stays closed")


def files(page):
    """The shared files: folders, names with odd characters, downloads, Back, and both languages."""
    page.goto(web + "/downloads/files")
    page.wait_for_selector(".folder li")
    names = page.locator(".folder .name").all_inner_texts()
    assert names == ["Posters", "notes 9.txt", "notes 10.txt", "page.html"], names
    page.get_by_text("Posters").click()
    page.wait_for_selector("text=50%.pdf")
    assert page.locator(".trail span").inner_text() == "Posters"
    with page.expect_download() as waiting:
        page.get_by_text("50%.pdf").click()
    assert waiting.value.suggested_filename == "\u00c9t\u00e9 & #1 50%.pdf", waiting.value.suggested_filename
    with open(waiting.value.path()) as f:
        assert f.read() == "poster"
    page.go_back()
    page.wait_for_selector("text=notes 9.txt")
    page.goto(web + "/downloads/files#/Gone")
    page.wait_for_selector("#files [role=alert]")
    page.get_by_role("link", name="All files").click()
    page.wait_for_selector("text=notes 9.txt")
    page.get_by_role("button", name="Français").click()
    assert page.locator("h1").inner_text() == "Fichiers partagés" and page.title() == "Fichiers partagés"
    page.reload()
    assert page.locator("h1").inner_text() == "Fichiers partagés"
    print("- the shared files, from %s" % ("Nextcloud" if NEXTCLOUD else "a folder"))


try:
    server()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-proxy-server"])
        for theme, width in (("light", 1100), ("dark", 1100), ("light", 360), ("dark", 360)):
            phone = {"user_agent": "Mozilla/5.0 (Linux; Android 10) Mobile"} if width == 360 else {}
            context = browser.new_context(color_scheme=theme, viewport={"width": width, "height": 760}, **phone)
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("response", lambda r: r.status >= 400 and "favicon" not in r.url and errors.append(r.url))
            for path, title in (("/downloads", "Downloads"), ("/downloads/files", "Shared files"), ("/downloads/kiwix", "Kiwix files")):
                page.goto(web + path)
                page.wait_for_load_state("networkidle")
                assert page.title() == title, page.title()
                assert page.locator("html").get_attribute("data-theme") == theme
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "%s is too wide" % path
                if path == "/downloads":
                    first = page.locator("section").first.get_attribute("id")
                    assert first == ("phone" if phone else "computer"), first
                    assert not page.locator("#usb").is_visible()
                if SHOTS:
                    page.screenshot(path="%s/%s-%s-%d.png" % (SHOTS, title.replace(" ", "-"), theme, width), full_page=True)
            assert not errors, errors
            context.close()
        print("- each page, in both themes, on a computer and a phone")
        page = browser.new_context(locale="en-US", accept_downloads=True).new_page()
        files(page)
        if NEXTCLOUD:
            # Someone who's signed in to Nextcloud sees the same files.
            page = browser.new_context(locale="en-US").new_page()
            page.goto(web + "/nextcloud/index.php/login")
            page.locator("#user").fill("learner")
            page.locator("#password").fill(os.environ["NEXTCLOUD_PASSWORD"])
            page.locator("#password").press("Enter")
            page.wait_for_url("**/apps/**")
            page.goto(web + "/downloads/files")
            page.wait_for_selector("text=notes 9.txt")
            print("- the same for someone who's signed in to Nextcloud")
        os.mkdir(root + "/library/www/html/local_content/USB0")
        page = browser.new_context(locale="fr-FR").new_page()
        page.goto(web + "/downloads")
        page.wait_for_selector("#usb:visible")
        assert page.locator("h1").inner_text() == "Téléchargements"
        page.get_by_text("Si un fichier ne se télécharge pas").locator("visible=true").click()
        assert page.locator(".address >> visible=true").inner_text() == web + "/downloads"
        print("- a USB stick, and French")
        page = browser.new_context(java_script_enabled=False).new_page()
        page.goto(web + "/downloads/kiwix")
        assert page.locator(".list li").count() == 3
        page.goto(web + "/downloads/files")
        assert page.locator("#files").inner_text().strip()
        print("- without scripts")
        browser.close()
finally:
    subprocess.run(nginx + ["-s", "stop"], check=False)
    shutil.rmtree(folder, ignore_errors=True)
print("All fine")
