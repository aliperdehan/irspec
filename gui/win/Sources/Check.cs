using System.IO;
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace IrspecWin;

/// <summary>
/// `irspec-app --check FOLDER [--command COMMAND] [--picture FILE.png] [--dark | --light]`: opens FOLDER in a window that lies on no screen, goes through what
/// the app adds to the page, and ends with 0 when all of it works. FOLDER is changed (titles are set and undone, a file is exported), so give it a copy.
/// </summary>
internal static class Check
{
    private static readonly string[] Words = Environment.GetCommandLineArgs();
    internal static readonly bool Wanted = Words.Contains("--check");
    internal static readonly List<string> Opened = [];
    private static int _failed;

    internal static bool Has(string name) => Wanted && Words.Contains(name);
    internal static string? Option(string name) =>
        Wanted && Array.IndexOf(Words, name) is >= 0 and var at && at + 1 < Words.Length ? Words[at + 1] : null;

    private static void Say(string what, bool good, object? detail = null)
    {
        if (!good) _failed++;
        Console.WriteLine($"{(good ? "ok    " : "FAILED")} {what} {detail}".TrimEnd());
    }

    private static async Task<bool> Until(double seconds, Func<Task<bool>> done)
    {
        for (var end = DateTime.UtcNow.AddSeconds(seconds); DateTime.UtcNow < end; await Task.Delay(100)) if (await done()) return true;
        return false;
    }
    private static Task<bool> Until(double seconds, Func<bool> done) => Until(seconds, () => Task.FromResult(done()));

    internal static async Task<int> Run()
    {
        AttachConsole(-1);
        Console.OutputEncoding = System.Text.Encoding.UTF8;
        try
        {
            if (Option("--check") is not { } given || !Directory.Exists(given)) { Console.WriteLine("--check needs a folder"); return 2; }
            Reasons();
            await Walk(FolderWindow.Open(App.Plain(given)));
        }
        catch (Exception e) { Say("the check itself", false, e); }
        Console.WriteLine(_failed == 0 ? "all of it works" : $"{_failed} failed");
        return _failed == 0 ? 0 : 1;
    }

    private static void Reasons()
    {
        Say("an address of another computer is refused", Server.Address("{\"url\": \"http://192.0.2.1:80/\"}") is null && Server.Address("hello") is null);
        Say("an older irspec is told", Server.Reason("irspec gui: error: unrecognized arguments: --for-app", 2, "irspec").Contains("too old"));
        Say("a missing irspec is told", Server.Reason("“x” is not a command", 1, "x").Contains("not found") && Server.Reason("No module named irspec", 1, "py -m irspec").Contains("not found"));
        Say("another failure is shown as it is", Server.Reason("Traceback: boom", 1, "irspec") == "Traceback: boom");
    }

    private static async Task Walk(FolderWindow window)
    {
        async Task<string?> Text(string expression) => await window.Ask(expression) as string;
        async Task<bool> True(string expression) => await window.Ask(expression) is true;
        await Until(90, () => window.HasPage || window.Failure is not null);
        Say("the page is there", window.HasPage, window.Failure);
        if (!window.HasPage || window.Server is not { } server) { if (Option("--picture") is { } without) Picture(window, without); return; }
        Say("a trace is drawn", await Until(30, () => True("Boolean(document.querySelector('#plot .trace'))")));
        Say("the page may use the clipboard", await True("isSecureContext && Boolean(navigator.clipboard?.write)"));
        Say("the page is as light or dark as the window", await True($"matchMedia('(prefers-color-scheme: dark)').matches === {(Theme.Dark ? "true" : "false")}"));

        const string title = "document.querySelector('#title').value";
        string Type(string text) => $"(() => {{ const t = document.querySelector('#title'); t.focus(); t.value = '{text}'; t.dispatchEvent(new Event('change')); t.blur() }})()";
        bool Saved(string text) { try { return File.ReadAllText(Path.Combine(window.Folder!, "manifest.json")).Contains(text); } catch (IOException) { return false; } }
        var before = await Text(title);
        await window.Ask(Type("Checked by the app"));
        Say("a change is saved", await Until(30, async () =>
        {
            await window.Ask("document.querySelector('#ask[open] button[value=yes]')?.click()");       // loose files are sorted first
            return Saved("Checked by the app");
        }));
        await window.Ask("window.appSettled()");
        var undone = await window.Send("undo");
        Say("Undo of the menu", await Until(10, async () => await Text(title) == before) && undone);
        foreach (var text in new[] { "one", "two" })
        {
            await window.Ask(Type(text));
            await Until(10, () => Saved($"\"{text}\""));
            await window.Ask("window.appSettled()");
        }
        await Undo(window);
        await Until(10, async () => await Text(title) != "two");
        await Task.Delay(500);
        await window.Ask("window.appSettled()");                  // a second step would have come by now
        var once = await Text(title);
        Say("Ctrl+Z is one step back, and the page's own", once == "one" && !window.Press(Key.Z, ModifierKeys.Control), once);
        await Undo(window);
        await Until(10, async () => await Text(title) == before);

        foreach (var (key, tab) in new[] { (Key.D2, "compare"), (Key.D3, "figure"), (Key.D1, "edit") })
            Say($"Ctrl+{key.ToString()[1]} shows {tab}", window.Press(key, ModifierKeys.Control) && await Until(10, async () => await Text("document.querySelector('#tabs input:checked').value") == tab));
        Say("Zoom In", await window.Send("in"));
        Say("an unknown command is refused", !await window.Send("nonsense"));
        var last = await Text("[...document.querySelectorAll('#list button')].at(-1).dataset.file") ?? "";
        Say("a spectrum opened from Explorer", await window.Send("open", last), last);
        var home = App.Home(Path.Combine(window.Folder!, last.Replace('/', '\\')));
        Say("a sorted spectrum belongs to the folder above", home.Folder.Equals(window.Folder, StringComparison.OrdinalIgnoreCase) && home.File == last, home.File);

        var own = await Text("(async () => { const r = await fetch('/api/picture?file=' + encodeURIComponent(document.querySelector('#list button').dataset.file) + '&as=svg', {method: 'POST', headers: {'Content-Type': 'application/octet-stream'}, body: '<?xml version=\"1.0\" encoding=\"UTF-8\"?><svg xmlns=\"http://www.w3.org/2000/svg\"/>'}); const told = await r.json(); return told.files?.[0]?.name ?? told.error })()") ?? "no answer";
        File.WriteAllText(Path.Combine(window.Folder!, "..", "irspec-check-outside.svg"), "<svg/>");
        foreach (var (name, right) in new[] { (own, true), ("../irspec-check-outside.svg", false), (@"\\\\192.0.2.1\\x\\y.svg", false) })
        {
            Opened.Clear();
            await window.Ask($"(() => {{ const a = document.createElement('a'); a.href = '/made?id=x&n=0&file=' + encodeURIComponent('{name}'); a.target = '_blank'; document.body.append(a); a.click(); a.remove() }})()");
            await Until(right ? 5 : 0.7, () => Opened.Count > 0);
            Say(right ? "a link to an export opens the file" : "a link out of the folder opens nothing", Opened.Count == (right ? 1 : 0), name);
        }
        File.Delete(Path.Combine(window.Folder!, "..", "irspec-check-outside.svg"));

        var asked = 0;
        window.Page!.GetDevToolsProtocolEventReceiver("Page.fileChooserOpened").DevToolsProtocolEventReceived += (_, _) => asked++;
        await window.Page.CallDevToolsProtocolMethodAsync("Page.enable", "{}");
        await window.Page.CallDevToolsProtocolMethodAsync("Page.setInterceptFileChooserDialog", "{\"enabled\": true}");
        await window.Send("add");
        Say("Add Files asks for files", await Until(3, () => asked == 1));
        await window.Ask("location.href = 'https://example.com/'; 0");
        await Task.Delay(500);
        Say("the page cannot leave", window.Page.Source.StartsWith("http://127.0.0.1:"));
        if (Option("--picture") is { } to) Say("a picture", Picture(window, to), to);

        await window.Ask("window.appSettled = () => new Promise(() => {}); 0");         // a page that hangs must not hold the window
        window.Close();
        Say("closing the window ends irspec", await Until(Settings.StopTimeout.TotalSeconds * 2 + 5, () => !server.IsRunning && FolderWindow.All.Count == 0));
    }

    /// <summary>The page follows Windows by itself; here it is told what `--dark` or `--light` says (the profile's own setting has no effect on a private one).</summary>
    internal static Task Emulate(Microsoft.Web.WebView2.Core.CoreWebView2 page) => page.CallDevToolsProtocolMethodAsync("Emulation.setEmulatedMedia",
        Json.Write(new { features = new[] { new { name = "prefers-color-scheme", value = Theme.Dark ? "dark" : "light" } } }));

    /// <summary>The key as the browser gets it.</summary>
    private static async Task Undo(FolderWindow window)
    {
        foreach (var type in new[] { "rawKeyDown", "keyUp" })
            await window.Page!.CallDevToolsProtocolMethodAsync("Input.dispatchKeyEvent", Json.Write(new { type, modifiers = 2, key = "z", code = "KeyZ", windowsVirtualKeyCode = 90 }));
    }

    private static bool Picture(FolderWindow window, string to)
    {
        var handle = new WindowInteropHelper(window).Handle;
        WindowFrame.GetWindowRect(handle, out var at);
        nint screen = GetDC(0), memory = CreateCompatibleDC(screen), bitmap = CreateCompatibleBitmap(screen, at.Right - at.Left, at.Bottom - at.Top), old = SelectObject(memory, bitmap);
        try
        {
            if (!PrintWindow(handle, memory, 2)) return false;      // PW_RENDERFULLCONTENT: with the page, which Windows draws apart
            SelectObject(memory, old);
            // Windows does not draw WPF's part of a window that lies on no screen, so that part is drawn once more over it.
            var part = window.HasPage ? window.Bar : (FrameworkElement)window.Content;
            var scale = VisualTreeHelper.GetDpi(window).PixelsPerDip;
            var corner = part.PointToScreen(new Point());
            var sheet = new DrawingVisual();
            using (var draw = sheet.RenderOpen())
            {
                var whole = Imaging.CreateBitmapSourceFromHBitmap(bitmap, IntPtr.Zero, Int32Rect.Empty, null);
                var room = new Rect((corner.X - at.Left) / scale, (corner.Y - at.Top) / scale, part.ActualWidth, part.ActualHeight);
                draw.DrawImage(whole, new Rect(0, 0, whole.PixelWidth / scale, whole.PixelHeight / scale));
                draw.DrawRectangle(window.Background, null, room);
                draw.DrawRectangle(new VisualBrush(part) { Stretch = Stretch.None }, null, room);
            }
            var drawn = new RenderTargetBitmap(at.Right - at.Left, at.Bottom - at.Top, 96 * scale, 96 * scale, PixelFormats.Pbgra32);
            drawn.Render(sheet);
            var picture = new PngBitmapEncoder { Frames = { BitmapFrame.Create(drawn) } };
            using var file = File.Create(to);
            picture.Save(file);
            return true;
        }
        finally { DeleteObject(bitmap); DeleteDC(memory); _ = ReleaseDC(0, screen); }
    }

    [DllImport("kernel32.dll")] private static extern bool AttachConsole(int process);
    [DllImport("user32.dll")] private static extern bool PrintWindow(nint window, nint to, uint how);
    [DllImport("user32.dll")] private static extern nint GetDC(nint window);
    [DllImport("user32.dll")] private static extern int ReleaseDC(nint window, nint dc);
    [DllImport("gdi32.dll")] private static extern nint CreateCompatibleDC(nint dc);
    [DllImport("gdi32.dll")] private static extern nint CreateCompatibleBitmap(nint dc, int width, int height);
    [DllImport("gdi32.dll")] private static extern nint SelectObject(nint dc, nint thing);
    [DllImport("gdi32.dll")] private static extern bool DeleteObject(nint thing);
    [DllImport("gdi32.dll")] private static extern bool DeleteDC(nint dc);
}
