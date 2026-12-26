# The GUI

True as of irspec 0.7.19 (2026-12-26).

## The GUI
Not built. Decided on 2026-11-25; it replaces the older plan of a Mac app under `app/`.

- Built like Colophon, pdfmd's editor: Python serves a local web page, and a thin native shell opens it (Swift on the Mac,
  .NET on Windows). It is meant for other people too, not only for the author.
- It invents nothing: it calls the same functions as the commands (commands.md, "Principles"), and a click ends as a change
  that a command could make as well. For corrections that is `edit ... set process.…`, and `preview --json --points`
  gives the raw and the corrected trace to draw.
- It offers every export irspec has: the TeX call, a standalone page, Markdown or TeX source, and the pictures made without
  TeX. TeX is one way out, used when it is installed.
- First version: open a folder; zoom and pan; add, move and delete a peak with the mouse; title and range fields; the real
  figure; export. Not in it: library search, arithmetic between spectra, fitting of overlapping bands.
- The look is sketched with the author before anything is built.

## Known limits of handing it out

- Apple's App Store does not suit it: an app there may not run `irspec`, `lualatex` or `pdftoppm` from elsewhere on the disk.
- Bundling Python with numpy and scipy is hundreds of megabytes.
- A signed download outside the store needs a paid Apple developer account; a build from source does not.
