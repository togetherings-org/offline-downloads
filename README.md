# Offline downloads

A Downloads page for an [Internet-in-a-Box](https://internet-in-a-box.org) (IIAB), at `/downloads`, where people on its Wi-Fi
get things to keep on their phone or computer, with no internet.

| Address | What's there |
|---|---|
| `/downloads` | The starting point: a link to everything below that this box has |
| `/downloads/files` | **Shared files,** such as worksheets and guides, from a folder that the people who look after the box fill |
| `/downloads/kiwix` | **Kiwix files:** the websites that the box has for Kiwix, such as Wikipedia, to read in the Kiwix app anywhere |

It also links to these when the box has them:

- **Android apps,** at `/downloads/android`: [offline-android-apps](https://github.com/togetherings-org/offline-android-apps)
- **Linux programs,** at `/downloads/linux`: [offline-linux-packages](https://github.com/togetherings-org/offline-linux-packages)
- **Books** in Calibre-Web, and the **USB stick** that's plugged in (IIAB's own pages)

The pages are in English and French, light or dark like the device, and work in old phones' browsers.
[What's planned](https://github.com/togetherings-org/faya-spot/issues/55) has the rest, such as programs for Windows.

## Put it on a box

You need a box with IIAB. In a copy of this repository on the box:

```
sudo ./install.sh
```

Then open `/downloads` on the box. Running it again updates it, and changes nothing when there's nothing new.
`sudo ./install.sh --remove` takes it away, and leaves the shared files.

The pages only show what's on the box. A timer makes them again every hour, and `sudo offline-downloads page` does it now.

## The shared files

The setting `SHARED_FILES` in `/etc/offline-downloads/settings.conf` says where they come from. Run
`sudo offline-downloads page` after a change.

**`folder`** is the setting at first: whatever is in `/library/shared-files` on the box. Nothing shows until it has something
in it.

**`nextcloud`** uses a folder in the box's Nextcloud, so people can change the files in a browser:

- It makes a folder named **Shared files,** which admins see among their own files.
- **To let someone else change the files,** add them to the group "Shared files" in Nextcloud, under Accounts.
- Everyone else can only read, on this page, without signing in. Nothing is copied, so a change shows right away.
- The public link is set to read-only again every hour, in case someone opens it for writing by mistake.
- The folder belongs to an account of its own, "Shared files", which nobody signs in to. So it stays when a person leaves.
  Don't make an account named `shared-files`: Nextcloud then refuses the link, which has that name.

**`no`** turns them off.

Everyone on the Wi-Fi can download these files, so keep names and marks out of them. For large files, such as videos, a
library like Calibre-Web is better: a whole class downloading goes through Nextcloud, which is slower than the plain web
server.

## The Kiwix files

These are the box's own files, not copies. `KIWIX=no` in the settings turns the page off, and `KIWIX_HIDE` leaves files out.
Check that a file's license lets people share it: Wikipedia's does.

## How it works

- `install.sh` copies the program, its settings, and the web server's section. It never changes IIAB's own files.
- `box/main.py` looks at what the box has, and writes the pages to `/library/www/offline-downloads`.
- `box/page/page.js` fills in what changes by itself: the shared files, and the USB stick.
- `box/nextcloud-folder.php` makes the folder, the group, and the link in Nextcloud, with Nextcloud's own code.
- A box's menu can pass on its light or dark theme with `setPageTheme("light")`, `"dark"`, or `"auto"`.
  [Front Desk](https://github.com/togetherings-org/front-desk) does.

## Tests

```
tests/run.sh          # the pages, on a stand-in box (nginx, and Playwright's Chromium)
tests/nextcloud.sh    # the shared files, in the real Nextcloud (PHP with SQLite too)
```

## License

[MIT](LICENSE)
