import Foundation

/// One `irspec gui FOLDER --for-app`. It ends when its standard input is closed: by `stop`, or by the system when this program ends in any other way.
/// It runs in a login shell, because a program started from the Dock knows neither the PATH of the terminal nor its aliases.
final class Server {
    struct Failure: Error { let message: String }

    private let process = Process(), input = Pipe(), output = Pipe(), errors = Pipe()
    private let lock = NSLock()
    private var printed = "", complained = "", answered = false
    private(set) var stopped = false
    var isRunning: Bool { process.isRunning }
    var pid: pid_t { process.processIdentifier }

    /// `ready` is called once, with the address or the reason why there is none; `ended` when the server stops after that without being asked.
    func start(folder: URL, command: String, ready: @escaping (Result<URL, Failure>) -> Void, ended: @escaping () -> Void) {
        func answer(_ result: Result<URL, Failure>) {
            lock.lock(); let first = !answered; answered = true; lock.unlock()
            if first { DispatchQueue.main.async { ready(result) } }
        }
        process.executableURL = URL(fileURLWithPath: "/bin/zsh")
        process.arguments = ["-lic", #"eval "$IRSPEC_COMMAND gui \"\$@\"""#, "irspec", "--for-app", "--", folder.path]
        process.environment = ProcessInfo.processInfo.environment.merging(["IRSPEC_COMMAND": command]) { $1 }
        process.currentDirectoryURL = FileManager.default.homeDirectoryForCurrentUser
        process.standardInput = input
        process.standardOutput = output
        process.standardError = errors
        output.fileHandleForReading.readabilityHandler = { [self] handle in
            let data = handle.availableData
            lock.lock(); printed += String(decoding: data, as: UTF8.self); let text = printed; lock.unlock()
            if data.isEmpty { handle.readabilityHandler = nil }
            if let url = Server.address(in: text) { answer(.success(url)) }
        }
        errors.fileHandleForReading.readabilityHandler = { [self] handle in
            let data = handle.availableData
            lock.lock(); complained += String(decoding: data, as: UTF8.self); lock.unlock()
            if data.isEmpty { handle.readabilityHandler = nil }
        }
        process.terminationHandler = { [self] _ in
            lock.lock(); let early = !answered, said = complained.isEmpty ? printed : complained; lock.unlock()
            if early { answer(.failure(Failure(message: Server.reason(said, command: command)))) }
            else { DispatchQueue.main.async { [self] in if !stopped { ended() } } }
        }
        do { try process.run() } catch { return answer(.failure(Failure(message: error.localizedDescription))) }
        let wait = Settings.seconds("startTimeout")
        if wait > 0 {
            DispatchQueue.main.asyncAfter(deadline: .now() + wait) { [weak self] in
                guard let self else { return }
                lock.lock(); let late = !answered; lock.unlock()
                if late { answer(.failure(Failure(message: "irspec did not answer within \(Int(wait)) seconds."))); stop() }
            }
        }
    }

    /// The address in the line of JSON, only one of this computer. A login shell may print lines of its own before it.
    static func address(in text: String) -> URL? {
        for line in text.split(whereSeparator: \.isNewline) where line.hasPrefix("{") {
            if let told = try? JSONSerialization.jsonObject(with: Data(line.utf8)) as? [String: Any],
               let url = (told["url"] as? String).flatMap(URL.init(string:)), url.scheme == "http", url.host == "127.0.0.1" { return url }
        }
        return nil
    }

    private static func reason(_ said: String, command: String) -> String {
        if said.contains("command not found") || said.contains("No module named irspec") || said.contains("no such file or directory") {
            return "irspec was not found as “\(command)”.\n\nInstall it with  pipx install irspec  or name the command that starts it in your terminal."
        }
        if said.contains("unrecognized arguments: --for-app") || said.contains("unknown command 'gui'") { return "This irspec is too old for the app. It needs 0.8.13 or newer." }
        let text = said.trimmingCharacters(in: .whitespacesAndNewlines)
        return text.isEmpty ? "irspec ended at once and gave no reason." : text
    }

    /// Closes its input, by which it ends and clears up. One that does not is stopped after `stopTimeout`.
    func stop() {
        guard !stopped else { return }
        stopped = true
        try? input.fileHandleForWriting.close()
        guard process.isRunning else { return }
        DispatchQueue.global().asyncAfter(deadline: .now() + Settings.seconds("stopTimeout")) { [process] in
            guard process.isRunning else { return }
            let children = Process()                 // an interactive shell ignores a polite end, and its child would outlive it
            children.executableURL = URL(fileURLWithPath: "/usr/bin/pkill")
            children.arguments = ["-TERM", "-P", String(process.processIdentifier)]
            try? children.run()
            children.waitUntilExit()
            kill(process.processIdentifier, SIGKILL)
        }
    }
}
