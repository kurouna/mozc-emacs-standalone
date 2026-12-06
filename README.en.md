[![License: BSD-3-Clause](https://img.shields.io/badge/License-BSD_3--Clause-blue.svg)](https://opensource.org/licenses/BSD-3-Clause)
[![Zenn](https://img.shields.io/badge/Zenn-kurouna-blue)](https://zenn.dev/kurouna)
[![X](https://img.shields.io/badge/X-elecxzy-black)](https://x.com/elecxzy)

[日本語](README.md) | **English**

# mozc-emacs-standalone

A build kit for using [Mozc](https://github.com/google/mozc) as a `C-\` input method in GNU Emacs
on Windows. It builds a `mozc_emacs_helper.exe` with the Mozc conversion engine and dictionary
linked in, using only the gcc of [w64devkit](https://github.com/skeeto/w64devkit).

<table>
  <tr>
    <td><img src="./docs/candidates-homophones.png" alt="Converting the sentence kisha no kisha ga kisha de kisha shita: the third segment is focused and its candidate list (記者で, 貴社で, 汽車で, 帰社で...) is shown in the buffer right below it"></td>
    <td><img src="./docs/candidates-date.png" alt="Converting kyou: the candidate list shows 今日 and today's date in several formats (2026/11/02, 2026年11月2日, 令和8年11月2日, 月曜日) annotated as today's date"></td>
  </tr>
  <tr>
    <td align="center">Homophones, segment by segment</td>
    <td align="center">Dates, postal codes, calculations and emoji too</td>
  </tr>
</table>

- No IME to install and no conversion server (`mozc_server`)
- Emacs uses Mozc's official `mozc.el` as is, in GUI and in `-nw`
- No Bazel and no MSVC
- A user dictionary editor in pure Emacs Lisp (`mozc-user-dict.el`) instead of Mozc's GUI dictionary tool
- A settings editor in pure Emacs Lisp (`mozc-config.el`) instead of Mozc's GUI settings dialog

This repository contains only the build script, patches and extra sources; the build fetches
Mozc and its dictionary from their upstream sources. A prebuilt zip is available from
[Releases](https://github.com/kurouna/mozc-emacs-standalone/releases).

## How it works

Mozc's official `mozc_emacs_helper` is a relay that talks to a separate conversion server over
IPC, and it is not distributed for Windows.

```
official:  Emacs ─(S-exp)─ mozc_emacs_helper ─(IPC)─ mozc_server (engine + dictionary)
this:      Emacs ─(S-exp)─ mozc_emacs_helper.exe (engine + dictionary inside)
```

The helper built here holds the `SessionHandler` that normally runs inside the server and does
the conversion itself. It speaks the same S-expression protocol over stdin/stdout as the official
helper, so the official `mozc.el` works with it unchanged.

Besides the official `CreateSession` / `DeleteSession` / `SendKey`, it accepts `SendCommand`,
which the official helper does not have (`mozc.el` does not use it; it is for other front ends).

| Request | What it does |
|:---|:---|
| `(EVENT_ID SendCommand SESSION_ID convert-reverse "TEXT")` | Converts TEXT again (reconversion). The reply is a conversion of TEXT's reading; canceling it (`escape`) commits TEXT as it was. Text that cannot be converted does nothing (a reply without `preedit`) |
| `(EVENT_ID SendCommand SESSION_ID undo)` | Brings the last commit back as a composition. `deletion-range` in the reply is the committed text to delete |
| `(EVENT_ID SendCommand SESSION_ID set-context "TEXT")` | Gives the text before the cursor as a hint for the next conversion. The reply is an empty output `()`. It applies to the next `SendKey` only, and Mozc reads it when that key starts a reading (Mozc's `context.preceding_text`). For example, after `"3"` じ becomes 時 instead of 地. The last 256 characters are used |

`(send-command . (convert-reverse undo set-context))` in the greeting lists the commands it accepts.
A helper without it (v0.0.9 or older) exits on `SendCommand`, and one without `set-context` (v0.1 or
older) exits on `set-context`, so check before sending one.

| | Official `mozc_emacs_helper` | This |
|:---|:---|:---|
| Where conversion runs | `mozc_server` (separate process) | inside the helper |
| Requires | Mozc / Google Japanese Input installed | one exe (about 26 MB) |
| Dictionary | the server's | Mozc's open-source dictionary |
| Learning and user dictionary | shared with the server (and other apps) | the helper's own (`%USERPROFILE%\AppData\LocalLow\Mozc\`) |

## Download

Get `mozc-emacs-standalone-<version>-win-x64.zip` from [Releases](https://github.com/kurouna/mozc-emacs-standalone/releases) and extract it.

| File | Contents |
|:---|:---|
| `mozc_emacs_helper.exe` | The helper with the Mozc engine and dictionary inside |
| `mozc.el` | Mozc's official `mozc.el` of the same version |
| `mozc-user-dict.el` | Edits the user dictionary from Emacs ([below](#user-dictionary)). Included since v0.0.3 |
| `mozc-config.el` | Changes Mozc's settings from Emacs ([below](#mozc-settings)). Keep it next to `mozc-user-dict.el` |
| `LICENSES\` | License texts of what the exe contains. Keep them with the exe when you pass it on |
| `README.md` / `README.en.md` | This document (Japanese / English) |
| `docs\` | Screenshots shown in the READMEs, and the list of settings (`mozc-config.en.md`) |

Put `mozc.el` and `mozc_emacs_helper.exe` somewhere and set up Emacs as in
[Use from Emacs](#use-from-emacs). To build it yourself, read on.

## Requirements

- [w64devkit](https://github.com/skeeto/w64devkit/releases) (includes gcc, cmake, ninja and sh);
  just extract `w64devkit-x64-*.7z.exe`
- git
- Python 3 (`python` on `PATH`) with absl-py (`python -m pip install absl-py`)
- An internet connection (to fetch Mozc, abseil, protobuf, WIL and the dictionary sources)

## Build

Run in PowerShell.

```powershell
git clone https://github.com/kurouna/mozc-emacs-standalone.git
cd mozc-emacs-standalone
.\build.ps1
# w64devkit elsewhere / another work directory or output directory
.\build.ps1 -DevkitBin C:\w64devkit\bin -WorkDir D:\mozc-build -OutDir $env:APPDATA\.emacs.d\mozc
```

The following are written to `-OutDir` (default `.\dist`). The first build takes 10-20 minutes,
including abseil and protobuf.

| File | Contents |
|:---|:---|
| `mozc_emacs_helper.exe` | The helper with the engine and dictionary inside. Depends only on Windows system DLLs |
| `mozc.el` | Mozc's official `src/unix/emacs/mozc.el` of the same version, with only `-*- lexical-binding: nil -*-` added to the first line (silences Emacs 31's `Missing lexical-binding cookie` warning; behavior is unchanged) |
| `mozc-user-dict.el` | Edits the user dictionary from Emacs ([below](#user-dictionary)) |
| `mozc-config.el` | Changes Mozc's settings from Emacs ([below](#mozc-settings)) |
| `LICENSES\` | License texts of what the exe contains. Pass them along with the exe |

Keep the work directory (default `%TEMP%\mozc-build`) and later builds are incremental. You can
build while Emacs is using the helper: the exe in use is moved to `mozc_emacs_helper.exe.old`
and replaced, and Emacs picks up the new one after a restart.

## Use from Emacs

Point Emacs to where you put `mozc.el` and `mozc_emacs_helper.exe` (`~/.emacs.d/mozc/` here).

```elisp
(add-to-list 'load-path (expand-file-name "mozc" user-emacs-directory))
(require 'mozc)
(setq mozc-helper-program-name
      (expand-file-name "mozc/mozc_emacs_helper.exe" user-emacs-directory))
(setq default-input-method "japanese-mozc")
(require 'mozc-user-dict)   ; optional: edit the user dictionary
(require 'mozc-config)      ; optional: change Mozc's settings
```

`C-\` toggles it. While converting: Space converts and cycles candidates, Enter commits, F7 gives
katakana, and Right moves to the next segment. Dates (`kyou`), postal codes, calculations
(`12*3+4=`) and emoji convert as in Mozc.

It works the same in a terminal (`emacs -nw`), since `mozc.el` and the helper do not depend on
the GUI; the candidate list is drawn in the buffer there too.

<p align="center">
  <img src="./docs/terminal-nw.png" width="560" alt="emacs -nw running in PowerShell in Windows Terminal: converting kisha no kisha ga kisha de kisha shita with the candidate list of the focused segment drawn in the buffer, and [あ] in the mode line">
</p>

- Learning is stored in `%USERPROFILE%\AppData\LocalLow\Mozc\`; delete it to start over. It is
  saved on commits (at most once a minute), when Mozc is turned off, and when the helper ends
  (including when Emacs exits or restarts it after a user dictionary change)
- To keep learning, the user dictionary and the config somewhere else (e.g. next to the exe on a
  USB drive, or apart from another app's helper), pass `--profile_dir` with an absolute path. The
  directory is created if missing, but its parent must exist. `mozc-user-dict.el` follows it. If
  the path has non-ASCII characters and Emacs prefers UTF-8 (e.g. `(prefer-coding-system 'utf-8)`),
  Windows garbles it on the way to the helper; use an ASCII path then

  ```elisp
  (setq mozc-helper-program-args
        (list "--suppress_stderr"
              (concat "--profile_dir=" (expand-file-name "mozc/profile" user-emacs-directory))))
  ```

- If emoji appear as hex boxes such as `01F431`, set an emoji font

  ```elisp
  (set-fontset-font t 'emoji (font-spec :family "Segoe UI Emoji") nil 'prepend)
  ```

- With [tr-ime](https://github.com/trueroad/tr-emacs-ime-module), its IME state sync treats
  "the Windows IME is closed while an input method is active" as a mismatch and turns Mozc off.
  While Mozc is used, replace the sync so that opening the Windows IME (e.g. with the
  Hankaku/Zenkaku key) toggles Mozc instead

  ```elisp
  (with-eval-after-load 'tr-ime-sync
    (advice-add 'tr-ime-sync--setopenstatus :around
                (lambda (orig)
                  (if (not (equal default-input-method "japanese-mozc"))
                      (funcall orig)
                    (tr-ime-hook-check)
                    (when (tr-ime-openstatus-get-mode)
                      (tr-ime-openstatus-force-off)
                      (toggle-input-method))))))
  ```

### User dictionary

Mozc's dictionary tool is a separate Qt GUI that this kit does not build. Instead,
`mozc-user-dict.el` reads and writes the user dictionary
(`%USERPROFILE%\AppData\LocalLow\Mozc\user_dictionary.db`) in pure Emacs Lisp, then restarts the
helper so that it reloads the dictionary (`mozc.el` notices the restart and recreates its sessions).

<p align="center">
  <img src="./docs/user-dictionary.png" width="560" alt="M-x mozc-user-dict-list: the user dictionary list with reading, word, part of speech and dictionary columns, and the key legend a 登録 / d 削除 / i 取り込み / g 再読込 / q 閉じる below it">
</p>

| Command | Action |
|:---|:---|
| `M-x mozc-user-dict-add` | Asks for the word, reading, part of speech and comment, and registers it (the active region becomes the default word) |
| `M-x mozc-user-dict-list` | Lists the words. `a` add / `d` delete / `i` import / `g` refresh / `q` quit |
| `M-x mozc-user-dict-import` | Imports a text dictionary (below) |

- Words go to a dictionary named `Emacs` (created if missing; change `mozc-user-dict-name`).
  Words in other dictionaries can be listed and deleted too
- The part of speech is one of Mozc's 45 kinds, chosen with completion (default 名詞, noun).
  You can turn Mozc on with `C-\` while typing the reading
- Imports take one word per line, `reading<TAB>word<TAB>part of speech<TAB>comment` (the last two
  are optional). Files exported by Microsoft IME as text (UTF-16, lines starting with `!`) work as
  they are. Part-of-speech names of Microsoft IME, ATOK and others (さ変名詞, 一段動詞,
  形容動詞...) are mapped to Mozc's with the same table as Mozc's dictionary tool. Words whose
  part of speech has no Mozc counterpart (e.g. classical two-row verbs) would not convert in
  their inflected forms, so they are skipped as Mozc's dictionary tool does (the message after
  the import tells how many and which parts of speech). Unknown names become nouns
- The file is the protobuf message as is. Fields this code does not know are written back
  unchanged, so new fields in later Mozc versions survive

### Mozc settings

Mozc's settings dialog is another Qt GUI that this kit does not build. Instead, `mozc-config.el`
reads and writes Mozc's settings file (`%USERPROFILE%\AppData\LocalLow\Mozc\config1.db`, or the one
in `--profile_dir`) in pure Emacs Lisp, then restarts the helper so that it reloads the settings.

| Command | Action |
|:---|:---|
| `M-x mozc-config` | Lists the settings. `RET` change / `d` reset to default / `D` reset all / `g` refresh / `q` quit |

- The list has the items of the settings dialog that take effect in Emacs. **The items and the
  values you can give them are listed in [docs/mozc-config.en.md](docs/mozc-config.en.md)**
- `RET` toggles on/off items and offers completion for the others. Items changed from their
  defaults are shown in bold
- From init.el, use `mozc-config-set` (the value is the text shown in the list, or `t` / `nil` / a
  number)

  ```elisp
  (require 'mozc-config)
  (mozc-config-set 'punctuation-method "，．")
  (mozc-config-set 'use-emoji-conversion nil)
  (mozc-config-set 'suggestions-size 5)
  ```

- `mozc-config-set` in init.el runs every time Emacs starts and puts the settings file back to its
  values. So changing an item set in init.el with `M-x mozc-config` lasts only until you quit that
  Emacs (the next start restores the init.el value). Leave out of init.el the items you want to
  decide in `M-x mozc-config`; items not in init.el keep what you set there

- Custom keymaps, the romaji table and per-character-group width rules need table editors and
  are not handled; they are kept as they are in the file. The usage dictionary, the input mode
  indicator near the cursor and the Japanese keyboard layout option do not take effect in Emacs
  and are not listed
- Items reset to their defaults are removed from the file (Mozc fills in missing items with
  their defaults)

### Check

Converts the reading kanji and commits it. You are fine if the last line has `(result ...)`.

```powershell
"(0 CreateSession)`n(1 SendKey 1 107)`n(2 SendKey 1 97)`n(3 SendKey 1 110)`n(4 SendKey 1 106)`n(5 SendKey 1 105)`n(6 SendKey 1 space)`n(7 SendKey 1 enter)" | .\dist\mozc_emacs_helper.exe --suppress_stderr
```

Whether `mozc.el` can use the helper is checked by running an unmodified `mozc.el` in Emacs' batch mode
(needs Emacs). It tries the greeting, conversion, commit, cancel and turning `mozc-mode` off and on, with
both candidate styles (overlay and echo-area).

```powershell
.\tests\run-mozc-el-compat.ps1 -Helper dist\mozc_emacs_helper.exe -MozcEl dist\mozc.el
```

The helper runs on a temporary profile, and the test also checks that the default profile
(`%USERPROFILE%\AppData\LocalLow\Mozc`) is untouched. Without `-MozcEl` it downloads Mozc's own `mozc.el`
at the commit `build.ps1` builds and checks its SHA-256.

The tests of the extra commands (`SendCommand`) run on Python 3. With `MOZC_BASELINE_HELPER` set to the
previous helper, they also check that replies to the same requests without `set-context` are unchanged.

```powershell
$env:MOZC_BASELINE_HELPER = "C:\path\to\previous\mozc_emacs_helper.exe"   # leave out to skip the comparison
py -I -X utf8 tests\test_protocol.py dist\mozc_emacs_helper.exe
```

## Compatibility with mozc.el

Working from Emacs' stock `mozc.el` comes first. Anything added to the helper keeps to these rules:

- Existing commands (`CreateSession`, `DeleteSession`, `SendKey` and the `SendCommand`s already there)
  keep how they are accepted, their replies and their output fields. The greeting and the output only
  gain fields; nothing is removed or changes meaning
- New features act only when a front end sends them (`mozc.el` never sends `SendCommand`)
- The greeting stays one well-formed S-expression on one line (`mozc.el` `read`s it and uses only
  `mozc-emacs-helper`, `version` and `config`)
- No release ships without passing the compatibility test above

## Limitations

- **Several Emacs at once**: each Emacs starts its own helper, while Mozc assumes a single
  conversion server, so the helpers do not lock the learning data in
  `%USERPROFILE%\AppData\LocalLow\Mozc\` against each other. The files are not corrupted
  (`history.db` is replaced as a whole through a temporary file, and `segment.db` /
  `boundary.db` are made of fixed-size records), but learning can be lost: `history.db` ends up
  with whatever the helper that saved last had, and in `segment.db` / `boundary.db` the helpers
  overwrite each other's records. Conversion itself works in every Emacs, and with a single
  Emacs there is no issue.
- **User dictionary and settings changes reach only the Emacs that made them**: `mozc-user-dict.el`
  and `mozc-config.el` restart the helper of that Emacs. Other Emacs keep the old dictionary and
  settings until `M-x mozc-user-dict-reload` or a restart.
- **Candidate window**: `mozc.el` draws the candidate list in the buffer when it fits in the
  window, and falls back to the echo area otherwise (e.g. in a small window or with a large font).
- **System dictionary**: the system dictionary is built into the exe, so adding another one needs
  a rebuild, as in Mozc itself. Only the user dictionary can be extended afterwards.

## Contents

| Path | Contents |
|:---|:---|
| `build.ps1` | The build script. Pins the versions of Mozc, abseil, protobuf, WIL and the dictionary sources at the top |
| `mini_bazel.py` | Evaluates Mozc's `BUILD.bazel` files and writes `build.ninja`. Implements only the part of Bazel the engine and the dictionary generation need |
| `patches/` | Patches to Mozc for MinGW gcc (`__try`/`__except` and opening files) |
| `emacs_standalone/` | A package added to the Mozc tree: the engine-embedded helper, and replacements for code that needs ATL or aux_ulib, which MinGW lacks |
| `compat/` | Stand-ins for headers MinGW lacks (`atlbase.h`, `aux_ulib.h`) |
| `mozc-user-dict.el` | Edits the user dictionary from Emacs (`build.ps1` copies it to `-OutDir`) |
| `mozc-config.el` | Changes Mozc's settings from Emacs (`build.ps1` copies it to `-OutDir`) |
| `tests/` | mozc.el compatibility test (runs stock `mozc.el` in Emacs' batch mode) and the tests of the extra commands (`test_protocol.py`) |

The helper adds four things to the official one:

- `mozc.el` uses 32-bit session ids and the engine 64-bit ones, so it keeps a map between them,
  as the official helper does
- Mozc on Windows starts a session with the IME off; `mozc.el` expects it on as on Linux, so the
  helper turns it on right after creating the session
- The engine keeps at most 64 sessions and drops the oldest beyond that, while `mozc.el` leaves a
  session behind whenever a buffer or the minibuffer goes away with Mozc on. When a key arrives
  for a dropped session, the helper starts a new one, as the official client does
- `mozc_server` saves the learning data every minute, but Emacs can stop the helper at any moment,
  so it saves on commits (at most once a minute) and when it ends (Ctrl-Break, Ctrl-Close or an
  error exit)

## Updating Mozc

1. Pick a Mozc commit and set the 40-digit hash in `$mozc` at the top of `build.ps1`.
2. Run `.\build.ps1`. If the abseil or protobuf versions, or the SHA-256 of the dictionary
   sources (postal code data, usage dictionary), required by Mozc's `src/MODULE.bazel` differ from
   those pinned in `build.ps1`, it stops and shows the values to change. Update `$abseil`,
   `$protobuf` and `$externals` to match and run it again (abseil and protobuf are rebuilt
   automatically). If MODULE.bazel adds an external file, `mini_bazel.py` stops with "not found";
   add that `http_archive` to `$externals`.
3. Set `$mozcCommit` and `$mozcElSha256` in `tests\run-mozc-el-compat.ps1` to the new commit's `mozc.el`.
4. Run the check, the mozc.el compatibility test and `test_protocol.py` (against the previous release)
   above, and try typing in Emacs.

### Version numbers

From v0.1 on, a version is `v0.<helper revision>.<Mozc's BUILD_OSS>`. The last number is
`BUILD_OSS` in Mozc's `src/version.bzl` (6354 in Mozc 3.35.6354).

- Updating only Mozc changes the last number (v0.1.6354 → v0.1.6400, for example)
- Changing the helper raises the middle number by one (v0.1.6354 → v0.2.6354, for example)

Mozc does not raise its version on every commit, so a newer Mozc commit may keep the last number.
The release notes ("Built from") name the commit it was built from.

When the build fails, where to fix depends on the stage. In the work directory, `mozc\` is the
patched Mozc source and `out\` is the ninja build directory; running `ninja` in `out\` redoes only
what failed (set `$env:PYTHONPATH` to `mozc\src` and put w64devkit's `bin` first in `PATH`).

| Failed stage | Where to fix |
|:---|:---|
| `git apply` (patch does not apply) | In `mozc\` of the work directory, `git checkout -- .`, redo the changes and regenerate with `git diff > patches\0001-build-with-mingw-gcc.patch` |
| `mini_bazel.py` (evaluating BUILD) | Mozc uses a new rule or macro. Add a stub to `BASE_ENV` in `mini_bazel.py` (unknown names become no-op rules, so only ones that produce outputs need an implementation) |
| Compile | More MSVC-only code. Add small fixes to `patches/`; for whole files that cannot build (e.g. ATL), swap in a replacement under `emacs_standalone/` via `SRC_OVERRIDES` / `EXTRA_SRCS` in `mini_bazel.py`. If WIL is the cause, move `$wil` to a newer commit |
| Link (`undefined reference`) | Add the missing Windows library to `syslibs` in `HEADER` of `mini_bazel.py`. For a function MinGW lacks, put a replacement in `emacs_standalone/` and add it with `EXTRA_SRCS` |
| Dictionary data generation | The commands ninja ran are in `out\cmds\*.sh`; run `sh cmds\<name>.sh` in `out\` to reproduce one alone |
| The helper runs but `mozc.el` cannot use it | Follow changes to Mozc's `src/unix/emacs/mozc_emacs_helper.cc` in `emacs_standalone/mozc_emacs_helper_standalone.cc` (the S-expression handling itself is Mozc's `mozc_emacs_helper_lib`) |

## License / ライセンス

This software is released under the [BSD 3-Clause License](./LICENSE). `emacs_standalone/mozc_emacs_helper_standalone.cc`,
`patches/`, the part-of-speech table in `mozc-user-dict.el` and the setting names in `mozc-config.el` are derived from Mozc; the Mozc copyright notice is in [LICENSE.mozc](./LICENSE.mozc).  
本ソフトウェアは [BSD 3-Clause License](./LICENSE) のもとで公開されています。`emacs_standalone/mozc_emacs_helper_standalone.cc`・
`patches/`・`mozc-user-dict.el` の品詞の対応表・`mozc-config.el` の設定の項目名は Mozc を元にしており、Mozc の著作権表示は [LICENSE.mozc](./LICENSE.mozc) にあります。

The repository itself does not contain Mozc or its dictionary. `mozc_emacs_helper.exe`, both the
one in the release zip and one you build, contains the following. Their license texts are in
`LICENSES\` of the zip, and `build.ps1` writes them to `LICENSES\` in `-OutDir`. Pass them along
with the exe.

| Contained | License |
|:---|:---|
| Mozc | BSD 3-Clause |
| Mozc dictionary data (IPAdic, Okinawa dictionary and others) | IPAdic / Okinawa dictionary licenses (`mozc-dictionary_oss.README.txt`) |
| Usage dictionary (japanese-usage-dictionary) | BSD 2-Clause |
| abseil-cpp | Apache License 2.0 |
| protobuf | BSD 3-Clause |
| WIL (Windows Implementation Libraries) | MIT |
| MinGW-w64 runtime (startup code, winpthreads) | MinGW-w64 runtime licenses (`MinGW-w64-runtime.txt`) |

The postal code dictionary is generated from Japan Post's postal code data.

## Acknowledgements / 謝辞

This project is built on the following software. We express our utmost respect and gratitude to
its creators and contributors:

本プロジェクトは、以下のソフトウェアの上に成り立っています。これらを生み出した開発者および
コミュニティの皆様に、最大限の敬意と謝意を表します。

- **[Mozc](https://github.com/google/mozc)**
  - Copyright 2010-2021, Google Inc.
  - Licensed under the BSD 3-Clause License
- **[w64devkit](https://github.com/skeeto/w64devkit)** — Christopher Wellons

This project is not affiliated with Google.  
このプロジェクトは Google とは関係のない、個人によるものです。

---

<p align="center">Copyright © 2026 elecxzy project</p>
