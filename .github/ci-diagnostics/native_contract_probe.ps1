param([Parameter(Mandatory)][string]$Dir)
$ErrorActionPreference = 'Stop'
$Dir = (Resolve-Path -LiteralPath $Dir).Path
Write-Host "ISOLATED_NATIVE_CONTRACT_OBSERVATIONS os=$([Environment]::OSVersion.Version) image=$env:ImageVersion; exact pinned supplier, no complete runtime qualification"
foreach ($name in 'altstack_contract_test.exe','retained_socket_fork_test.exe') {
    if (-not (Test-Path -LiteralPath (Join-Path $Dir $name) -PathType Leaf)) { throw "Missing pinned fixture $name" }
}
$overall = 0
& (Join-Path $Dir 'retained_socket_fork_test.exe') *> retained-socket-unobserved.log
$socketCode = $LASTEXITCODE
Get-Content retained-socket-unobserved.log
Write-Host "UNOBSERVED retained-socket exit=$socketCode"
if ($socketCode) { $overall = 1 }
& (Join-Path $Dir 'altstack_contract_test.exe') overflow *> altstack-unobserved.log
$stackCode = $LASTEXITCODE
Get-Content altstack-unobserved.log
Write-Host "UNOBSERVED altstack-overflow exit=$stackCode"
if ($stackCode) { $overall = 1 }
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
public static class OwnedNativeExceptionProbe {
 [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Unicode)] struct Startup {
  public uint cb; public string reserved,desktop,title; public uint x,y,cx,cy,xc,yc,fill,flags;
  public ushort show,reserved2; public IntPtr reserved3,input,output,error;
 }
 [StructLayout(LayoutKind.Sequential)] struct Process { public IntPtr process,thread; public uint pid,tid; }
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)] static extern bool CreateProcessW(string app,StringBuilder cmd,IntPtr pa,IntPtr ta,bool inherit,uint flags,IntPtr env,string cwd,ref Startup startup,out Process process);
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool WaitForDebugEvent(IntPtr value,uint timeout);
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool ContinueDebugEvent(uint pid,uint tid,uint status);
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool GetThreadContext(IntPtr thread,IntPtr context);
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool TerminateProcess(IntPtr process,uint code);
 [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr value);
 public static int Run(string image) {
  Startup si=new Startup();si.cb=(uint)Marshal.SizeOf(typeof(Startup)); Process child;
  if(!CreateProcessW(image,new StringBuilder("\""+image+"\" overflow"),IntPtr.Zero,IntPtr.Zero,false,0x08000002,IntPtr.Zero,Path.GetDirectoryName(image),ref si,out child))throw new System.ComponentModel.Win32Exception();
  IntPtr ev=Marshal.AllocHGlobal(176), raw=Marshal.AllocHGlobal(1248);
  IntPtr context=new IntPtr((raw.ToInt64()+15)&~15L);
  var threads=new Dictionary<uint,IntPtr>();var clock=Stopwatch.StartNew();bool exited=false;int code=-1,records=0;bool killed=false;
  try {
   while(clock.ElapsedMilliseconds<65000) {
    if(!killed&&clock.ElapsedMilliseconds>60000){TerminateProcess(child.process,1460);killed=true;}
    if(!WaitForDebugEvent(ev,100)){if(Marshal.GetLastWin32Error()!=121)throw new System.ComponentModel.Win32Exception();continue;}
    uint kind=(uint)Marshal.ReadInt32(ev,0),pid=(uint)Marshal.ReadInt32(ev,4),tid=(uint)Marshal.ReadInt32(ev,8),status=0x10002;
    if(kind==3){threads[tid]=Marshal.ReadIntPtr(ev,32);IntPtr file=Marshal.ReadIntPtr(ev,16);if(file!=IntPtr.Zero)CloseHandle(file);Console.WriteLine("OBSERVED image-base=0x{0:x}",Marshal.ReadIntPtr(ev,40).ToInt64());}
    if(kind==2)threads[tid]=Marshal.ReadIntPtr(ev,16);
    if(kind==6){IntPtr file=Marshal.ReadIntPtr(ev,16);if(file!=IntPtr.Zero)CloseHandle(file);}
    if(kind==1){
     uint exception=(uint)Marshal.ReadInt32(ev,16),count=(uint)Marshal.ReadInt32(ev,40);status=exception==0x80000003?0x10002u:0x80010001u;
     if((exception==0xc00000fd||exception==0xc0000005)&&records++<64){
      long sp=0,pc=0;IntPtr thread;
      if(threads.TryGetValue(tid,out thread)){Marshal.WriteInt32(context,48,0x100001);if(GetThreadContext(thread,context)){sp=Marshal.ReadInt64(context,152);pc=Marshal.ReadInt64(context,248);}}
      Console.WriteLine("OBSERVED exception=0x{0:x8} first={1} parameters={2} info0=0x{3:x} info1=0x{4:x} rsp=0x{5:x} rip=0x{6:x}",exception,Marshal.ReadInt32(ev,168),count,count>0?Marshal.ReadInt64(ev,48):0,count>1?Marshal.ReadInt64(ev,56):0,sp,pc);
     }
    }
    if(kind==4)threads.Remove(tid);
    if(kind==5){code=Marshal.ReadInt32(ev,16);exited=true;}
    if(!ContinueDebugEvent(pid,tid,status))throw new System.ComponentModel.Win32Exception();
    if(exited)break;
   }
   if(!exited)throw new TimeoutException("Owned diagnostic process did not exit within its original observation bound");
   return code;
  }finally{if(!exited)TerminateProcess(child.process,1460);CloseHandle(child.thread);CloseHandle(child.process);Marshal.FreeHGlobal(ev);Marshal.FreeHGlobal(raw);}
 }
}
'@
$observedCode = [OwnedNativeExceptionProbe]::Run((Join-Path $Dir 'altstack_contract_test.exe'))
Write-Host "OBSERVER_ONLY altstack-overflow exit=$observedCode; debugger timing is separate from the unobserved control"
if ($observedCode) { $overall = 1 }
exit $overall
