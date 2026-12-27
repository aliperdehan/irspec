# irspec for the Mac

A window for each folder of spectra, around the page of `irspec gui`. The app has no logic of its own: it starts
`irspec gui FOLDER --for-app`, shows the page, and adds what a browser cannot: menus with their keys, Open Recent, a folder dropped on the
Dock icon, Open With in the Finder, and exported files that open in their own program. It needs macOS 13 or newer and irspec 0.8.13 or newer.

## Build

Apple's Command Line Tools are enough (`xcode-select --install`); Xcode is not needed.

    ./build.sh            # build.noindex/irspec.app
    ./build.sh --install  # also ~/Applications/irspec.app

The app is signed for this Mac only. macOS would refuse it on another one, so build it there, too.

## Settings

The app runs `irspec` as your terminal would (a zsh login shell), so an alias or a pipx install is found. To name another command, use
irspec > Command… in the menu. The rest is set in a terminal with `defaults write io.github.aliperdehan.irspec NAME VALUE`:

| Name | Default | |
|---|---|---|
| `command` | `irspec` | what starts irspec |
| `startTimeout` | 60 | seconds to wait for the page; 0 waits as long as it takes |
| `stopTimeout` | 5 | seconds the page gets to save, and then irspec to clear up, when a window closes |

## Check

    build.noindex/irspec.app/Contents/MacOS/irspec-app --check FOLDER [--command COMMAND] [--picture FILE.png] [--dark]

This goes through everything the app adds, without a window on the screen, and ends with 0 when all of it works. Give it a copy of a folder.

`Resources/irspec.icns` is made from `../icon.svg`.
