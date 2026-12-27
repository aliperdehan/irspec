"""irspec gui: the spectra of a folder in a window of the browser.

    irspec gui [DIR] [--no-browser | --for-app] [--check-every SECONDS] [--max-file-size MB]

Opens a page with the folder's spectra on the left, the chosen one in the middle and its title,
range and peaks on the right. DIR is any folder `irspec session` takes, with or without a
manifest.json.

Every change is one `irspec edit` could make (the page shows the command) and is saved in
manifest.json at once; undo and redo last until the command ends. The spectra themselves are never
changed. `irspec edit` needs a manifest.json, so the first change in a new folder does
`irspec session DIR --setup` before it; when that would sort loose files into SPA/, jdx/ and so on,
the page asks. A file dropped on the page is copied into the folder, never over another one.

Export saves the plot as it is on the screen, as PNG or SVG in DIR/figures/window/; nothing else has to
be installed for that. The Figure tab shows the figure itself, drawn by TeX, matplotlib or R,
whichever is installed. Export writes that one too, as `irspec plot DIR --only FILE` does, or the
figures of the whole folder, as `irspec session DIR` does. The page shows the command for these.

The page is served by this command on 127.0.0.1, so no other computer can reach it, and the
address it prints carries a key that is new each time. Close it with Ctrl-C.

--for-app is for a program that shows the page in a window of its own, as the apps for Mac and
Windows in gui/ do. No browser is opened, one line of JSON says where the page is ("url", "folder"
and "version"), and the command ends when its standard input is closed, so it ends with that
program however that program ends.

When manifest.json or a spectrum changes on disk (`irspec edit` in another terminal, a text
editor), the page follows.
"""
import argparse
import json
import math
import os
import signal
import sys
import threading
import webbrowser

from . import __version__


def seconds(text):
    value = float(text)
    if not (math.isfinite(value) and value >= 0):
        raise argparse.ArgumentTypeError(f"needs 0 or more, got {text}")
    return value


def megabytes(text):
    value = float(text)
    if not (math.isfinite(value) and value > 0):
        raise argparse.ArgumentTypeError(f"needs more than 0, got {text}")
    return value


def build_parser():
    p = argparse.ArgumentParser(
        prog="irspec gui", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", nargs="?", default=".", metavar="DIR",
                   help="the folder of spectra (default: this one)")
    how = p.add_mutually_exclusive_group()
    how.add_argument("--no-browser", action="store_true",
                     help="print the address and open nothing")
    how.add_argument("--for-app", action="store_true",
                     help="for a program that shows the page itself: print one line of JSON, open nothing, "
                          "and end when standard input is closed")
    p.add_argument("--check-every", type=seconds, default=1.0, metavar="SECONDS",
                   help="how often the page looks for changes on disk (default 1; 0: never)")
    p.add_argument("--max-file-size", type=megabytes, default=200, metavar="MB",
                   help="the largest file that can be dropped on the page (default 200)")
    return p


def _end(*_):
    raise KeyboardInterrupt


def _end_with_input(server):
    """Stops `server` once nobody can write to standard input any more. `os.read` and not `sys.stdin`,
    whose lock would still be held here if the command ends in another way."""
    try:
        while os.read(0, 4096):
            pass
    except OSError:
        pass
    server.shutdown()


def main(argv=None):
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    if not os.path.isdir(args.folder):
        print(f"irspec gui: not a folder: {args.folder}", file=sys.stderr)
        sys.exit(2)
    from .gui_api import Api
    from .gui_server import Server
    for name in ("SIGTERM", "SIGHUP"):         # the Terminal window closed: clear up as after Ctrl-C
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), _end)
    with Server(Api(args.folder, args.check_every, args.max_file_size)) as server:
        if args.for_app:
            print(json.dumps({"url": server.url, "folder": os.path.abspath(args.folder), "version": __version__}), flush=True)
            threading.Thread(target=_end_with_input, args=(server,), daemon=True).start()
        else:
            print(f"irspec gui: {server.url}\nClose it with Ctrl-C.", flush=True)
            if not args.no_browser:
                webbrowser.open(server.url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            if not args.for_app:
                print()


if __name__ == "__main__":
    main()
