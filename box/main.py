#!/usr/bin/env python3
"""Offline downloads: makes the pages at /downloads from what this box has. README.md says what's on them.

    offline-downloads page    make the pages again (a timer does this every hour too)

Only Python's standard library, for the Python of Debian 13.
"""
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from html import escape

ROOT = os.environ.get("OFFLINE_DOWNLOADS_ROOT", "").rstrip("/")  # tests: a folder that stands in for the box's disk
HERE = os.path.dirname(os.path.abspath(__file__))
PAGES = ROOT + "/library/www/offline-downloads"
SETTINGS = ROOT + "/etc/offline-downloads/settings.conf"
NEXTCLOUD = "/library/www/nextcloud"
NEXTCLOUD_ON = ROOT + "/var/lib/offline-downloads/nextcloud-on"
FOLDER = ROOT + "/library/shared-files"
ZIMS = ROOT + "/library/zims"
# The pages that our other projects make, each with its own release: where each one's page is once it's installed.
ANDROID = ROOT + "/library/www/offline-android-apps/downloads/android"
LINUX = ROOT + "/library/www/offline-linux-packages/downloads/linux"


def settings():
    """KEY=value lines. Anything else in the file is a mistake worth stopping for."""
    found = {"SHARED_FILES": "folder", "KIWIX": "yes", "KIWIX_HIDE": ""}
    if os.path.exists(SETTINGS):
        with open(SETTINGS, encoding="utf-8") as f:
            for line in f:
                line = line.split("#")[0].strip()
                if not line:
                    continue
                key, sign, value = line.partition("=")
                if not sign or key.strip() not in found:
                    sys.exit("%s: this isn't a setting: %s" % (SETTINGS, line))
                found[key.strip()] = value.strip().strip("\"'")
    for key, right in (("SHARED_FILES", ("folder", "nextcloud", "no")), ("KIWIX", ("yes", "no"))):
        if found[key] not in right:
            sys.exit("%s: %s must be %s." % (SETTINGS, key, " or ".join(right)))
    return found


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def write(path, text):
    """Only when it's different, and in one move, so nobody gets half a page."""
    if read(path) == text:
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(path + ".new", 0o644)
    os.replace(path + ".new", path)
    print("  wrote %s" % path[len(ROOT):])
    return True


# --- What the box has ---

def nextcloud(turn):
    """Make the public folder in Nextcloud, or take its link away. True when it worked."""
    if not os.path.isfile(ROOT + NEXTCLOUD + "/occ"):
        if turn == "on":
            print("  Nextcloud isn't installed here, so there are no shared files")
        return False
    if not ROOT:
        # As the web server's user, who owns Nextcloud's files.
        with open(HERE + "/nextcloud-folder.php", "rb") as script:
            done = subprocess.run(["runuser", "-u", "www-data", "--", "php", "--", NEXTCLOUD, turn], stdin=script,
                                  cwd=NEXTCLOUD, capture_output=True, text=True)
        for line in done.stdout.splitlines():
            print("  Nextcloud: " + line)
        if done.returncode:
            print("  Nextcloud's public folder: %s" % (done.stderr.strip() or "it didn't work"), file=sys.stderr)
            return False
    return True


def shared_files(choice):
    """Where the shared files are: (what kind, its address), or None when there aren't any."""
    if choice == "nextcloud":
        if not nextcloud("on"):
            return None
        os.makedirs(os.path.dirname(NEXTCLOUD_ON), exist_ok=True)
        open(NEXTCLOUD_ON, "w").close()
        return "nextcloud", "/nextcloud/public.php/dav/files/shared-files/"
    if os.path.exists(NEXTCLOUD_ON) and (nextcloud("off") or not os.path.isfile(ROOT + NEXTCLOUD + "/occ")):
        os.remove(NEXTCLOUD_ON)
    if choice == "folder" and os.path.isdir(FOLDER) and any(not name.startswith(".") for name in os.listdir(FOLDER)):
        return "folder", "/downloads/files/folder/"
    return None


def kiwix(hide):
    """The ZIM files that Kiwix has on this box, from the list that IIAB keeps."""
    try:
        books = ET.parse(ZIMS + "/library.xml").getroot().findall("book")
    except (OSError, ET.ParseError):
        return []
    found = []
    for book in books:
        name = os.path.basename(book.get("path", ""))
        file = os.path.join(ZIMS, "content", name)
        # Only whole files with an ordinary name, in the folder that the web server offers. IIAB's test.zim isn't for people.
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*\.zim", name) or name == "test.zim" or not os.path.isfile(file):
            continue
        if any(name == one or name.startswith(one + "_") for one in hide):
            continue
        picture = book.get("favicon", "")
        kind = book.get("faviconMimeType", "")
        right = re.fullmatch(r"image/[a-z0-9.+-]+", kind) and re.fullmatch(r"[A-Za-z0-9+/=\s]+", picture)
        found.append({"file": name, "title": book.get("title") or name[:-4], "what": book.get("description", ""),
                      "date": book.get("date", ""), "size": os.path.getsize(file),
                      "picture": "data:%s;base64,%s" % (kind, re.sub(r"\s", "", picture)) if right else ""})
    return sorted(found, key=lambda one: one["title"].casefold())


def calibre_web():
    """Calibre-Web's address, from IIAB's web server file for it: /books, unless the box's settings say otherwise."""
    conf = read(ROOT + "/etc/nginx/conf.d/calibre-web-nginx.conf")
    if not conf:
        return None
    found = re.search(r'^\s*proxy_set_header\s+X-Script-Name\s+"?(/[A-Za-z0-9_-]+)"?;', conf, re.M)
    return found.group(1) if found else "/books"


# --- The pages, in English and French. Everything that comes from a file on the box is escaped. ---

def both(en, fr, tag="span", name=""):
    name = ' class="%s"' % name if name else ""
    return '<%s%s lang="en">%s</%s><%s%s lang="fr">%s</%s>' % (tag, name, en, tag, tag, name, fr, tag)


def size(count, fr=False):
    for unit, large in (("Go" if fr else "GB", 1e9), ("Mo" if fr else "MB", 1e6)):
        if count >= large:
            number = "%.1f" % (count / large) if count < 10 * large else "%d" % round(count / large)
            return (number.replace(".", ",") if fr else number) + "&nbsp;" + unit
    return "%d&nbsp;%s" % (max(1, round(count / 1000)), "Ko" if fr else "KB")


SHELL = """<!DOCTYPE html>
<!-- Offline downloads (github.com/togetherings-org/offline-downloads): made by "offline-downloads page". Changes here are lost. -->
<html lang="en" data-title-en="{en}" data-title-fr="{fr}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{en}</title>
<link rel="stylesheet" href="/downloads/assets/page.css">
<script src="/downloads/assets/page.js"></script>
</head>
<body>
<a class="skip" href="#main">{skip}</a>
<nav><div>{trail}</div>
<button class="language" type="button" lang="en" data-language="fr" hidden><span lang="">Français</span></button><button class="language" type="button" lang="fr" data-language="en" hidden><span lang="">English</span></button></nav>
<main id="main" tabindex="-1">
<h1>{title}</h1>
{body}
</main>
</body>
</html>
"""


def shell(en, fr, body, top=False):
    trail = '<a href="/home/">%s</a>' % both("Home", "Accueil")
    if not top:
        trail += ' <a href="/downloads">%s</a>' % both("Downloads", "Téléchargements")
    return SHELL.format(en=en, fr=fr, title=both(en, fr), trail=trail, body=body, skip=both("Skip to the downloads", "Aller aux téléchargements"))


def card(address, picture, name, what, more=""):
    return '<li%s><a href="%s"><img src="/downloads/assets/%s.svg" alt=""><span>%s%s</span></a></li>' % (
        more, escape(address), picture, both(*name, name="name"), both(*what, name="what"))


TROUBLE = "<details><summary>%s</summary>%s</details>" % (
    both("If a file doesn't download", "Si un fichier ne se télécharge pas"),
    both("The page that opens by itself when you join the Wi-Fi often can't download files. Open your browser, such as Chrome, "
         'and go to <b class="address">the address of this page</b>.',
         "La page qui s'ouvre toute seule quand vous vous connectez au Wi-Fi ne peut souvent pas télécharger de fichiers. Ouvrez "
         'votre navigateur, comme Chrome, et allez à <b class="address">l\'adresse de cette page</b>.', "p"))


def front(android, linux, zims, files, books, usb):
    """The page at /downloads: only what's on this box."""
    phone, computer, anything = [], [], []
    if android:
        phone.append(card("/downloads/android", "android", ("Android apps", "Applications Android"),
                          ("Free apps to install on an Android phone or tablet", "Des applications gratuites à installer sur un téléphone ou une tablette Android")))
    if linux:
        computer.append(card("/downloads/linux", "linux", ("Linux programs", "Programmes Linux"),
                             ("Programs and updates for computers with Linux", "Des programmes et des mises à jour pour les ordinateurs sous Linux")))
    if zims:
        anything.append(card("/downloads/kiwix", "kiwix", ("Kiwix files", "Fichiers Kiwix"),
                             ("Whole websites, such as Wikipedia, to keep and read in the free Kiwix app",
                              "Des sites entiers, comme Wikipédia, à garder et à lire dans l'application gratuite Kiwix")))
    if books:
        anything.append(card(books, "books", ("Books", "Livres"),
                             ("Open a book in the library, then download it to keep", "Ouvrez un livre de la bibliothèque, puis téléchargez-le pour le garder")))
    if files:
        anything.append(card("/downloads/files", "files", ("Shared files", "Fichiers partagés"),
                             ("Worksheets, guides, and other files from the people who look after this box",
                              "Des fiches, des guides et d'autres fichiers des personnes qui s'occupent de cette box")))
    body = [both("Things to keep on your phone or computer. They download from this box, with no internet.",
                 "Des choses à garder sur votre téléphone ou votre ordinateur. Elles se téléchargent depuis cette box, sans Internet.", "p")]
    if not (phone or computer or anything):
        body.append(both("There's nothing to download on this box yet.", "Il n'y a encore rien à télécharger sur cette box.", "p"))
    if usb:
        anything.append(card("/usb/", "usb", ("USB stick", "Clé USB"),
                             ("Files on the USB stick that's plugged in to this box", "Les fichiers de la clé USB branchée sur cette box"), ' id="usb" hidden'))
    for name, title, cards in (("phone", ("For your phone", "Pour votre téléphone"), phone), ("computer", ("For your computer", "Pour votre ordinateur"), computer),
                               ("any", ("For any device", "Pour tous les appareils"), anything)):
        if cards:
            body.append('<section id="%s">\n<h2>%s</h2>\n<ul class="cards">\n%s\n</ul>\n</section>' % (name, both(*title), "\n".join(cards)))
    body.append(TROUBLE)
    return shell("Downloads", "Téléchargements", "\n".join(body), top=True)


def kiwix_page(zims, app):
    """The page at /downloads/kiwix. app: the Kiwix app's ID on the Android page, if the box has it."""
    get = (('On an Android phone, <a href="/downloads/android#%s">get it from this box</a>. For other devices, it\'s on kiwix.org, which needs the internet.' % app,
            'Sur un téléphone Android, <a href="/downloads/android#%s">prenez-la sur cette box</a>. Pour les autres appareils, elle est sur kiwix.org, avec Internet.' % app) if app else
           ("It's free, for phones and computers, on kiwix.org. That needs the internet.", "Elle est gratuite, pour téléphone et ordinateur, sur kiwix.org, avec Internet."))
    body = [both("Each file is a whole website, with its pictures. With the Kiwix app, you can read it anywhere, with no internet.",
                 "Chaque fichier est un site entier, avec ses images. Avec l'application Kiwix, vous pouvez le lire partout, sans Internet.", "p"),
            both("<li>Get the Kiwix app. %s</li><li>Download a file from this page. Check first that your device has room for it.</li><li>Open Kiwix, and choose the file.</li>" % get[0],
                 "<li>Installez l'application Kiwix. %s</li><li>Téléchargez un fichier de cette page. Vérifiez d'abord que votre appareil a assez de place.</li><li>Ouvrez Kiwix, et choisissez le fichier.</li>" % get[1], "ol"),
            '<ul class="list">']
    for one in zims:
        facts = [size(one["size"]), size(one["size"], True)]
        if re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", one["date"]):
            facts = ["%s, from %s" % (facts[0], one["date"][:4]), "%s, de %s" % (facts[1], one["date"][:4])]
        # Most memory cards come as FAT32, which can't hold a larger file.
        large = both("It's too large for some memory cards (FAT32).", "Il est trop grand pour certaines cartes mémoire (FAT32).", "p", "small") if one["size"] >= 1 << 32 else ""
        body.append('<li>%s<div><h3>%s</h3><p>%s</p><p class="small">%s</p>%s<a class="go" href="/downloads/kiwix/files/%s" download>%s</a></div></li>' % (
            '<img class="icon" src="%s" alt="">' % one["picture"] if one["picture"] else '<img class="icon" src="/downloads/assets/kiwix.svg" alt="">', escape(one["title"]), escape(one["what"]),
            both(*facts), large, escape(one["file"]),
            both('Download<span class="heard"> %s</span>' % escape(one["title"]), 'Télécharger<span class="heard"> %s</span>' % escape(one["title"]))))
    body += ["</ul>", TROUBLE]
    return shell("Kiwix files", "Fichiers Kiwix", "\n".join(body))


def files_page(kind, address):
    """The page at /downloads/files. page.js fills in the list, which is always what's in the folder now."""
    other = ('<a href="/nextcloud/index.php/s/shared-files">%s</a>' % both("Open the files in Nextcloud", "Ouvrir les fichiers dans Nextcloud") if kind == "nextcloud"
             else both("This list needs a browser with scripts turned on.", "Cette liste a besoin d'un navigateur avec les scripts activés."))
    body = [both("Files from the people who look after this box. Tap one to download it.", "Des fichiers des personnes qui s'occupent de cette box. Touchez un fichier pour le télécharger.", "p"),
            '<div id="files" data-from="%s" data-folder="%s"><noscript><p>%s</p></noscript></div>' % (kind, escape(address), other), TROUBLE]
    return shell("Shared files", "Fichiers partagés", "\n".join(body))


def make_pages():
    chosen = settings()
    hide = chosen["KIWIX_HIDE"].split()
    zims = kiwix(hide) if chosen["KIWIX"] == "yes" else []
    files = shared_files(chosen["SHARED_FILES"])
    android = os.path.isfile(ANDROID + "/index.html")
    # F-Droid's Kiwix has "standalone" in its ID.
    app = re.search(r'"(org\.kiwix\.kiwixmobile(\.standalone)?)"', read(ANDROID + "/apps.json")) if android else None
    pages = {"kiwix": kiwix_page(zims, app and app.group(1)) if zims else None,
             "files": files_page(*files) if files else None,
             "index": front(android, os.path.isfile(LINUX + "/index.html"), zims, files, calibre_web(),
                            os.path.exists(ROOT + "/etc/usbmount/mount.d/70-usb-library"))}
    changed = False
    for name, text in pages.items():
        path = "%s/%s.html" % (PAGES, name)
        if text:
            changed |= write(path, text)
        elif os.path.exists(path):
            os.remove(path)
            print("  removed %s" % path[len(ROOT):])
            changed = True
    return changed


if __name__ == "__main__":
    if sys.argv[1:] != ["page"]:
        sys.exit(__doc__.strip())
    make_pages()
