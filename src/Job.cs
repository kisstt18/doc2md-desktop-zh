using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Web.Script.Serialization;
using System.ComponentModel;
using System.Windows;
using System.Collections.Generic;

enum Stage { Ready, Working, Saved, Failed }

sealed class Job : INotifyPropertyChanged {
    // The same manifest is embedded in the window and read by the Python worker.
    static readonly Dictionary<string,string[]> Groups;
    static readonly Dictionary<string,string> Types=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
    static Job() {
        using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("formats.json"))
        using(var reader=new StreamReader(stream)){
            var formats=new JavaScriptSerializer().Deserialize<Dictionary<string,Dictionary<string,string[]>>>(reader.ReadToEnd());
            Groups=formats.ToDictionary(pair=>pair.Key,pair=>pair.Value.Values.SelectMany(x=>x).ToArray());
        }
        foreach(var group in Groups)
            foreach(var ext in group.Value) Types.Add(ext,group.Key);
    }
    static string Pattern(IEnumerable<string> types) {
        return String.Join(";",types.Select(x=>"*."+x));
    }
    public static string FileFilter {get{
        return "支持的文档|"+Pattern(Types.Keys)+
            "|Word 和 WPS 文字|"+Pattern(Groups["word"])+
            "|Excel 和 WPS 表格|"+Pattern(Groups["sheet"])+
            "|PowerPoint 和 WPS 演示|"+Pattern(Groups["slides"])+
            "|版式文档|"+Pattern(Groups["fixed"])+
            "|网页、邮件和文本|"+Pattern(Groups["other"])+
            "|图片和视频（引用原文件）|"+Pattern(Groups["media"])+
            "|所有文件|*.*";
    }}
    public static string FormatList(string group) {
        return String.Join("、",Groups[group]).ToUpperInvariant();
    }
    public static bool Accept(string name) {
        return Types.ContainsKey(Path.GetExtension(name).TrimStart('.'));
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
    public bool Media {get; private set;}
    public Stage State {get; private set;}
    public bool Removable {get; private set;}
    public Job(FileInfo file) {
        Source=file.FullName; FileName=file.Name;
        Ext=file.Extension.TrimStart('.').ToUpperInvariant();
        if(Ext=="IPYNB") Ext="NB";
        long n=file.Length;
        Size = n < 1024 ? n+" B" : n<1024*1024 ? (n/1024d).ToString("0.#")+" KB" : (n/(1024d*1024)).ToString("0.#")+" MB";
        string group;
        Types.TryGetValue(file.Extension.TrimStart('.'),out group);
        Media=group=="media";
        switch(group){
            case "fixed":Color="#B13C32";Tint="#FCE9E6";break;
            case "word":Color="#2F5FAA";Tint="#E5EEFC";break;
            case "slides":Color="#A84C21";Tint="#FDEBDE";break;
            case "sheet":Color="#1A734E";Tint="#DDF3E8";break;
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
        if(Media) return Size+"    ·    生成引用原文件的 Markdown 链接";
        return Size+"    ·    "+ShortPath(Path.GetDirectoryName(Source));
    }}
    public string Hint {get{return Result??Error??Source;}}
    public string SubColor {get{return State==Stage.Failed?"#A34832":"#667872";}}
    public string Status {get{return new[]{"等待转换","转换中",Media?"已引用":"已完成","转换失败"}[(int)State];}}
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
