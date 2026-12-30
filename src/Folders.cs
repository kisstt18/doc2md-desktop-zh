using System;
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Interop;

internal static class Folders {
    [ComImport, Guid("DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7")]
    class FileOpenDialog {}

    [ComImport,Guid("42f85136-db7e-439c-85f1-e4075d135fc8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IFileDialog {
        [PreserveSig] int Show(IntPtr parent);
        void SetFileTypes(uint n,IntPtr filters);
        void SetFileTypeIndex(uint index);
        void GetFileTypeIndex(out uint index);
        void Advise(IntPtr events,out uint cookie);
        void Unadvise(uint cookie);
        void SetOptions(uint options);
        void GetOptions(out uint options);
        void SetDefaultFolder(IShellItem folder);
        void SetFolder(IShellItem folder);
        void GetFolder(out IShellItem folder);
        void GetCurrentSelection(out IShellItem item);
        void SetFileName([MarshalAs(UnmanagedType.LPWStr)] string text);
        void GetFileName(out IntPtr name);
        void SetTitle([MarshalAs(UnmanagedType.LPWStr)] string text);
        void SetOkButtonLabel([MarshalAs(UnmanagedType.LPWStr)] string text);
        void SetFileNameLabel([MarshalAs(UnmanagedType.LPWStr)] string text);
        void GetResult(out IShellItem result);
    }
    [ComImport,Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IShellItem {
        void BindToHandler(IntPtr context,ref Guid id,ref Guid iid,out IntPtr target);
        void GetParent(out IShellItem parent);
        void GetDisplayName(uint type,[MarshalAs(UnmanagedType.LPWStr)] out string name);
    }
    public static string Pick(Window window) {
        var picker=(IFileDialog)new FileOpenDialog();
        IShellItem item=null;
        try{
            uint options;picker.GetOptions(out options);
            picker.SetOptions(options|0x20|0x40|0x800|0x2000000);
            picker.SetTitle("选择 Markdown 保存位置");
            picker.SetOkButtonLabel("选择文件夹");
            int hr=picker.Show(new WindowInteropHelper(window).Handle);
            if(hr==unchecked((int)0x800704C7))return null;
            Marshal.ThrowExceptionForHR(hr);
            picker.GetResult(out item);
            string path;item.GetDisplayName(0x80058000,out path);
            return path;
        } finally {
            if(item!=null)Marshal.ReleaseComObject(item);
            Marshal.ReleaseComObject(picker);
        }
    }
}
