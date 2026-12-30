using System;
using System.IO;
using System.Linq;
using System.Diagnostics;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;

internal partial class Desktop {
    Engine worker;
    bool closed;
    public void SetFolder(string folder){if(!busy){output=folder;Refresh();}}
    void InitializeActions(){
        ButtonFor("Browse").Click+=delegate{
            try{
                var folder=Folders.Pick(Window);
                if(!String.IsNullOrWhiteSpace(folder))SetFolder(folder);
            }catch(Exception){Note("无法打开文件夹选择器，请重试。","\uE7BA");}
        };
        ButtonFor("Reset").Click+=delegate{SetFolder("");};
        ButtonFor("Run").Click+=async delegate{await RunBatch();};
        Window.PreviewKeyDown+=async delegate(object sender,KeyEventArgs e) {
            if(!ModalOpen && e.Key==Key.Enter && Keyboard.Modifiers==ModifierKeys.Control && !busy && ButtonFor("Run").IsEnabled){
                e.Handled=true;await RunBatch();
            }
        };
        Window.Closing+=delegate(object sender,System.ComponentModel.CancelEventArgs e){
            if(busy && MessageBox.Show(Window,"有文件正在转换。要停止并退出吗？已保存的结果会保留。","Doc2MD",MessageBoxButton.YesNo,MessageBoxImage.Question,MessageBoxResult.No)!=MessageBoxResult.Yes){e.Cancel=true;return;}
            closed=true;
            if(worker!=null)worker.Dispose();
        };
    }
    void Locate(string filename){
        try{
            if(!File.Exists(filename))throw new FileNotFoundException();
            Process.Start(new ProcessStartInfo{
                FileName=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows),"explorer.exe"),
                Arguments="/select,\""+filename+"\"",UseShellExecute=false});
        }catch(Exception){
            MessageBox.Show(Window,"未能定位该文件。请检查转换结果是否已移动或删除。","Doc2MD");
        }
    }
    async Task RunBatch(){
        if(busy){
            stopping=true;
            if(worker!=null)worker.Dispose();
            worker=null;
            Refresh();return;
        }
        var work=jobs.Where(j=>j.State==Stage.Ready).ToList();
        if(work.Count==0)work=jobs.Where(j=>j.State==Stage.Failed).ToList();
        if(work.Count==0){
            var selected=files.SelectedItem as Job ?? jobs.LastOrDefault();
            if(selected!=null)Locate(selected.Result);
            return;
        }
        busy=true;stopping=false;
        foreach(var j in jobs)j.Lock(true);
        foreach(var j in work)j.Set(Stage.Ready);
        Refresh();
        var progress=Get<ProgressBar>("Progress");
        progress.Maximum=work.Count;progress.Value=0;
        if(worker==null)worker=new Engine();
        var engine=worker;
        int completed=0;
        try{
            foreach(var item in work){
                if(stopping||closed)break;
                item.Set(Stage.Working);
                files.ScrollIntoView(item);
                Note(String.Format("正在转换 {0} / {1}    {2}",completed+1,work.Count,item.FileName),"\uE895");
                progress.IsIndeterminate=completed==0;
                Response result=await Task.Run(()=>engine.Convert(item.Source, output));
                if(closed)return;
                if(stopping&&!result.ok){item.Set(Stage.Ready);break;}
                item.Set(result.ok?Stage.Saved:Stage.Failed,result.ok?result.path:result.error);
                completed++;
                progress.IsIndeterminate=false;
                progress.Value=completed;
            }
        } finally {
            if(!closed){
                busy=false;
                progress.IsIndeterminate=false;
                foreach(var j in jobs)j.Lock(false);
                Refresh();
                if(stopping && completed<work.Count)Note("已停止，剩余 "+(work.Count-completed)+" 个文件可继续转换。","\uE946");
            }
        }
    }
}
