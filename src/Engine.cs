using System;
using System.IO;
using System.Text;
using System.Diagnostics;
using System.Web.Script.Serialization;
using Microsoft.Win32.SafeHandles;

sealed class Response {
    public bool ok {get;set;}
    public string path {get;set;}
    public string error {get;set;}
}

sealed class Engine : IDisposable {
    static readonly Encoding Utf8 = new UTF8Encoding(false);
    readonly JavaScriptSerializer protocol=new JavaScriptSerializer();
    readonly object sync=new object();
    readonly int cpuPercent;
    SafeFileHandle cpuJob;
    Process child;
    bool disposed;
    public Engine(int cpuPercent) { this.cpuPercent=cpuPercent; }
    public bool IsRunning {
        get { lock(sync) { return child!=null && !child.HasExited; } }
    }
    // Resolve dependencies relative to this build, independent of system Python.
    public static string EngineDirectory {
        get { return Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "engine"); }
    }
    Process Open(){
        lock(sync) {
            if(disposed)throw new ObjectDisposedException("Engine");
            if(child!=null && !child.HasExited)return child;
            if(child!=null)CloseChild();
            var dir=EngineDirectory;
            var path=Path.Combine(dir,"python.exe");
            if(!File.Exists(path)|| !File.Exists(Path.Combine(dir,"convert.py")))
                throw new FileNotFoundException();
            var info = new ProcessStartInfo(path, "-I -B -X utf8 -u convert.py"){
                UseShellExecute=false, WorkingDirectory=dir, CreateNoWindow=true,
                RedirectStandardInput=true, RedirectStandardOutput=true, RedirectStandardError=true,
                StandardOutputEncoding=Utf8, StandardErrorEncoding=Utf8
            };
            // Never interpret file names as shell commands. Only JSON goes over the pipe.
            child=Process.Start(info);
            // Do not send a document until Windows has applied the selected limit.
            try {
                cpuJob=CpuBudget.Attach(child,cpuPercent);
            } catch(System.ComponentModel.Win32Exception ex) {
                CloseChild();
                throw new CpuLimitException(ex.NativeErrorCode);
            }
            child.ErrorDataReceived+=delegate(object sender,DataReceivedEventArgs e){
#if CHECK
                if(e.Data!=null)Console.Error.WriteLine(e.Data);
#endif
            };
            child.BeginErrorReadLine();
            return child;
        }
    }
    public Response Convert(string path,string outputFolder){
        try{
            var process=Open();
            var request=protocol.Serialize(new{source=path,output=outputFolder});
            byte[] bytes=Utf8.GetBytes(request+"\n");
            Stream input=process.StandardInput.BaseStream;
            input.Write(bytes,0,bytes.Length);
            input.Flush();
            string reply=process.StandardOutput.ReadLine();
            if(String.IsNullOrEmpty(reply))throw new IOException();
            var result=protocol.Deserialize<Response>(reply);
            if(result==null || (result.ok&&!File.Exists(result.path)))throw new IOException();
            return result;
        } catch(CpuLimitException exc) {
            return new Response{error=exc.Message};
        } catch(FileNotFoundException) {
            return new Response{error="未找到转换组件，请保留程序旁的 engine 文件夹或重新运行 build.ps1。"};
        } catch(Exception exc) {
#if CHECK
            if(!disposed)Console.Error.WriteLine(exc);
#else
            System.Diagnostics.Debug.WriteLine(exc.Message);
#endif
            CloseChild();
            return new Response{error="转换引擎已中断，请重试。若问题持续，请检查安装文件是否完整。"};
        }
    }
    void CloseChild(){
        lock(sync) {
            if(child==null)return;
            try{ if(!child.HasExited)child.Kill(); }catch(InvalidOperationException){}catch(System.ComponentModel.Win32Exception){}
            child.Dispose();child=null;
            if(cpuJob!=null){cpuJob.Dispose();cpuJob=null;}
        }
    }
    public void Dispose(){
        lock(sync){disposed=true;CloseChild();}
    }
    sealed class CpuLimitException : Exception {
        public CpuLimitException(int code) : base("Windows 无法设置 CPU 上限（错误 "+code+"）。可改为“不限制”后重试。") {}
    }
}
