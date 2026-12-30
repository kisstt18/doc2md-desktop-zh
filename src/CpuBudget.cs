using System;
using System.ComponentModel;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

// Constrain just the worker process, leaving the WPF dispatcher free.
internal static class CpuBudget {
    const int JobObjectCpuRateControlInformation = 15;
    const uint Enable = 0x1;
    const uint HardCap = 0x4;

    [StructLayout(LayoutKind.Sequential)]
    struct RateControl {
        public uint Flags;
        public uint Rate;
    }

    [DllImport("kernel32.dll", EntryPoint="CreateJobObjectW", SetLastError=true)]
    static extern SafeFileHandle CreateJobObject(IntPtr security, IntPtr name);

    [DllImport("kernel32.dll", SetLastError=true)]
    static extern bool SetInformationJobObject(SafeFileHandle job, int kind,
        ref RateControl settings, int length);

    [DllImport("kernel32.dll", SetLastError=true)]
    static extern bool AssignProcessToJobObject(SafeFileHandle job, IntPtr process);

    // Use the largest whole number of processors that fits in the budget.
    // For a sub-processor budget or multiple groups, use the Windows rate cap.
    static bool LimitParallelism(Process process,int percent) {
        int count=Environment.ProcessorCount*percent/100;
        if(count<1 || Environment.ProcessorCount>64)return false;
        ulong mask=unchecked((ulong)process.ProcessorAffinity.ToInt64());
        var allowed=new List<int>();
        for(int bit=0;bit<64;bit++) {
            if((mask & (1UL<<bit))!=0)allowed.Add(bit);
        }
        if(allowed.Count==0)return false;
        if(count>=allowed.Count)return true;
        ulong selected=0;
        for(int i=0;i<count;i++)
            selected|=1UL<<allowed[i*allowed.Count/count];
        process.ProcessorAffinity=new IntPtr(unchecked((long)selected));
        return true;
    }

    public static SafeFileHandle Attach(Process process, int percent) {
        if(percent==0)return null;
        if(percent<1 || percent>100)throw new ArgumentOutOfRangeException("percent");
        // Stacking both mechanisms can throttle the already restricted pool again.
        try {
            if(LimitParallelism(process,percent))return null;
        } catch(Win32Exception) { /* Try a job when affinity is unavailable. */ }
        var job=CreateJobObject(IntPtr.Zero,IntPtr.Zero);
        try {
            if(job.IsInvalid)throw new Win32Exception(Marshal.GetLastWin32Error());
            // CpuRate is expressed in hundredths of a percent.
            var limit=new RateControl{Flags=Enable|HardCap, Rate=(uint)(percent*100)};
            if(!SetInformationJobObject(job,JobObjectCpuRateControlInformation,
                    ref limit,Marshal.SizeOf(limit)) ||
               !AssignProcessToJobObject(job,process.Handle))
                throw new Win32Exception(Marshal.GetLastWin32Error());
            return job;
        } catch {
            job.Dispose();
            throw;
        }
    }
}
