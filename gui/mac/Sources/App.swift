import Cocoa

final class AppDelegate: NSObject, NSApplicationDelegate, NSMenuDelegate, NSMenuItemValidation {
    private var opened = false                 // something was asked for at the start, so the last folders stay closed
    private var current: FolderWindow? { Check.wanted ? FolderWindow.all.first : (NSApp.keyWindow ?? NSApp.mainWindow)?.windowController as? FolderWindow }

    func applicationWillFinishLaunching(_ notification: Notification) {
        Settings.store.register(defaults: Settings.defaults)
        NSWindow.allowsAutomaticWindowTabbing = false
        NSApp.mainMenu = Menus.bar(recent: self)
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        if Check.wanted { return Check.run() }
        if opened { return }
        let last = (Settings.store.stringArray(forKey: "openFolders") ?? []).map { URL(fileURLWithPath: $0) }.filter(isFolder)
        last.isEmpty ? openFolder(nil) : last.forEach { FolderWindow.open($0) }
    }

    func applicationSupportsSecureRestorableState(_ app: NSApplication) -> Bool { true }
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows: Bool) -> Bool {
        if !hasVisibleWindows { openFolder(nil) }
        return true
    }

    // MARK: opening

    private func isFolder(_ url: URL) -> Bool {
        var folder: ObjCBool = false
        return FileManager.default.fileExists(atPath: url.path, isDirectory: &folder) && folder.boolValue
    }

    /// Folders, and spectra: a spectrum opens its folder, which for one in `SPA/`, `uv/` and so on is the folder above, where manifest.json is.
    func application(_ application: NSApplication, open urls: [URL]) {
        opened = true
        for url in urls where url.isFileURL {
            if isFolder(url) { FolderWindow.open(url); continue }
            let own = url.deletingLastPathComponent(), above = own.deletingLastPathComponent()
            let sorted = !FileManager.default.fileExists(atPath: own.appendingPathComponent("manifest.json").path) && FileManager.default.fileExists(atPath: above.appendingPathComponent("manifest.json").path)
            FolderWindow.open(sorted ? above : own, file: sorted ? "\(own.lastPathComponent)/\(url.lastPathComponent)" : url.lastPathComponent)
        }
    }

    @objc func openFolder(_ sender: Any?) {
        let panel = NSOpenPanel()
        panel.canChooseFiles = false
        panel.canChooseDirectories = true
        panel.allowsMultipleSelection = true
        panel.message = "Choose a folder of spectra."
        panel.prompt = "Open"
        if panel.runModal() == .OK { panel.urls.forEach { FolderWindow.open($0) } }
    }

    @objc func openRecent(_ sender: NSMenuItem) { if let url = sender.representedObject as? URL { FolderWindow.open(url) } }
    @objc func clearRecent(_ sender: Any?) { NSDocumentController.shared.clearRecentDocuments(sender) }

    func menuNeedsUpdate(_ menu: NSMenu) {
        menu.removeAllItems()
        for url in NSDocumentController.shared.recentDocumentURLs {
            let item = menu.addItem(withTitle: FileManager.default.displayName(atPath: url.path), action: #selector(openRecent(_:)), keyEquivalent: "")
            item.representedObject = url
            item.toolTip = (url.path as NSString).abbreviatingWithTildeInPath
        }
        if menu.numberOfItems > 0 { menu.addItem(.separator()) }
        menu.addItem(withTitle: "Clear Menu", action: #selector(clearRecent(_:)), keyEquivalent: "")
    }

    // MARK: the menus

    /// The item's identifier is the page's name for the command.
    @objc func pageCommand(_ sender: NSMenuItem) { if let name = sender.identifier?.rawValue { current?.send(name) } }
    @objc func showInFinder(_ sender: Any?) { if let folder = current?.folder { NSWorkspace.shared.activateFileViewerSelecting([folder]) } }
    @objc func openHelp(_ sender: Any?) { NSWorkspace.shared.open(URL(string: "https://github.com/aliperdehan/irspec#in-a-window-irspec-gui")!) }

    func validateMenuItem(_ item: NSMenuItem) -> Bool {
        switch item.action {
        case #selector(pageCommand(_:)): return current?.loaded == true
        case #selector(showInFinder(_:)): return current != nil
        case #selector(clearRecent(_:)): return !NSDocumentController.shared.recentDocumentURLs.isEmpty
        default: return true
        }
    }

    @objc func askCommand(_ sender: Any?) {
        let ask = NSAlert(), field = NSTextField(string: Settings.command)
        field.frame = NSRect(x: 0, y: 0, width: 380, height: 24)
        ask.messageText = "The command that starts irspec"
        ask.informativeText = "As you would type it in a terminal. An alias works too. Windows that are open keep the one they were started with."
        ask.accessoryView = field
        ask.addButton(withTitle: "Save")
        ask.addButton(withTitle: "Cancel")
        ask.window.initialFirstResponder = field
        guard ask.runModal() == .alertFirstButtonReturn else { return }
        Settings.command = field.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
        for window in FolderWindow.all where window.failure != nil { window.tryAgain(nil) }
    }

    // MARK: quitting

    /// Each window saves what is on its way, then every irspec gets the time to clear up.
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        let windows = FolderWindow.all
        guard !windows.isEmpty else { Settings.store.set([String](), forKey: "openFolders"); return .terminateNow }
        func next(_ left: ArraySlice<FolderWindow>) {
            guard let window = left.first else {
                Settings.store.set(windows.map(\.folder.path), forKey: "openFolders")
                let servers = windows.compactMap(\.server)
                servers.forEach { $0.stop() }
                return wait(servers, until: Date().addingTimeInterval(Settings.seconds("stopTimeout") + 1))
            }
            window.settle { $0 ? next(left.dropFirst()) : sender.reply(toApplicationShouldTerminate: false) }
        }
        func wait(_ servers: [Server], until: Date) {
            if Date() > until || !servers.contains(where: \.isRunning) { return sender.reply(toApplicationShouldTerminate: true) }
            RunLoop.main.add(Timer(timeInterval: 0.05, repeats: false) { _ in wait(servers, until: until) }, forMode: .common)
        }
        next(windows[...])
        return .terminateLater
    }
}

extension AppDelegate {
    func applicationWillTerminate(_ notification: Notification) { if Check.wanted { Check.quit() } }
}

enum Menus {
    static func bar(recent: NSMenuDelegate) -> NSMenu {
        let page = #selector(AppDelegate.pageCommand(_:)), bar = NSMenu()
        func menu(_ title: String, _ items: [NSMenuItem]) -> NSMenu {
            let menu = NSMenu(title: title), holder = NSMenuItem()
            items.forEach(menu.addItem)
            holder.submenu = menu
            bar.addItem(holder)
            return menu
        }
        func item(_ title: String, _ action: Selector?, _ key: String = "", _ with: NSEvent.ModifierFlags = .command, id: String? = nil) -> NSMenuItem {
            let item = NSMenuItem(title: title, action: action, keyEquivalent: key)
            item.keyEquivalentModifierMask = with
            item.identifier = id.map(NSUserInterfaceItemIdentifier.init(rawValue:))
            return item
        }
        let recents = item("Open Recent", nil)
        recents.submenu = NSMenu(title: "Open Recent")
        recents.submenu?.delegate = recent
        _ = menu("irspec", [
            item("About irspec", #selector(NSApplication.orderFrontStandardAboutPanel(_:))), .separator(),
            item("Command…", #selector(AppDelegate.askCommand(_:)), ","), .separator(),
            item("Hide irspec", #selector(NSApplication.hide(_:)), "h"),
            item("Hide Others", #selector(NSApplication.hideOtherApplications(_:)), "h", [.command, .option]),
            item("Show All", #selector(NSApplication.unhideAllApplications(_:))), .separator(),
            item("Quit irspec", #selector(NSApplication.terminate(_:)), "q")])
        _ = menu("File", [
            item("Open Folder…", #selector(AppDelegate.openFolder(_:)), "o"), recents, .separator(),
            item("Add Files…", page, "o", [.command, .shift], id: "add"),
            item("Export…", page, "e", id: "export"),
            item("Show in Finder", #selector(AppDelegate.showInFinder(_:)), "r", [.command, .shift]), .separator(),
            item("Close", #selector(NSWindow.performClose(_:)), "w")])
        _ = menu("Edit", [
            item("Undo", page, "z", id: "undo"), item("Redo", page, "z", [.command, .shift], id: "redo"), .separator(),
            item("Cut", #selector(NSText.cut(_:)), "x"), item("Copy", #selector(NSText.copy(_:)), "c"),
            item("Paste", #selector(NSText.paste(_:)), "v"), item("Select All", #selector(NSText.selectAll(_:)), "a")])
        _ = menu("View", [
            item("Edit", page, "1", id: "edit"), item("Compare", page, "2", id: "compare"), item("Figure", page, "3", id: "figure"), .separator(),
            item("Zoom In", page, "+", id: "in"), item("Zoom Out", page, "-", id: "out"), item("Whole Spectrum", page, "0", id: "whole"), .separator(),
            item("Enter Full Screen", #selector(NSWindow.toggleFullScreen(_:)), "f", [.command, .control])])
        NSApp.windowsMenu = menu("Window", [item("Minimize", #selector(NSWindow.performMiniaturize(_:)), "m"), item("Zoom", #selector(NSWindow.performZoom(_:)))])
        NSApp.helpMenu = menu("Help", [item("irspec Help", #selector(AppDelegate.openHelp(_:)), "?")])
        return bar
    }
}
