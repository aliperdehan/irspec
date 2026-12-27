# irspec for Windows

A window for each folder of spectra, around the page of `irspec gui`. The app has no logic of its own: it starts
`irspec gui --for-app` on the folder, shows the page, and adds what a browser cannot: menus with their keys, recent folders, folders and
spectra dropped on the program or opened with it, and exported files that open in their own program. It needs Windows 10 (1903 or newer) or 11, irspec 0.8.13
or newer (0.8.14 for the Figure tab when the spectra are on another drive than the temporary folder), and Microsoft Edge WebView2, which
Windows 11 and most Windows 10 computers have. The .NET Framework 4.8 that it uses is a part of Windows.

## Build

With the .NET SDK, version 10 or newer, in this folder:

    dotnet build -c Release

The app is the folder `bin\Release`, 1.5 MB; copy it where you like and make a shortcut to `irspec-app.exe` in it, or drop a folder of
spectra on that. The app is not signed, so Windows warns when it was downloaded from somewhere.

## Settings

The app runs `irspec` as a terminal would, so what is on your PATH is found. To name another command, such as `py -m irspec`, use
File > Command… in the menu. The rest is in `%LOCALAPPDATA%\irspec\settings.json`, read when the app starts:

| Name | Default | |
|---|---|---|
| `command` | `irspec` | what starts irspec |
| `startTimeout` | 60 | seconds to wait for the page; 0 waits as long as it takes |
| `stopTimeout` | 5 | seconds the page gets to save, and then irspec to clear up, when a window closes |

## Check

    irspec-app.exe --check FOLDER [--command COMMAND] [--picture FILE.png] [--dark | --light]

This goes through what the app adds to the page, without a window on the screen, and ends with 0 when all of it works. Give it a copy of a folder.

`irspec.ico` is made from `../icon.svg`.
