"""irspec gui: the spectra of a folder in a window of the browser.

    irspec gui [DIR] [--no-browser] [--check-every SECONDS]

Opens a page with the folder's spectra on the left, the chosen one in the middle and its title,
range and peaks on the right. DIR is any folder `irspec session` takes, with or without a
manifest.json. This version only shows: nothing in the folder is changed.

The page is served by this command on 127.0.0.1, so no other computer can reach it, and the
address it prints carries a key that is new each time. Close it with Ctrl-C.

When manifest.json or a spectrum changes on disk (`irspec edit` in another terminal, a text
editor), the page follows.
"""
import argparse
import math
import os
import sys
import webbrowser


def seconds(text):
    value = float(text)
    if not (math.isfinite(value) and value >= 0):
        raise argparse.ArgumentTypeError(f"needs 0 or more, got {text}")
    return value


def build_parser():
    p = argparse.ArgumentParser(
        prog="irspec gui", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", nargs="?", default=".", metavar="DIR",
                   help="the folder of spectra (default: this one)")
    p.add_argument("--no-browser", action="store_true",
                   help="print the address and open nothing")
    p.add_argument("--check-every", type=seconds, default=1.0, metavar="SECONDS",
                   help="how often the page looks for changes on disk (default 1; 0: never)")
    return p


def main(argv=None):
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    if not os.path.isdir(args.folder):
        print(f"irspec gui: not a folder: {args.folder}", file=sys.stderr)
        sys.exit(2)
    from .gui_api import Api
    from .gui_server import Server
    with Server(Api(args.folder, args.check_every)) as server:
        print(f"irspec gui: {server.url}\nClose it with Ctrl-C.", flush=True)
        if not args.no_browser:
            webbrowser.open(server.url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()


if __name__ == "__main__":
    main()
