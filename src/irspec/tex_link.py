"""Expose the irspec LaTeX package through kpathsea's user tree."""
import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


STYLE = "irspec.sty"
VERSION = re.compile(
    r"^[ \t]*\\ProvidesPackage\s*\{irspec\}\s*\[\s*\d{4}/\d\d/\d\d\s+v?(\d+(?:\.\d+)+)(?=\s|\])",
    re.M,
)


def style_directory():
    package = Path(__file__).resolve().parent
    checkout = package.parent.parent / "tex"
    if package.parent.name == "src" and (checkout / STYLE).is_file():
        return checkout
    return package / "data"


def kpse(exe, *args, **kwargs):
    result = subprocess.run([exe, "-progname=lualatex", *args],
                            capture_output=True, text=True, **kwargs)
    if result.returncode and (result.returncode != 1 or result.stderr.strip()):
        raise OSError(result.stderr.strip() or f"kpsewhich exited with {result.returncode}")
    return result.stdout.strip()


def external_style(exe, home):
    # Start from an empty directory and hide the user tree, as the installation
    # decision must still hold when TeX is run from another project.
    with tempfile.TemporaryDirectory() as empty:
        env = {**os.environ, "TEXMFHOME": empty}
        matches = kpse(exe, "-all", STYLE, env=env, cwd=empty).splitlines()
        for match in matches:
            path = Path(os.path.abspath(os.path.join(empty, match)))
            # An explicit TEXINPUTS may still name the original home tree.
            if not path.is_relative_to(home):
                return path
    return None


def version(path):
    if path:
        match = VERSION.search(path.read_text(encoding="utf-8", errors="replace"))
        if match:
            return match[1]
    return None


def version_key(value):
    parts = [int(part) for part in value.split(".")]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def link_identity(path):
    info = path.lstat()
    return [info.st_dev, info.st_ino, info.st_ctime_ns, os.readlink(path)]


def read_link_record(marker):
    if marker.is_symlink() or not marker.is_file():
        return None
    try:
        record = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (isinstance(record, list) and len(record) == 4
            and all(type(value) is int for value in record[:3]) and isinstance(record[3], str)):
        return record
    return None


def owns(link, marker):
    if not link.is_symlink():
        return False
    try:
        return read_link_record(marker) == link_identity(link)
    except OSError:
        return False


def clear_stale_record(link, marker):
    if read_link_record(marker) is None or owns(link, marker):
        return False
    marker.unlink()
    print(f"Removed stale link record {marker}.")
    return True


def matching_styles(exe):
    return [Path(os.path.abspath(name)) for name in kpse(exe, "-all", STYLE).splitlines()]


def report_shadowing(link, outside, external_release, matches):
    linked = link / STYLE
    if not external_release or linked not in matches or outside not in matches:
        return False
    if matches.index(linked) >= matches.index(outside):
        return False
    linked_release = version(linked)
    if not linked_release or version_key(external_release) <= version_key(linked_release):
        return False
    print(f"The irspec-managed link at {link} (v{linked_release}) shadows the newer copy "
          f"at {outside} (v{external_release}). Use `irspec tex link --unlink` to stop shadowing it.")
    return True


def status(exe, home, link, marker):
    matches = matching_styles(exe)
    managed = owns(link, marker)
    path = matches[0] if matches else None
    if path is None:
        print(f"TeX could not find {STYLE} in its search path.")
    else:
        if managed and path == link / STYLE:
            reason = "irspec-managed link in TEXMFHOME"
        elif path.parent == Path.cwd():
            reason = "project-local copy takes precedence"
        elif path.is_relative_to(home):
            reason = "TEXMFHOME copy takes precedence"
        else:
            reason = "first match outside TEXMFHOME in the TeX search path"
        release = version(path)
        print(f"TeX uses {path} ({'v' + release if release else 'version unknown'}, {reason}).")
    if managed and path != link / STYLE:
        reason = "shadowed by the selected copy" if link / STYLE in matches else "outside the active search path"
        print(f"The managed link at {link} is {reason}.")
    if managed and link / STYLE in matches:
        outside = external_style(exe, home)
        report_shadowing(link, outside, version(outside), matches)


def install(exe, home, link, marker):
    clear_stale_record(link, marker)
    managed = owns(link, marker)
    source = style_directory()
    release = version(source / STYLE)
    if not release:
        raise OSError(f"Cannot read the version of {source / STYLE}")
    outside = external_style(exe, home)
    if outside:
        external_release = version(outside)
        if not external_release:
            raise OSError(f"Cannot compare the version of {outside} with v{release}")
        if managed and report_shadowing(link, outside, external_release, matching_styles(exe)):
            return
        if version_key(external_release) >= version_key(release):
            print(f"TeX already finds {outside} (v{external_release}) outside TEXMFHOME. "
                  f"This copy is at least as recent as v{release}, so no link is needed.")
            if managed:
                print("Use `irspec tex link --unlink` to remove the existing irspec-managed link.")
            return
    if managed and link.resolve() == source:
        print(f"Already linked {link} -> {source} (v{release}).")
        return
    if link.is_symlink() or link.exists() or marker.is_symlink() or marker.exists():
        raise OSError(f"Cannot create {link}; the destination or its link record already exists")
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(source, target_is_directory=True)
    identity = link_identity(link)
    try:
        with marker.open("x", encoding="utf-8") as record:
            try:
                record.write(json.dumps(identity) + "\n")
                record.flush()
            except OSError:
                marker.unlink()
                raise
    except OSError:
        if link.is_symlink() and link_identity(link) == identity:
            link.unlink()
        raise
    print(f"Linked {link} -> {source} (v{release}).")


def unlink(link, marker):
    if owns(link, marker):
        link.unlink()
        marker.unlink()
        print(f"Unlinked {link}.")
    elif not clear_stale_record(link, marker) or link.is_symlink() or link.exists():
        raise OSError(f"No irspec-managed link at {link}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    link_parser = parser.add_subparsers(dest="action", required=True).add_parser(
        "link", help="link irspec.sty into TEXMFHOME")
    modes = link_parser.add_mutually_exclusive_group()
    modes.add_argument("--status", action="store_true", help="show the copy TeX finds and why")
    modes.add_argument("--unlink", action="store_true", help="remove the symlink created by this command")
    args = parser.parse_args()
    exe = shutil.which("kpsewhich")
    if not exe:
        raise SystemExit("irspec tex link: kpsewhich is required (install a TeX distribution)")
    try:
        location = kpse(exe, "-var-value=TEXMFHOME")
        if not Path(location).is_absolute() or any(char in location for char in "{}" + os.pathsep):
            raise OSError("TEXMFHOME must name a single absolute directory")
        home = Path(os.path.abspath(location))
        link = home / "tex" / "latex" / "irspec"
        marker = link.with_name(".irspec-link.json")
        if args.status:
            status(exe, home, link, marker)
        elif args.unlink:
            unlink(link, marker)
        else:
            install(exe, home, link, marker)
    except OSError as exc:
        raise SystemExit(f"irspec tex link: {exc}") from None
