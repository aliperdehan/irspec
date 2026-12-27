using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Interop;
using System.Windows.Media;
using Microsoft.Win32;

namespace IrspecWin;

/// <summary>Light or dark, as Windows' setting for apps says; the page follows the same setting.</summary>
internal static class Theme
{
    internal static bool Dark => Check.Has("--dark") || !Check.Has("--light") &&
        Registry.GetValue(@"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "AppsUseLightTheme", 1) is 0;

    internal static void Apply()
    {
        var dark = Dark;
        void Set(string name, string light, string night) =>
            Application.Current.Resources[name] = new SolidColorBrush((Color)ColorConverter.ConvertFromString(dark ? night : light));
        Set("Side", "#F5F2EF", "#1B1817");
        Set("Text", "#1D1A19", "#F2EDEA");
        Set("Soft", "#6F6967", "#A59C98");
        Set("Line", "#D9D3CF", "#4D4643");
        Set("Card", "#FFFFFF", "#2C2725");
        Set("Hover", "#E6E1DD", "#3A3431");
        foreach (Window window in Application.Current.Windows) Frame(window);
    }

    /// <summary>The edge that Windows draws round the window, and a title bar where Windows draws that too.</summary>
    internal static void Frame(Window window)
    {
        var dark = Dark ? 1 : 0;
        var handle = new WindowInteropHelper(window).Handle;
        if (handle != IntPtr.Zero) DwmSetWindowAttribute(handle, 20, ref dark, sizeof(int));      // DWMWA_USE_IMMERSIVE_DARK_MODE
    }

    [DllImport("dwmapi.dll")]
    private static extern int DwmSetWindowAttribute(nint window, int attribute, ref int value, int size);
}
