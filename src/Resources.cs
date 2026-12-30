using System;
using System.IO;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Threading;

internal partial class Desktop {
    static readonly int[] CpuChoices={10,20,30,50,0};
    int cpuPercent=20;
    readonly DispatcherTimer idleTimer=new DispatcherTimer(DispatcherPriority.Normal);

    void InitializeResources(string settingsPath,TimeSpan idleDelay) {
        // All transitions run on the dispatcher, including starting a new batch.
        idleTimer.Interval=idleDelay;
        idleTimer.Tick+=delegate{
            idleTimer.Stop();
            if(!busy && !closed)ReleaseWorker();
        };
        try {
            int saved;
            if(File.Exists(settingsPath) && int.TryParse(File.ReadAllText(settingsPath),out saved)
                && Array.IndexOf(CpuChoices,saved)>=0)cpuPercent=saved;
        } catch(IOException) {} catch(UnauthorizedAccessException) {}

        var button=ButtonFor("CpuLimit");
        var menu=new ContextMenu{PlacementTarget=button,Placement=PlacementMode.Top,
            FontFamily=Window.FontFamily,FontSize=14};
        button.ContextMenu=menu;
        foreach(int rate in CpuChoices) {
            string name=rate==0?"不限制":rate+"%"+(rate==20?"（默认）":"");
            var item=new MenuItem{Header=name,Tag=rate,MinWidth=145,Height=34};
            menu.Items.Add(item);
            item.Click+=delegate {
                if(busy || closed || rate==cpuPercent)return;
                ReleaseWorker();
                cpuPercent=rate;
                RefreshLimit();
                try {
                    Directory.CreateDirectory(Path.GetDirectoryName(settingsPath));
                    File.WriteAllText(settingsPath,rate.ToString());
                } catch(IOException) { SettingsWarning(); }
                  catch(UnauthorizedAccessException) { SettingsWarning(); }
            };
        }
        button.Click+=delegate{menu.IsOpen=true;};
        RefreshLimit();
    }

    void EngineState(string text,string tip) {
        Label("EngineStatus").Text=text;
        Label("EngineStatus").ToolTip=tip;
    }

    Engine BeginConversion() {
        idleTimer.Stop();
        if(worker==null)worker=new Engine(cpuPercent);
        EngineState("本机转换中","当前批次结束后才开始计算空闲时间。");
        return worker;
    }

    void FinishConversion() {
        if(worker==null || !worker.IsRunning) {
            ReleaseWorker();
            return;
        }
        EngineState("引擎待机","空闲 60 秒后释放引擎内存。再次转换时自动启动。");
        idleTimer.Start();
    }

    void ReleaseWorker() {
        idleTimer.Stop();
        if(worker==null)return;
        worker.Dispose();
        worker=null;
        if(!closed)EngineState("内存已释放","转换引擎已退出。保留文件列表和预览，下次转换时自动启动。");
    }

    void SettingsWarning(){
        Note("当前上限已生效，但未能保存到下次启动。","\uE7BA");
    }

    void RefreshLimit(){
        var button=ButtonFor("CpuLimit");
        string value=cpuPercent==0?"不限制":cpuPercent+"%";
        Label("CpuValue").Text=value;
        AutomationProperties.SetName(button,"CPU 上限 "+value);
        foreach(MenuItem item in button.ContextMenu.Items)
            item.IsChecked=(int)item.Tag==cpuPercent;
    }
}
