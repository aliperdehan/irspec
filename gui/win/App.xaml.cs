using System.IO;
using System.IO.Pipes;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Runtime.InteropServices;
using System.Windows;
using Microsoft.Win32;

namespace IrspecWin;

/// <summary>Everything that is shown comes from `irspec gui FOLDER --for-app`: this program is the windows around those pages.</summary>
public partial class App : Application
{
    // One program for each person at the computer, so that a folder has one window however it is opened.
    private static readonly string Name = $"irspec-app-{Environment.UserName}-{System.Diagnostics.Process.GetCurrentProcess().SessionId}";
    private Mutex? _first;
    private static readonly List<Task> Stopping = [];

    protected override async void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);
        Theme.Apply();
        if (Check.Wanted) { Shutdown(await Check.Run()); return; }
        _first = new Mutex(true, Name, out var first);
        if (!first && HandOver(e.Args)) { Shutdown(); return; }
        if (first) _ = Listen();
        SystemEvents.UserPreferenceChanged += (_, change) => { if (change.Category == UserPreferenceCategory.General) Dispatcher.Invoke(Theme.Apply); };
        SessionEnding += (_, _) => { FolderWindow.Leaving = true; Remember(); };
        if (e.Args.Length > 0) { Open(e.Args); return; }
        var last = Settings.OpenFolders.Where(Directory.Exists).ToArray();
        if (last.Length == 0) FolderWindow.Open(null);
        foreach (var folder in last) FolderWindow.Open(folder);
    }

    /// <summary>Folders, and spectra: a spectrum opens its folder, which for one in `SPA\`, `uv\` and so on is the folder above, where manifest.json is.</summary>
    internal static void Open(IEnumerable<string> paths)
    {
        foreach (var given in paths)
        {
            var path = Plain(given);
            if (Directory.Exists(path)) FolderWindow.Open(path);
            else if (File.Exists(path)) { var (folder, file) = Home(path); FolderWindow.Open(folder, file); }
            else MessageBox.Show($"There is no “{given}”.", "irspec", MessageBoxButton.OK, MessageBoxImage.Warning);
        }
        if (FolderWindow.All.Count == 0) FolderWindow.Open(null);
    }

    /// <summary>The whole path, without a backslash at its end unless it is a drive.</summary>
    internal static string Plain(string path)
    {
        var whole = Path.GetFullPath(path);
        return whole == Path.GetPathRoot(whole) ? whole : whole.TrimEnd('\\');
    }

    internal static (string Folder, string File) Home(string spectrum)
    {
        var own = Path.GetDirectoryName(spectrum)!;
        return !File.Exists(Path.Combine(own, "manifest.json")) && Path.GetDirectoryName(own) is { } above && File.Exists(Path.Combine(above, "manifest.json"))
            ? (above, $"{Path.GetFileName(own)}/{Path.GetFileName(spectrum)}") : (own, Path.GetFileName(spectrum));
    }

    // ---- a second start gives what it was asked for to the first

    private static bool HandOver(string[] paths)
    {
        try
        {
            using var pipe = new NamedPipeClientStream(".", Name, PipeDirection.Out);
            pipe.Connect(3000);
            AllowSetForegroundWindow(-1);
            using var writer = new StreamWriter(pipe);
            foreach (var path in paths) writer.WriteLine(Path.GetFullPath(path));
            return true;
        }
        catch (Exception e) when (e is IOException or TimeoutException or UnauthorizedAccessException) { return false; }
    }

    private async Task Listen()
    {
        // only this person's programs may speak to it
        var mine = new PipeSecurity();
        mine.AddAccessRule(new PipeAccessRule(WindowsIdentity.GetCurrent().User!, PipeAccessRights.FullControl, AccessControlType.Allow));
        while (true)
        {
            try
            {
                using var pipe = new NamedPipeServerStream(Name, PipeDirection.In, 1, PipeTransmissionMode.Byte, PipeOptions.Asynchronous, 0, 0, mine);
                await pipe.WaitForConnectionAsync();
                using var reader = new StreamReader(pipe);
                var paths = (await reader.ReadToEndAsync()).Split(['\r', '\n'], StringSplitOptions.RemoveEmptyEntries);
                if (paths.Length > 0) Open(paths); else FolderWindow.All.LastOrDefault()?.Front();
            }
            catch (IOException) { await Task.Delay(500); }
        }
    }

    // ---- leaving

    private static void Remember() => Settings.OpenFolders = [.. FolderWindow.All.Select(w => w.Folder).OfType<string>()];

    /// <summary>Each window saves what is on its way and may ask to stay; only then do they close.</summary>
    internal static async void Leave()
    {
        foreach (var window in FolderWindow.All.ToArray()) if (!await window.Settle()) return;
        Remember();
        FolderWindow.Leaving = true;
        foreach (var window in FolderWindow.All.ToArray()) window.Close();
    }

    /// <summary>The program ends when no window is left and every irspec had the time to clear up.</summary>
    internal static async void Closed(FolderWindow window, Task stopping)
    {
        Stopping.Add(stopping);
        if (FolderWindow.All.Count > 0) return;
        if (!FolderWindow.Leaving) Settings.OpenFolders = window.Folder is { } folder ? [folder] : [];
        await Task.WhenAll(Stopping.ToArray());
        if (FolderWindow.All.Count == 0 && !Check.Wanted) Current.Shutdown();
    }

    [DllImport("user32.dll")]
    private static extern bool AllowSetForegroundWindow(int process);
}
