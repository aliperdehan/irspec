using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Windows;
using System.Windows.Input;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.Wpf;

namespace IrspecWin;

/// <summary>The window of one folder: the page of its `irspec gui`, or the reason why there is none. Without a folder it asks for one.</summary>
public partial class FolderWindow : Window
{
    internal static readonly List<FolderWindow> All = [];
    internal static bool Leaving;                // the program ends: every window has been asked already

    internal string? Folder { get; }
    internal Server? Server { get; private set; }
    internal CoreWebView2? Page { get; private set; }
    internal bool HasPage { get; private set; }
    internal string? Failure { get; private set; }
    private WebView2? _web;
    private Uri? _address;
    private string? _first;                      // a spectrum to show once the page is there
    private bool _settled, _asking, _gone;

    /// <summary>The window that shows <paramref name="folder"/> already, else a new one.</summary>
    internal static FolderWindow Open(string? folder, string? file = null)
    {
        var window = All.FirstOrDefault(w => string.Equals(w.Folder, folder, StringComparison.OrdinalIgnoreCase));
        var empty = All.FirstOrDefault(w => w.Folder is null);
        var made = window is null;
        window ??= new FolderWindow(folder);
        if (file is not null) window.ShowFile(file);
        if (made) window.Show();
        if (!Check.Wanted)
        {
            window.Front();
            if (folder is not null) Settings.Remember(folder);
        }
        if (empty is not null && empty != window) empty.Close();
        return window;
    }

    private FolderWindow(string? folder)
    {
        Folder = folder;
        InitializeComponent();
        if (folder is not null) Title = Path.GetFileName(folder) is { Length: > 0 } name ? name : folder;
        MakeMenus();
        PutInPlace();
        var frame = new WindowFrame(this, Bar, MaximiseButton);
        SourceInitialized += (_, _) => { frame.Attach(); Theme.Frame(this); };
        StateChanged += (_, _) => MaximiseButton.Content = WindowState == WindowState.Maximized ? "\uE923" : "\uE922";
        MinimiseButton.Click += (_, _) => SystemCommands.MinimizeWindow(this);
        CloseButton.Click += (_, _) => Close();
        FolderButton.Click += (_, _) => AskFolder();
        AgainButton.Click += (_, _) => TryAgain();
        CommandButton.Click += (_, _) => AskCommand();
        PreviewKeyDown += (_, e) => e.Handled = Press(e.Key == Key.System ? e.SystemKey : e.Key, Keyboard.Modifiers);
        Activated += (_, _) => { if (HasPage) _web?.Focus(); };
        // Files that are dropped on the page are the page's; here only while there is none.
        Place.DragOver += (_, e) => { e.Effects = e.Data.GetDataPresent(DataFormats.FileDrop) ? DragDropEffects.Link : DragDropEffects.None; e.Handled = true; };
        Place.Drop += (_, e) => { if (e.Data.GetData(DataFormats.FileDrop) is string[] paths) App.Open(paths); };
        All.Add(this);
        if (folder is null) Tell("Open a folder of spectra, or drop one here.", FolderButton);
        else Loaded += (_, _) => Start();
    }

    private void PutInPlace()
    {
        if (Check.Wanted) { (Left, Top, ShowInTaskbar, ShowActivated) = (-5000, 0, false, false); return; }
        var area = SystemParameters.WorkArea;
        var place = Settings.Place;
        if (All.LastOrDefault() is { WindowState: WindowState.Normal } last) place = [last.Left + 28, last.Top + 28, last.Width, last.Height, 0];
        if (place.Length != 5 || place.Any(n => double.IsNaN(n) || double.IsInfinity(n))) place = [area.Left + (area.Width - Width) / 2, area.Top + (area.Height - Height) / 2, Width, Height, 0];
        Width = Clamp(place[2], MinWidth, Math.Max(MinWidth, SystemParameters.VirtualScreenWidth));
        Height = Clamp(place[3], MinHeight, Math.Max(MinHeight, SystemParameters.VirtualScreenHeight));
        // The bar must stay within reach, also when the screen that the window was on is gone.
        Left = Clamp(place[0], SystemParameters.VirtualScreenLeft + 100 - Width, SystemParameters.VirtualScreenLeft + SystemParameters.VirtualScreenWidth - 100);
        Top = Clamp(place[1], SystemParameters.VirtualScreenTop, SystemParameters.VirtualScreenTop + SystemParameters.VirtualScreenHeight - 60);
        if (place[4] == 1) WindowState = WindowState.Maximized;
    }

    private static double Clamp(double value, double least, double most) => Math.Max(least, Math.Min(value, most));

    internal void Front()
    {
        if (WindowState == WindowState.Minimized) SystemCommands.RestoreWindow(this);
        Activate();
    }

    // ---- irspec and its page

    private static Task<CoreWebView2Environment>? _environment;

    private async void Start()
    {
        HasPage = false;
        Failure = null;
        Tell("Starting irspec…");
        var server = new Server();
        Server = server;
        server.Ended += () => Dispatcher.BeginInvoke(() => { if (Server == server && !_gone) Fail("irspec has stopped. What was changed is saved."); });
        try
        {
            var starting = server.Start(Folder!, Settings.Command);
            var web = await NewPage();
            _address = await starting;
            if (_gone || Server != server) return;
            web.CoreWebView2.Navigate(_address.AbsoluteUri);
        }
        catch (Server.Failure why) { if (!_gone && Server == server) Fail(why.Message); }
        catch (WebView2RuntimeNotFoundException)
        {
            _ = server.Stop();
            Fail("The window needs Microsoft Edge WebView2, which Windows 11 and most Windows 10 computers have.\n\nInstall the “Evergreen” runtime from  developer.microsoft.com/microsoft-edge/webview2  and try again.");
        }
        catch (Exception e) when (!_gone) { _ = server.Stop(); Fail(e.Message); }
        catch (Exception) { }                    // the window was closed meanwhile
    }

    /// <summary>A new one for each start: one whose browser has died cannot be used again.</summary>
    private async Task<WebView2> NewPage()
    {
        if (_web is not null) { Place.Children.Remove(_web); _web.Dispose(); }
        Page = null;
        var web = _web = new WebView2 { Visibility = Visibility.Hidden, DefaultBackgroundColor = Theme.Dark ? System.Drawing.Color.FromArgb(0x14, 0x12, 0x11) : System.Drawing.Color.White };
        Place.Children.Add(web);
        if (_environment is null or { IsFaulted: true }) _environment = CoreWebView2Environment.CreateAsync(null, Settings.WebFolder);
        var environment = await _environment;
        var options = environment.CreateCoreWebView2ControllerOptions();
        options.IsInPrivateModeEnabled = true;                    // the key's cookie is of no use to anyone after this window
        await web.EnsureCoreWebView2Async(environment, options);
        var page = Page = web.CoreWebView2;
        var settings = page.Settings;
        settings.IsZoomControlEnabled = settings.IsPinchZoomEnabled = settings.IsStatusBarEnabled = settings.AreDevToolsEnabled = false;
        settings.AreBrowserAcceleratorKeysEnabled = settings.IsGeneralAutofillEnabled = settings.IsPasswordAutosaveEnabled = false;
        if (Check.Wanted) await Check.Emulate(page);
        page.NavigationStarting += (_, e) =>
        {
            if (IsOwn(e.Uri)) return;
            e.Cancel = true;
            if (e.IsUserInitiated) OpenWeb(e.Uri);
        };
        // The links to exported files ask for a window of their own; here the file opens in its program.
        page.NewWindowRequested += (_, e) =>
        {
            e.Handled = true;
            if (Made(e.Uri) is { } file) { if (Check.Wanted) Check.Opened.Add(file); else OwnFile.Open(file); }
            else if (!IsOwn(e.Uri)) OpenWeb(e.Uri);
        };
        page.PermissionRequested += (_, e) => { e.State = CoreWebView2PermissionState.Deny; e.Handled = true; };
        page.ContextMenuRequested += (_, e) =>                     // for the text of a field; Reload, Back and Save as have no use here
        {
            for (var i = e.MenuItems.Count - 1; i >= 0; i--)
                if (e.MenuItems[i].Name is not ("undo" or "redo" or "cut" or "copy" or "paste" or "selectAll")) e.MenuItems.RemoveAt(i);
            if (e.MenuItems.Count == 0) e.Handled = true;
        };
        page.NavigationCompleted += async (_, e) => { if (web == _web) await Arrived(e); };
        page.ProcessFailed += (_, e) => Dispatcher.BeginInvoke(() =>
        {
            if (web != _web || _gone) return;
            if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.RenderProcessExited) { HasPage = false; page.Reload(); }
            else if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.BrowserProcessExited) { _ = Server?.Stop(); Fail("The page has stopped. What was changed is saved."); }
        });
        return web;
    }

    private async Task Arrived(CoreWebView2NavigationCompletedEventArgs e)
    {
        if (_gone || Failure is not null || HasPage || _web is not { } web) return;
        if (!e.IsSuccess)
        {
            if (e.WebErrorStatus != CoreWebView2WebErrorStatus.OperationCanceled) Fail($"The page did not open ({e.WebErrorStatus}).");
            return;
        }
        // the page has its folder only after its first answer
        await Ask("(async () => { while (!document.querySelector('#folder')?.textContent) await new Promise(done => setTimeout(done, 50)); return true })()");
        if (_gone || Failure is not null || web != _web) return;
        HasPage = true;
        Notice.Visibility = Visibility.Collapsed;
        web.Visibility = Visibility.Visible;
        if (IsActive) web.Focus();
        if (_first is { } file) { _first = null; await Send("open", file); }
    }

    private void TryAgain() { _ = Server?.Stop(); Start(); }

    private void Fail(string why) { HasPage = false; Failure = why; Tell(why, AgainButton, CommandButton); }

    private void Tell(string text, params UIElement[] choices)
    {
        Message.Text = text;
        foreach (UIElement button in Choices.Children) button.Visibility = choices.Contains(button) ? Visibility.Visible : Visibility.Collapsed;
        Notice.Visibility = Visibility.Visible;
        if (_web is not null) _web.Visibility = Visibility.Hidden;
    }

    /// <summary>What an expression of the page comes to, a promise waited for (WebView2's own ExecuteScriptAsync does not wait); null when it fails.</summary>
    internal async Task<object?> Ask(string expression)
    {
        if (Page is not { } page) return null;
        try
        {
            // userGesture: without one the page may not open the dialog for files
            var told = await page.CallDevToolsProtocolMethodAsync("Runtime.evaluate",
                Json.Write(new { expression, awaitPromise = true, returnByValue = true, userGesture = true }));
            var answer = Json.Read(told);
            return Json.Of(answer, "exceptionDetails") is null ? Json.Of(Json.Of(answer, "result"), "value") : null;
        }
        catch (Exception e) when (e is System.Runtime.InteropServices.COMException or InvalidOperationException or ObjectDisposedException) { return null; }
    }

    /// <summary>One of the page's commands (`window.appCommand`); the answer is whether there was something to do it to.</summary>
    internal async Task<bool> Send(string name, string? file = null) =>
        HasPage && await Ask($"window.appCommand({Json.Write(name)}, {Json.Write(file)})") is true;

    private void ShowFile(string file) { if (HasPage) _ = Send("open", file); else _first = file; }

    private bool IsOwn(string uri) => _address is { } own && Uri.TryCreate(uri, UriKind.Absolute, out var url) && url.Scheme == "http" && url.Authority == own.Authority;

    private static void OpenWeb(string uri)
    {
        if (!Check.Wanted && Uri.TryCreate(uri, UriKind.Absolute, out var url) && url.Scheme is "http" or "https") Process.Start(new ProcessStartInfo(url.AbsoluteUri) { UseShellExecute = true });
    }

    /// <summary>The file of the folder that a link of the page names; null for anything outside the folder.</summary>
    private string? Made(string uri)
    {
        if (!IsOwn(uri) || new Uri(uri) is not { AbsolutePath: "/made" } url) return null;
        var name = url.Query.TrimStart('?').Split('&').FirstOrDefault(p => p.StartsWith("file="));
        return name is null ? null : OwnFile.Inside(Folder!, Uri.UnescapeDataString(name.Substring(5)));
    }

    // ---- closing

    /// <summary>Saves what is still on its way and asks when an export is running; true: the window may go. A page that does not answer
    /// within `stopTimeout` cannot hold it.</summary>
    internal async Task<bool> Settle()
    {
        if (!HasPage) return true;
        var asked = Ask("window.appSettled()");
        if (await Task.WhenAny(asked, Task.Delay(Settings.StopTimeout)) != asked || await asked is not true) return true;
        return MessageBox.Show(this, $"irspec is still exporting “{Title}”. Closing stops it. Some files may be written already.\n\nStop and close?",
            "irspec", MessageBoxButton.YesNo, MessageBoxImage.Question, MessageBoxResult.No) == MessageBoxResult.Yes;
    }

    protected override async void OnClosing(CancelEventArgs e)
    {
        base.OnClosing(e);
        if (_settled || Leaving || !HasPage) return;
        e.Cancel = true;
        if (_asking) return;
        _asking = true;
        _settled = await Settle();
        _asking = false;
        if (_settled) Close();
    }

    protected override void OnClosed(EventArgs e)
    {
        base.OnClosed(e);
        _gone = true;
        All.Remove(this);
        if (!Check.Wanted && Folder is not null)
        {
            var place = RestoreBounds;
            if (!place.IsEmpty) Settings.Place = [place.Left, place.Top, place.Width, place.Height, WindowState == WindowState.Maximized ? 1 : 0];
        }
        _web?.Dispose();
        App.Closed(this, Server?.Stop() ?? Task.CompletedTask);
    }
}
