using System.Diagnostics;
using System.IO;
using System.Text;

namespace IrspecWin;

/// <summary>
/// One `irspec gui FOLDER --for-app`. It ends when its standard input is closed: by <see cref="Stop"/>, or by Windows when this program
/// ends in any other way. What it started itself (TeX, R) goes with the job.
/// </summary>
internal sealed class Server : IDisposable
{
    internal sealed class Failure(string message) : Exception(message);

    private readonly Process _process = new();
    private readonly ChildJob _job = new();
    private readonly StringBuilder _said = new(), _complained = new();
    private readonly TaskCompletionSource<Uri> _address = new(TaskCreationOptions.RunContinuationsAsynchronously);
    private bool _started, _stopped;

    /// <summary>It stopped, after its page was there, without being asked.</summary>
    internal event Action? Ended;
    internal bool IsRunning => _started && !_process.HasExited;

    /// <summary>The address of the page. Throws a <see cref="Failure"/> with the reason when there is none.</summary>
    internal async Task<Uri> Start(string folder, string command)
    {
        _process.StartInfo = Line(command, folder);
        _process.EnableRaisingEvents = true;
        _process.OutputDataReceived += (_, e) =>
        {
            if (e.Data is null) return;
            lock (_said) _said.AppendLine(e.Data);
            if (Address(e.Data) is { } url) _address.TrySetResult(url);
        };
        _process.ErrorDataReceived += (_, e) => { if (e.Data is not null) lock (_said) _complained.AppendLine(e.Data); };
        try { _process.Start(); }
        catch (Exception e) when (e is System.ComponentModel.Win32Exception or InvalidOperationException) { throw new Failure(e.Message); }
        _started = true;
        _job.Assign(_process);
        _process.BeginOutputReadLine();
        _process.BeginErrorReadLine();
        _ = Watch(command);
        var limit = Settings.StartTimeout;
        if (limit > TimeSpan.Zero && await Task.WhenAny(_address.Task, Task.Delay(limit)) != _address.Task)
        {
            _ = Stop();
            throw new Failure($"irspec did not answer within {limit.TotalSeconds:0} seconds.");
        }
        return await _address.Task;
    }

    private async Task Watch(string command)
    {
        await Task.Run(_process.WaitForExit);    // and until all that it said has been read
        string said;
        lock (_said) said = _complained.Length > 0 ? _complained.ToString() : _said.ToString();
        if (!_address.TrySetException(new Failure(Reason(said, _process.ExitCode, command))) && !_stopped) Ended?.Invoke();
        _ = _address.Task.Exception;             // seen, also when nobody waits any more
    }

    /// <summary>
    /// The command goes through cmd.exe, which finds what a terminal finds: an .exe, a .cmd, `py -m irspec`. The folder comes to it in a
    /// variable, between quotes, so that a percent sign or an ampersand in its name means nothing to cmd. (It cannot be the folder that cmd
    /// starts in: cmd takes C:\Windows in place of one on the network.)
    /// </summary>
    private static ProcessStartInfo Line(string command, string folder)
    {
        var info = new ProcessStartInfo(Path.Combine(Environment.SystemDirectory, "cmd.exe"))
        {
            Arguments = $"/d /v:off /s /c \"{command} gui --for-app -- \"%IRSPEC_FOLDER%\"\"",
            WorkingDirectory = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true,
            StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8,
        };
        info.Environment["PYTHONUTF8"] = "1";
        info.Environment["IRSPEC_FOLDER"] = folder.EndsWith("\\", StringComparison.Ordinal) ? folder + "." : folder;      // D:\ would take the closing quote along
        return info;
    }

    /// <summary>The address in the line of JSON, only one of this computer. Other lines may come before it.</summary>
    internal static Uri? Address(string line)
    {
        return line.StartsWith("{", StringComparison.Ordinal) && Json.Of(Json.Read(line), "url") is string text
            && Uri.TryCreate(text, UriKind.Absolute, out var url) && url is { Scheme: "http", Host: "127.0.0.1" } ? url : null;
    }

    /// <summary>cmd says "not found" in the language of Windows, but always ends with 9009 (or 1, by its own check, for a path).</summary>
    internal static string Reason(string said, int code, string command)
    {
        if (said.Contains("unrecognized arguments: --for-app") || said.Contains("unknown command 'gui'"))
            return "This irspec is too old for the app. It needs 0.8.13 or newer.";
        var text = said.Trim();
        if (code == 9009 || said.Contains("No module named irspec") || (code == 1 && text.Length > 0 && !text.Contains("irspec gui") && !text.Contains("Traceback")))
            return $"irspec was not found as “{command}”.\n\nInstall it with  pipx install irspec  or name the command that starts it in your terminal.";
        return text.Length > 0 ? text : "irspec ended at once and gave no reason.";
    }

    /// <summary>Closes its input, by which it ends and clears up. One that does not is stopped after `stopTimeout`, with all that it started.</summary>
    internal async Task Stop()
    {
        if (_stopped) return;
        _stopped = true;
        if (_started)
        {
            try { _process.StandardInput.Close(); } catch (IOException) { }
            await Task.Run(() => _process.WaitForExit((int)Settings.StopTimeout.TotalMilliseconds));
        }
        _job.Dispose();
    }

    public void Dispose() => _job.Dispose();
}
