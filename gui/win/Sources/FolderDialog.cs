using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Interop;

namespace IrspecWin;

/// <summary>Windows' own dialog for folders, which .NET Framework has no class for.</summary>
internal static class FolderDialog
{
    /// <summary>The folders that were chosen; none when the dialog was cancelled.</summary>
    internal static string[] Ask(Window owner, string title)
    {
        var dialog = (IFileOpenDialog)new FileOpenDialog();
        dialog.GetOptions(out var options);
        dialog.SetOptions(options | 0x20 | 0x40 | 0x200);        // FOS_PICKFOLDERS, FOS_FORCEFILESYSTEM, FOS_ALLOWMULTISELECT
        dialog.SetTitle(title);
        if (dialog.Show(new WindowInteropHelper(owner).Handle) != 0) return [];
        dialog.GetResults(out var chosen);
        chosen.GetCount(out var count);
        var folders = new string[count];
        for (var i = 0; i < count; i++)
        {
            chosen.GetItemAt(i, out var item);
            item.GetDisplayName(0x80058000, out folders[i]);     // SIGDN_FILESYSPATH
        }
        return folders;
    }

    [ComImport, Guid("DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7")]
    private class FileOpenDialog;

    // The order is the interface's own: a member that is not used still has to stand in its place.
    [ComImport, Guid("D57C7288-D4AD-4768-BE02-9D969532D960"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IFileOpenDialog
    {
        [PreserveSig] int Show(nint owner);
        void SetFileTypes(int count, nint types);
        void SetFileTypeIndex(int index);
        void GetFileTypeIndex(out int index);
        void Advise(nint events, out int cookie);
        void Unadvise(int cookie);
        void SetOptions(uint options);
        void GetOptions(out uint options);
        void SetDefaultFolder(IShellItem folder);
        void SetFolder(IShellItem folder);
        void GetFolder(out IShellItem folder);
        void GetCurrentSelection(out IShellItem item);
        void SetFileName([MarshalAs(UnmanagedType.LPWStr)] string name);
        void GetFileName([MarshalAs(UnmanagedType.LPWStr)] out string name);
        void SetTitle([MarshalAs(UnmanagedType.LPWStr)] string title);
        void SetOkButtonLabel([MarshalAs(UnmanagedType.LPWStr)] string text);
        void SetFileNameLabel([MarshalAs(UnmanagedType.LPWStr)] string text);
        void GetResult(out IShellItem item);
        void AddPlace(IShellItem item, int where);
        void SetDefaultExtension([MarshalAs(UnmanagedType.LPWStr)] string extension);
        void Close(int result);
        void SetClientGuid(ref Guid id);
        void ClearClientData();
        void SetFilter(nint filter);
        void GetResults(out IShellItemArray items);
        void GetSelectedItems(out IShellItemArray items);
    }

    [ComImport, Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IShellItem
    {
        void BindToHandler(nint context, ref Guid handler, ref Guid id, out nint result);
        void GetParent(out IShellItem parent);
        void GetDisplayName(uint kind, [MarshalAs(UnmanagedType.LPWStr)] out string name);
        void GetAttributes(uint mask, out uint attributes);
        void Compare(IShellItem other, uint hint, out int order);
    }

    [ComImport, Guid("B63EA76D-1F85-456F-A19C-48159EFA858B"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IShellItemArray
    {
        void BindToHandler(nint context, ref Guid handler, ref Guid id, out nint result);
        void GetPropertyStore(int flags, ref Guid id, out nint store);
        void GetPropertyDescriptionList(nint key, ref Guid id, out nint list);
        void GetAttributes(int how, uint mask, out uint attributes);
        void GetCount(out int count);
        void GetItemAt(int index, out IShellItem item);
        void EnumItems(out nint items);
    }
}
