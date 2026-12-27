using System.Diagnostics;
using System.IO;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Input;

namespace IrspecWin;

/// <summary>The menus and their keys. A command of the page goes by the page's name for it (`window.appCommand`).</summary>
public partial class FolderWindow
{
    private const ModifierKeys Ctrl = ModifierKeys.Control, CtrlShift = ModifierKeys.Control | ModifierKeys.Shift;
    private readonly Dictionary<(Key, ModifierKeys), Action> _keys = [];

    private void MakeMenus()
    {
        var recent = Item("Open _Recent", null);
        recent.Items.Add(new MenuItem());        // it has something in it, else it would not open
        recent.SubmenuOpened += (_, _) => FillRecent(recent);
        Menu("_File",
            Item("_Open Folder…", AskFolder, "Ctrl+O", (Key.O, Ctrl)), recent, new Separator(),
            PageItem("_Add Files…", "add", "Ctrl+Shift+O", (Key.O, CtrlShift)),
            PageItem("_Export…", "export", "Ctrl+E", (Key.E, Ctrl)),
            Item("_Show in Explorer", () => OwnFile.Show(Folder!), () => Folder is not null), new Separator(),
            Item("_Command…", AskCommand), new Separator(),
            Item("C_lose Window", Close, "Ctrl+W", (Key.W, Ctrl)),
            Item("E_xit", App.Leave));
        // The page has the keys of Undo and Redo itself: one press must be one step.
        Menu("_Edit", PageItem("_Undo", "undo", "Ctrl+Z"), PageItem("_Redo", "redo", "Ctrl+Y"));
        Menu("_View",
            PageItem("_Edit", "edit", "Ctrl+1", (Key.D1, Ctrl), (Key.NumPad1, Ctrl)),
            PageItem("_Compare", "compare", "Ctrl+2", (Key.D2, Ctrl), (Key.NumPad2, Ctrl)),
            PageItem("_Figure", "figure", "Ctrl+3", (Key.D3, Ctrl), (Key.NumPad3, Ctrl)), new Separator(),
            PageItem("Zoom _In", "in", "Ctrl++", (Key.OemPlus, Ctrl), (Key.OemPlus, CtrlShift), (Key.Add, Ctrl)),
            PageItem("Zoom _Out", "out", "Ctrl+−", (Key.OemMinus, Ctrl), (Key.Subtract, Ctrl)),
            PageItem("_Whole Spectrum", "whole", "Ctrl+0", (Key.D0, Ctrl), (Key.NumPad0, Ctrl)));
        Menu("_Help",
            Item("irspec _Help", () => OpenWeb("https://github.com/aliperdehan/irspec#in-a-window-irspec-gui"), "F1", (Key.F1, ModifierKeys.None)),
            Item("_About irspec", () => MessageBox.Show(this, $"irspec {typeof(App).Assembly.GetName().Version?.ToString(3)}\n\nIt shows the page of the irspec that this command starts:\n{Settings.Command}", "About irspec")));
    }

    private void Menu(string title, params Control[] items)
    {
        var menu = new MenuItem { Header = title };
        foreach (var item in items) menu.Items.Add(item);
        menu.SubmenuOpened += (_, _) => { foreach (var item in items) if (item.Tag is Func<bool> can) item.IsEnabled = can(); };
        Menus.Items.Add(menu);
    }

    private MenuItem Item(string title, Action? action, string shown = "", params (Key, ModifierKeys)[] keys) => Item(title, action, null, shown, keys);

    private MenuItem Item(string title, Action? action, Func<bool>? of, string shown = "", params (Key, ModifierKeys)[] keys)
    {
        var item = new MenuItem { Header = title, InputGestureText = shown, Tag = of };
        AutomationProperties.SetName(item, title.Replace("_", ""));
        if (action is not null) item.Click += (_, _) => action();
        foreach (var key in keys) _keys[key] = action!;
        return item;
    }

    private MenuItem PageItem(string title, string name, string shown, params (Key, ModifierKeys)[] keys) =>
        Item(title, () => _ = Send(name), () => HasPage, shown, keys);

    /// <summary>A key goes here before the page sees it; true: it was one of the menus'.</summary>
    internal bool Press(Key key, ModifierKeys with)
    {
        if (!_keys.TryGetValue((key, with), out var action)) return false;
        Dispatcher.BeginInvoke(action);          // not within the key's own message: a dialog would hold the page
        return true;
    }

    private static void FillRecent(MenuItem menu)
    {
        menu.Items.Clear();
        foreach (var folder in Settings.Recent)
        {
            var item = new MenuItem { Header = folder.Replace("_", "__") };
            item.Click += (_, _) =>
            {
                if (Directory.Exists(folder)) { Open(folder); return; }
                Settings.Recent = [.. Settings.Recent.Where(f => f != folder)];
                MessageBox.Show($"“{folder}” is not there any more.", "irspec");
            };
            menu.Items.Add(item);
        }
        if (menu.Items.Count > 0) menu.Items.Add(new Separator());
        var clear = new MenuItem { Header = "_Clear the List", IsEnabled = menu.Items.Count > 0 };
        clear.Click += (_, _) => Settings.Recent = [];
        menu.Items.Add(clear);
    }

    private void AskFolder()
    {
        if (FolderDialog.Ask(this, "Choose a folder of spectra") is { Length: > 0 } folders) App.Open(folders);
    }

    private void AskCommand()
    {
        var field = new TextBox { Text = Settings.Command, Padding = new Thickness(6), Margin = new Thickness(0, 12, 0, 16) };
        field.SetResourceReference(BackgroundProperty, "Card");
        field.SetResourceReference(ForegroundProperty, "Text");
        field.SetResourceReference(TextBox.CaretBrushProperty, "Text");
        AutomationProperties.SetName(field, "The command that starts irspec");
        var save = new Button { Content = "Save", IsDefault = true, Style = (Style)FindResource("PlainButton") };
        var cancel = new Button { Content = "Cancel", IsCancel = true, Style = (Style)FindResource("PlainButton") };
        var dialog = new Window
        {
            Owner = this, Title = "The command that starts irspec", Width = 460, SizeToContent = SizeToContent.Height, ResizeMode = ResizeMode.NoResize,
            WindowStartupLocation = WindowStartupLocation.CenterOwner, ShowInTaskbar = false, FontFamily = FontFamily, FontSize = FontSize,
            Content = new StackPanel
            {
                Margin = new Thickness(20),
                Children =
                {
                    new TextBlock { Text = "As you would type it in a terminal, for example  irspec  or  py -m irspec.  Windows that are open keep the one they were started with.", TextWrapping = TextWrapping.Wrap },
                    field,
                    new StackPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Right, Children = { save, cancel } },
                },
            },
        };
        dialog.SetResourceReference(BackgroundProperty, "Side");
        dialog.SetResourceReference(ForegroundProperty, "Text");
        dialog.SourceInitialized += (_, _) => Theme.Frame(dialog);
        dialog.Loaded += (_, _) => { field.Focus(); field.SelectAll(); };
        save.Click += (_, _) => dialog.DialogResult = true;
        if (dialog.ShowDialog() != true) return;
        Settings.Command = field.Text.Trim();
        foreach (var window in All.ToArray()) if (window.Failure is not null) window.TryAgain();
    }
}
