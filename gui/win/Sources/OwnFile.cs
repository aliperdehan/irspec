using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using Microsoft.Win32.SafeHandles;

namespace IrspecWin;

/// <summary>The exported files that the page links to: they open in their own program, and only when they lie in the window's folder.</summary>
internal static class OwnFile
{
    // What irspec exports. Windows would run many other kinds of file, so those are only shown in their folder.
    private static readonly string[] Opened = [".pdf", ".png", ".tif", ".tiff", ".svg", ".md", ".tex", ".csv"];

    internal static void Open(string file)
    {
        if (Opened.Contains(Path.GetExtension(file), StringComparer.OrdinalIgnoreCase))
        {
            try { Process.Start(new ProcessStartInfo(file) { UseShellExecute = true }); return; }
            catch (System.ComponentModel.Win32Exception) { }                  // no program for it
        }
        Show(file);
    }

    internal static void Show(string path) => Process.Start("explorer.exe", $"/select,\"{path}\"");

    /// <summary>The file that the page names, relative to <paramref name="folder"/>; null when there is none inside the folder.</summary>
    internal static string? Inside(string folder, string? name)
    {
        // Judged by its spelling first: only to ask whether \\server\share\x is there would already speak to that server.
        if (name is null || name.Trim().Length == 0 || name.IndexOfAny([':', '\0']) >= 0 || Path.IsPathRooted(name)) return null;
        try
        {
            var file = Path.GetFullPath(Path.Combine(folder, name));
            if (!Below(folder, file) || !File.Exists(file)) return null;
            // A link in the folder may lead out of it: both are compared again where they really are.
            return RealPath(folder) is { } realFolder && RealPath(file) is { } realFile && Below(realFolder, realFile) ? file : null;
        }
        catch (Exception e) when (e is ArgumentException or IOException or NotSupportedException or UnauthorizedAccessException) { return null; }
    }

    private static bool Below(string folder, string file) =>
        file.StartsWith(folder.EndsWith("\\", StringComparison.Ordinal) ? folder : folder + "\\", StringComparison.OrdinalIgnoreCase);

    private static string? RealPath(string path)
    {
        // 7: others may read, write and delete it meanwhile; 3: it must be there; the flag is what lets a folder be asked.
        using var handle = CreateFile(path, 0, 7, 0, 3, 0x02000000, 0);
        if (handle.IsInvalid) return null;
        var text = new StringBuilder(32768);
        var length = GetFinalPathNameByHandle(handle, text, (uint)text.Capacity, 0);
        return length > 0 && length < text.Capacity ? text.ToString() : null;
    }

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, EntryPoint = "CreateFileW", SetLastError = true)]
    private static extern SafeFileHandle CreateFile(string name, uint access, uint share, nint security, uint creation, uint flags, nint template);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, EntryPoint = "GetFinalPathNameByHandleW", SetLastError = true)]
    private static extern uint GetFinalPathNameByHandle(SafeFileHandle file, StringBuilder path, uint length, uint flags);
}
