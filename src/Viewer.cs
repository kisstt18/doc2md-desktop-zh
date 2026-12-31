using System;
using System.IO;
using System.Text;
using System.Windows;
using System.Windows.Input;
using System.Windows.Controls;
using System.Windows.Media;

internal partial class Desktop {
    static readonly string Guide =
        "添加文件\r\n把一个或多个文件拖到窗口，或按 Ctrl+O 选择。列表里的 × 和“清空列表”只移除记录。\r\n\r\n"+
        "保存与预览\r\n默认在原文件旁生成同名 .md 文件。可点“更改位置”统一保存。遇到同名文件时会依次添加 (1)、(2) 等序号。按 Ctrl+Enter 开始转换，完成后点“预览”查看 Markdown 源文、复制或定位文件。\r\n\r\n"+
        "性能与内存\r\n在转换前点击“CPU 上限”调整当前窗口的引擎用量。默认 20%，程序会记住选择。整批结束后空闲 60 秒，引擎自动退出，文件列表和预览保留。再次转换时引擎会自动启动。\r\n\r\n"+
        "支持的文件\r\n文字　"+Job.FormatList("word")+"\r\n表格　"+Job.FormatList("sheet")+
        "\r\n演示　"+Job.FormatList("slides")+"\r\n版式　"+Job.FormatList("fixed")+
        "\r\n其他　"+Job.FormatList("other")+"\r\n\r\n"+
        "图片和视频\r\n"+Job.FormatList("media")+"。生成的 Markdown 引用原文件，请保留原文件的位置。提取图片或扫描件中的文字需先做 OCR。\r\n\r\n"+
        "识别范围\r\n在本机提取文字与表格，不上传文档，不运行宏。加密文件请先解锁。公式、复杂表格和分栏顺序可能需要手动校对。";
    string currentFile;
    string copyText;
    void InitializeViewer(){
        Inspect=ShowItem;
        ButtonFor("Help").Click+=delegate{ShowHelp();};
        ButtonFor("Dismiss").Click+=delegate{ClosePane();};
        ButtonFor("Reveal").Click+=delegate{if(currentFile!=null)Locate(currentFile);};
        ButtonFor("Copy").Click+=delegate{
            if(currentFile==null){ClosePane();return;}
            try{
                Clipboard.SetText(copyText,TextDataFormat.UnicodeText);
                ButtonFor("Copy").Content="已复制";
            }catch(Exception){ButtonFor("Copy").Content="请重试";}
        };
        Window.PreviewKeyDown+=delegate(object sender,KeyEventArgs e) {
            if(ModalOpen && e.Key==Key.Escape){e.Handled=true;ClosePane();}
            if(!ModalOpen && e.Key==Key.F1){e.Handled=true;ShowHelp();}
        };
        files.MouseDoubleClick+=delegate(object sender,MouseButtonEventArgs e){
            if(ModalOpen)return;
            var element=e.OriginalSource as DependencyObject;
            while(element!=null && !(element is ListBoxItem)){
                if(element is Button || !(element is Visual))return;
                element=VisualTreeHelper.GetParent(element);
            }
            if(element!=null)ShowItem((Job)((ListBoxItem)element).DataContext);
        };
    }
    void ClosePane(){
        ShowPart("Modal",false);
        Get<Grid>("Workspace").IsEnabled=true;
        Get<TextBox>("Body").Text="";
        currentFile=null;
        copyText=null;
        if(jobs.Count>0)files.Focus();else Window.Focus();
    }
    void ShowHelp(){
        Pane("使用说明",Guide,"Doc2MD 1.2   ·   Microsoft MarkItDown 及本地办公文档解析组件",null,false);
    }
    void ShowItem(Job item){
        if(item==null)return;
        if(item.State==Stage.Failed){
            Pane("转换失败",item.FileName+"\r\n\r\n"+item.Error+"\r\n\r\n请根据提示处理后，点击“重试失败项”。若需要重新选择文件，可先从列表移除该项。","未改动原文件",null,false);
        } else if(item.State==Stage.Saved){
            try {
                const int limit=120000;
                var buffer=new char[limit+1];
                int length;
                using(var reader=new StreamReader(item.Result,Encoding.UTF8,true)){
                    length=reader.ReadBlock(buffer,0,buffer.Length);
                }
                bool more=length>limit;
                string text=new string(buffer,0,Math.Min(limit,length));
                Pane(Path.GetFileName(item.Result),text,more?"仅预览前 12 万字，完整内容已保存":"Markdown 源文   ·   UTF-8",item.Result,more);
            }catch(Exception){
                Pane("无法预览","请检查生成的文件是否已被移动、删除或占用。",item.Result,null,false);
            }
        }
    }
    void Pane(string title,string content,string footnote,string path,bool partial){
        currentFile=path;
        copyText=content;
        Get<Grid>("Workspace").IsEnabled=false;
        Label("Caption").Text=title;
        Label("Caption").ToolTip=path??title;
        Label("Footnote").Text=footnote;
        Label("Footnote").ToolTip=path??footnote;
        var body=Get<TextBox>("Body");
        body.FontFamily=path!=null?new FontFamily("Consolas,Microsoft YaHei UI"):Window.FontFamily;
        body.Text=content;
        ButtonFor("Copy").Content=path==null?"知道了":partial?"复制预览":"复制全文";
        ShowPart("Reveal",path!=null);
        ShowPart("Modal",true);
        body.Select(0,0);
        body.ScrollToHome();
        body.Focus();
    }
}
