#!/bin/bash
# Build irspec.app; needs only Apple's Command Line Tools (xcode-select --install).
#   ./build.sh            into build.noindex/ (Spotlight skips a folder with that ending)
#   ./build.sh --install  also into ~/Applications, in place of an older irspec.app there
set -euo pipefail
cd "$(dirname "$0")"
version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' ../../src/irspec/__init__.py)
[ -n "$version" ] || { echo "no version found in src/irspec/__init__.py" >&2; exit 1; }
swift build -c release
app=build.noindex/irspec.app
rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp .build/release/irspec-app "$app/Contents/MacOS/"
cp Resources/irspec.icns "$app/Contents/Resources/"
sed "s/@VERSION@/$version/" Resources/Info.plist > "$app/Contents/Info.plist"
plutil -lint -s "$app/Contents/Info.plist"
codesign --force --sign - "$app"
echo "built gui/mac/$app ($version)"
if [ "${1:-}" = "--install" ]; then
    mkdir -p "$HOME/Applications"
    rm -rf "$HOME/Applications/irspec.app"
    cp -R "$app" "$HOME/Applications/"
    /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$HOME/Applications/irspec.app"
    echo "installed ~/Applications/irspec.app"
fi
