using System;
using System.IO;
using System.Linq;
using System.ComponentModel;
using System.Windows;
using System.Collections.Generic;

enum Stage { Ready, Working, Saved, Failed }

sealed class Job : INotifyPropertyChanged {
    public const string Types="pdf docx xlsx xls pptx html htm csv txt json xml epub msg ipynb";
    public static readonly string Pattern=String.Join(";",Types.Split(' ').Select(x=>"*."+x));
    public static bool Accept(string name) {
        return Types.Split(' ').Contains(Path.GetExtension(name).TrimStart('.'),StringComparer.OrdinalIgnoreCase);
    }
    public static string ShortPath(string path){
        if(String.IsNullOrEmpty(path) || path.Length<=44)return path;
        var home=Path.GetPathRoot(path);
        var tail=Path.GetFileName(path);
        string parent=Path.GetFileName(Path.GetDirectoryName(path));
        if((parent+tail).Length<32)tail=Path.Combine(parent,tail);
        return Path.Combine(home,"…",tail);
    }
    public string Source {get; private set;}
    public string Result {get; private set;}
    public string FileName {get; private set;}
    public string Ext {get; private set;}
    public string Color {get; private set;}
    public string Tint {get; private set;}
    public string Size {get; private set;}
    public string Error {get; private set;}
    public Stage State {get; private set;}
    public bool Removable {get; private set;}
    public Job(FileInfo file) {
        Source=file.FullName; FileName=file.Name;
        Ext=file.Extension.TrimStart('.').ToUpperInvariant();
        if(Ext=="IPYNB") Ext="NB";
        long n=file.Length;
        Size = n < 1024 ? n+" B" : n<1024*1024 ? (n/1024d).ToString("0.#")+" KB" : (n/(1024d*1024)).ToString("0.#")+" MB";
        switch(Ext){
            case "PDF": Color="#B13C32";Tint="#FCE9E6";break;
            case "DOCX":Color="#2F5FAA";Tint="#E5EEFC";break;
            case "PPTX":Color="#A84C21";Tint="#FDEBDE";break;
            case "XLS":case "XLSX":case "CSV":Color="#1A734E";Tint="#DDF3E8";break;
            default:Color="#4C607A";Tint="#EAF0F6";break;
        }
        Removable=true;
    }
    public void Set(Stage stage,string info=null){
        State=stage;
        Error=stage==Stage.Failed ? info : null;
        Result=stage==Stage.Saved ? info : null;
        Changed();
    }
    public void Lock(bool value){Removable=!value;Changed();}
    public string Detail {get{
        if(State==Stage.Failed) return Error;
        if(State==Stage.Saved) return Size+"   →   "+Path.GetFileName(Result);
        return Size+"    ·    "+ShortPath(Path.GetDirectoryName(Source));
    }}
    public string Hint {get{return Result??Error??Source;}}
    public string SubColor {get{return State==Stage.Failed?"#A34832":"#667872";}}
    public string Status {get{return new[]{"等待转换","转换中","已完成","转换失败"}[(int)State];}}
    public string Symbol {get{return new[]{"\uE823","\uE895","\uE73E","\uE7BA"}[(int)State];}}
    public string StatusColor {get{return new[]{"#61736D","#17619A","#08715B","#B1492A"}[(int)State];}}
    public string InspectLabel {get{return State==Stage.Failed?"原因":"预览";}}
    public Visibility InspectVisibility {get{return State==Stage.Saved||State==Stage.Failed ? Visibility.Visible: Visibility.Collapsed;}}
    public event PropertyChangedEventHandler PropertyChanged;
    void Changed(){
        var handler=PropertyChanged;
        if(handler!=null)handler(this,new PropertyChangedEventArgs(""));
    }
    public override string ToString(){return FileName+"  "+Status;}
}
