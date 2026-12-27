using System.IO;

namespace IrspecWin;

/// <summary>
/// What can be set, in settings.json in %LOCALAPPDATA%\irspec (the command also in the menu File > Command…). The same file remembers the
/// recent folders, the ones open at the last exit, and where the window lay. `--check` has a file of its own.
/// </summary>
internal static class Settings
{
    private static readonly string Folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), Check.Wanted ? "irspec-check" : "irspec");
    internal static string File => Path.Combine(Folder, "settings.json");
    internal static string WebFolder => Path.Combine(Folder, "WebView2");
    private static readonly Dictionary<string, object?> Store = Load();

    private static Dictionary<string, object?> Load()
    {
        string text;
        try { text = System.IO.File.ReadAllText(File); }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { return []; }
        if (Json.Read(text) is Dictionary<string, object?> read) return read;
        // One with a slip in it is kept beside the new one: it was probably written by hand.
        try { System.IO.File.Copy(File, File + ".unreadable", true); } catch (Exception e) when (e is IOException or UnauthorizedAccessException) { }
        return [];
    }

    private static void Set(string name, object value)
    {
        Store[name] = value;
        try
        {
            Directory.CreateDirectory(Folder);
            System.IO.File.WriteAllText(File, "{\r\n" + string.Join(",\r\n", Store.Select(s => $"  {Json.Write(s.Key)}: {Json.Write(s.Value)}")) + "\r\n}\r\n");
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { }       // the window works without it
    }

    private static string[] Texts(string name) => Json.Of(Store, name) switch { object[] list => [.. list.OfType<string>()], _ => [] };
    private static double? Number(object? value) => value is int or long or decimal or double ? Convert.ToDouble(value) : null;

    /// <summary>What starts irspec, as it is typed in a terminal: `irspec`, `py -m irspec`, a path in quotes.</summary>
    internal static string Command
    {
        get => Check.Option("--command") ?? (Json.Of(Store, "command") is string { Length: > 0 } set ? set : "irspec");
        set => Set("command", value);
    }

    /// <summary>Seconds to wait for the page's address; 0: as long as it takes.</summary>
    internal static TimeSpan StartTimeout => Seconds("startTimeout", 60);
    /// <summary>Seconds a closing page gets to save, and then irspec to clear up.</summary>
    internal static TimeSpan StopTimeout => Seconds("stopTimeout", 5);
    private static TimeSpan Seconds(string name, double otherwise) => TimeSpan.FromSeconds(Math.Max(0, Math.Min(Number(Json.Of(Store, name)) ?? otherwise, 86400)));

    internal static string[] OpenFolders { get => Texts("openFolders"); set => Set("openFolders", value); }
    internal static string[] Recent { get => Texts("recent"); set => Set("recent", value); }
    internal static void Remember(string folder) => Recent = [folder, .. Recent.Where(f => !f.Equals(folder, StringComparison.OrdinalIgnoreCase)).Take(9)];

    /// <summary>Left, top, width, height, and 1 for a maximised window.</summary>
    internal static double[] Place { get => Json.Of(Store, "window") switch { object[] list => [.. list.Select(n => Number(n) ?? double.NaN)], double[] list => list, _ => [] }; set => Set("window", value); }
}
