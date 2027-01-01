# Notes for working on this repository

- This makes the Downloads page of an Internet-in-a-Box (IIAB), and the pages for shared files and Kiwix files. README.md says
  how it fits together. The plan is togetherings-org/faya-spot#55, and the shared files are in togetherings-org/faya-spot#16.
  Keep them up to date as work here starts and finishes.
- **It has to work on any IIAB,** without Faya Spot or Front Desk. Never edit IIAB's own files.
- **Other projects have pages beside ours:** offline-android-apps makes `/downloads/android`, and offline-linux-packages makes
  `/downloads/linux`. Each works without the others, so our web server settings never take all of `/downloads/`.
- **Only show what's on the box.** A link that doesn't work is worse than none.
- **Only files that we may share:** open-source programs, our own work, and openly licensed content.
- Safe to run again: a second run changes nothing. Taking it away never deletes the shared files.
- **Names of files and sites come from other people:** escape them on pages, and never put them in HTML with a script.
  Shared files are always downloaded, never opened as pages of the box.
- **Nextcloud:** change it only through its own code (`box/nextcloud-folder.php`). A link can't have the name of an account.
  `tests/nextcloud.sh` tries it in the real one: move its version on now and then.
- The program uses Python's standard library only, and Debian 13's Python. The pages' script is for old browsers: no arrow
  functions, `let`, or `fetch`.
- **Plain HTTP:** the boxes have no HTTPS.
- Words people see: plain words, sentence case, active voice, and the Oxford comma in English. Change English and French
  together. Never add a language without asking the owner.
- No passwords in the repository.
- Run `tests/run.sh`, `tests/nextcloud.sh`, ShellCheck, and yamllint. Then test on the test Pi. Ask the owner before anything
  there that deletes data or can't be undone.
- **New issues** get the labels in togetherings-org/plans' README.
- Every change adds to the CHANGELOG. The version (`VERSION`) changes only in the first pull request after a release is
  published. Later ones add to that version's section (a plain `## X.Y.Z` heading).
- Changes reach `main` through pull requests whose **Checks passed** job is green. The owner merges, and publishes releases
  (tag `vX.Y.Z`). Never push to `main`.
