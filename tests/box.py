"""The Downloads pages on a stand-in box, in a temporary folder: what shows, and what a second run changes (nothing)."""
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOK = '<book path="content/%s" title="%s" description="%s" date="2026-03-01" favicon="%s" faviconMimeType="%s"/>'


def make(root):
    """A box with IIAB and nothing that the pages could show."""
    for folder in ("etc/iiab/install-flags", "etc/nginx/conf.d", "library/zims/content", "library/www/html/local_content"):
        os.makedirs(os.path.join(root, folder))
    put(root, "etc/iiab/install-flags/iiab-complete")


def put(root, path, text=""):
    path = os.path.join(root, path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def fill(root):
    """Everything that they can show."""
    put(root, "library/zims/library.xml", "<library>%s</library>" % "".join((
        BOOK % ("wikipedia_en_for-schools.zim", "Wikipedia &amp; &lt;b&gt;schools&lt;/b&gt;", "Articles for schools", "iVBORw0KGgo=", "image/png"),
        BOOK % ("wiktionary_en.zim", "Wiktionary", "Words", '&quot;&gt;&lt;script&gt;', "image/png"),
        BOOK % ("secret_en.zim", "Secret", "", "", ""), BOOK % ("test.zim", "Test", "", "", ""),
        BOOK % ("gone_en.zim", "Gone", "", "", ""), BOOK % ("../../../etc/passwd", "Passwords", "", "", ""))))
    for name in ("wikipedia_en_for-schools", "wiktionary_en", "secret_en", "test"):
        put(root, "library/zims/content/%s.zim" % name, name * 300)
    put(root, "library/www/offline-android-apps/downloads/android/index.html", "android")
    put(root, "library/www/offline-android-apps/downloads/android/apps.json", '{"id": "org.kiwix.kiwixmobile.standalone"}')
    put(root, "library/www/offline-linux-packages/downloads/linux/index.html", "linux")
    put(root, "etc/nginx/conf.d/calibre-web-nginx.conf", '    proxy_set_header X-Script-Name "/library";\n')
    put(root, "etc/usbmount/mount.d/70-usb-library")
    put(root, "library/shared-files/Posters/\u00c9t\u00e9 & #1 50%.pdf", "poster")
    put(root, "library/shared-files/notes 10.txt", "ten")
    put(root, "library/shared-files/notes 9.txt", "nine")
    put(root, "library/shared-files/page.html", "<script>alert(1)</script>")
    put(root, "library/shared-files/.hidden", "hidden")


def run(root, *command):
    return subprocess.run(command, env=dict(os.environ, OFFLINE_DOWNLOADS_ROOT=root), capture_output=True, text=True)


def install(root, *args):
    done = run(root, ROOT + "/install.sh", *args)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


class Box(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        make(self.root)

    def page(self, name):
        try:
            with open("%s/library/www/offline-downloads/%s.html" % (self.root, name), encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return None

    def again(self):
        return run(self.root, "python3", self.root + "/usr/local/lib/offline-downloads/main.py", "page")

    def setting(self, line):
        with open(self.root + "/etc/offline-downloads/settings.conf", "a") as f:
            f.write(line + "\n")

    def test_an_empty_box(self):
        install(self.root)
        self.assertIn("nothing to download on this box yet", self.page("index"))
        self.assertIsNone(self.page("files"))
        self.assertIsNone(self.page("kiwix"))

    def test_everything(self):
        fill(self.root)
        install(self.root)
        front = self.page("index")
        for address in ("/downloads/android", "/downloads/linux", "/downloads/kiwix", "/downloads/files", "/library", "/usb/"):
            self.assertIn('href="%s"' % address, front)
        self.assertNotIn("nothing to download", front)
        kiwix = self.page("kiwix")
        self.assertIn("Wikipedia &amp; &lt;b&gt;schools", kiwix)
        self.assertNotIn("<script>", kiwix.split("<main")[1])
        for name in ("test.zim", "gone_en", "passwd"):
            self.assertNotIn(name, kiwix)
        self.assertIn("/downloads/android#org.kiwix.kiwixmobile.standalone", kiwix)
        self.assertIn('data-from="folder"', self.page("files"))

    def test_a_second_run_changes_nothing(self):
        fill(self.root)
        install(self.root)
        self.assertIn("up to date", install(self.root))
        self.assertEqual(self.again().stdout, "")

    def test_it_follows_the_box(self):
        install(self.root)
        fill(self.root)
        self.assertEqual(self.again().returncode, 0)
        self.assertIn("/downloads/android", self.page("index"))
        shutil.rmtree(self.root + "/library/shared-files")
        shutil.rmtree(self.root + "/library/www/offline-android-apps")
        self.again()
        self.assertNotIn("/downloads/android", self.page("index") + self.page("kiwix"))
        self.assertIsNone(self.page("files"))

    def test_settings(self):
        fill(self.root)
        install(self.root)
        self.setting("KIWIX_HIDE=secret wiktionary_en.zim")
        self.again()
        self.assertNotIn("secret_en", self.page("kiwix"))
        self.assertNotIn("wiktionary_en", self.page("kiwix"))
        self.setting("KIWIX=no\nSHARED_FILES=nextcloud   # the last one counts")
        self.assertIn("Nextcloud isn't installed", self.again().stdout)
        self.assertIsNone(self.page("kiwix"))
        self.assertIsNone(self.page("files"))
        put(self.root, "library/www/nextcloud/occ")
        self.again()
        self.assertIn("/nextcloud/public.php/dav/files/shared-files/", self.page("files"))
        install(self.root)  # the admin's settings stay
        self.assertIn('data-from="nextcloud"', self.page("files"))
        for wrong in ("SHARED_FILES=everything", "SHARD_FILES=no", "what"):
            self.setting(wrong)
            self.assertNotEqual(self.again().returncode, 0)

    def test_taking_it_away(self):
        fill(self.root)
        install(self.root)
        install(self.root, "--remove")
        left = [os.path.join(folder, name) for folder, _, names in os.walk(self.root) for name in names]
        self.assertFalse([path for path in left if "offline-downloads" in path], left)
        self.assertTrue(os.path.exists(self.root + "/library/shared-files/notes 9.txt"))
        self.assertIn("it isn't here", install(self.root, "--remove"))


if __name__ == "__main__":
    unittest.main()
