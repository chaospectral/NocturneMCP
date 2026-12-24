# UI Automation worker for the RMIM Scaler adapter. JSON lines on stdin -> JSON lines on stdout.
# Works only inside the window it was given; never moves the mouse, never uses fixed screen coordinates by itself.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
[Console]::InputEncoding = New-Object Text.UTF8Encoding($false)
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing
Add-Type -ReferencedAssemblies System.Drawing @'
using System; using System.Text; using System.Runtime.InteropServices; using System.Collections.Generic;
public class SW {
 public struct POINT { public int X, Y; } public struct RECT { public int L, T, R, B; }
 public delegate bool EP(IntPtr h, IntPtr l);
 [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
 [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr SendMessageTimeout(IntPtr h, uint m, IntPtr w, string l, uint f, uint t, out IntPtr r);
 [DllImport("user32.dll", EntryPoint="SendMessageTimeoutW")] public static extern IntPtr SendInt(IntPtr h, uint m, IntPtr w, IntPtr l, uint f, uint t, out IntPtr r);
 [DllImport("user32.dll", EntryPoint="SendMessageTimeoutW", CharSet=CharSet.Unicode)] public static extern IntPtr GetText(IntPtr h, uint m, IntPtr w, StringBuilder l, uint f, uint t, out IntPtr r);
 [DllImport("user32.dll")] public static extern bool ScreenToClient(IntPtr h, ref POINT p);
 [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
 [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
 [DllImport("user32.dll")] public static extern IntPtr MonitorFromPoint(POINT p, uint f);
 [DllImport("user32.dll")] public static extern IntPtr MonitorFromWindow(IntPtr h, uint f);
 [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint f);
 [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
 [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
 [DllImport("user32.dll")] public static extern IntPtr GetDlgItem(IntPtr h, int id);
 [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint p);
 [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr h);
 [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
 [DllImport("user32.dll")] public static extern int GetDpiForWindow(IntPtr h);
 [DllImport("user32.dll")] public static extern IntPtr GetAncestor(IntPtr h, uint f);
 [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint a, uint b, bool f);
 [DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
 [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
 [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
 [DllImport("user32.dll")] public static extern bool EnumWindows(EP e, IntPtr l);
 [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
 // Windows grants the change of the active window reliably only when both threads are attached (measured with Cubase 16)
 public static bool Front(IntPtr h) { uint p; uint a = GetWindowThreadProcessId(GetForegroundWindow(), out p), t = GetWindowThreadProcessId(h, out p), me = GetCurrentThreadId();
   bool x = AttachThreadInput(me, a, true), y = t != a && AttachThreadInput(me, t, true);
   try { BringWindowToTop(h); SetForegroundWindow(h); } finally { if (y) AttachThreadInput(me, t, false); if (x) AttachThreadInput(me, a, false); }
   return GetForegroundWindow() == h; }
 public static List<string[]> Wins(uint pid) { return Wins(pid, true); }
 public static List<string[]> Wins(uint pid, bool visible) { var o = new List<string[]>(); EnumWindows((h, l) => { uint p; GetWindowThreadProcessId(h, out p);
   if (p == pid && IsWindowVisible(h) == visible) { var c = new StringBuilder(200); var t = new StringBuilder(300); GetClassName(h, c, 200); GetWindowText(h, t, 300);
     RECT r; GetWindowRect(h, out r); o.Add(new string[] { h.ToInt64().ToString(), c.ToString(), t.ToString(), (r.R - r.L).ToString(), (r.B - r.T).ToString() }); } return true; }, IntPtr.Zero); return o; }
}
'@
[void][SW]::SetProcessDPIAware()
$AE = [System.Windows.Automation.AutomationElement]; $TS = [System.Windows.Automation.TreeScope]; $CT = [System.Windows.Automation.ControlType]
$ANCHOR = "Open Scaler's Export window"
$script:pidT = 0; $script:root = [IntPtr]::Zero; $script:surface = [IntPtr]::Zero; $script:back = [IntPtr]::Zero; $script:ptrOld = $null; $script:ptrNew = $null
function New-Cond($prop, $v) { New-Object System.Windows.Automation.PropertyCondition($prop, $v) }
function Get-Root { if (-not [SW]::IsWindow($script:root)) { throw 'LOST: the Scaler window is gone' }; $AE::FromHandle($script:root) }
function Find-All($a) {
  $c = @(); if ($a.help) { $c += (New-Cond $AE::HelpTextProperty $a.help) }; if ($a.name) { $c += (New-Cond $AE::NameProperty $a.name) }
  if ($a.type) { $c += (New-Cond $AE::ControlTypeProperty ($CT::($a.type))) }
  if ($c.Count -eq 0) { throw 'find needs help, name or type' }
  $cond = if ($c.Count -eq 1) { $c[0] } else { New-Object System.Windows.Automation.AndCondition([System.Windows.Automation.Condition[]]$c) }
  , @((Get-Root).FindAll($TS::Descendants, $cond))
}
function Get-Pat($e, $p) { $o = $null; if ($e.TryGetCurrentPattern($p::Pattern, [ref]$o)) { $o } else { $null } }
function Read-El($e) {
  $c = $e.Current; $r = $c.BoundingRectangle; $d = [ordered]@{ type = ($c.ControlType.ProgrammaticName -replace 'ControlType\.', ''); name = $c.Name; help = $c.HelpText }
  if (-not $r.IsEmpty) { $d.rect = @([int]$r.X, [int]$r.Y, [int]$r.Width, [int]$r.Height) }
  $v = Get-Pat $e ([System.Windows.Automation.ValuePattern]); if ($v) { $d.value = $v.Current.Value }
  $t = Get-Pat $e ([System.Windows.Automation.TogglePattern]); if ($t) { $d.on = ($t.Current.ToggleState -eq 'On') }
  $d
}
function Pick($a) { $all = Find-All $a; $n = [int]($a.nth); if ($all.Count -le $n) { throw "NOTFOUND: $($a.help)$($a.name) #$n" }; $all[$n] }
function Set-Target($h, $p, $force) {
  $script:pidT = [int]$p; $script:root = [IntPtr][long]$h
  $e = (Get-Root).FindFirst($TS::Descendants, (New-Cond $AE::HelpTextProperty $ANCHOR)); if (-not $e) { if ($force) { $script:surface = $script:root; return }; throw 'NOTFOUND: no Scaler interface in this window' }
  $w = [System.Windows.Automation.TreeWalker]::ControlViewWalker; $s = $script:root; $x = $e
  while ($x) { if ($x.Current.NativeWindowHandle -ne 0) { $s = [IntPtr]$x.Current.NativeWindowHandle; break }; $x = $w.GetParent($x) }
  $script:surface = $s
}
# The project itself may be called 'Scaler ...'; the plug-in window never carries the title of the main window
function Test-MainTitle($t) { $t -match 'Cubase|REAPER' -and ($t -notmatch 'Scaler' -or $t -match '^Cubase \w+ Project - | - REAPER v?\d') }
function Show-Root {
  # Cubase hides its plug-in windows while another program is active; they come back with its main window
  if ([SW]::IsWindowVisible($script:root)) { return $true }
  $m = [SW]::Wins([uint32]$script:pidT) | Where-Object { Test-MainTitle $_[2] } | Sort-Object { -[int]$_[3] } | Select-Object -First 1
  if (-not $m) { return $false }
  for ($i = 0; $i -lt 40 -and -not [SW]::IsWindowVisible($script:root); $i++) { if ($i % 10 -eq 0) { [void][SW]::Front([IntPtr][long]$m[0]) }; Start-Sleep -Milliseconds 50 }
  [SW]::IsWindowVisible($script:root)
}
function Do-Op($q) {
  $a = $q.args
  switch ($q.op) {
    'ping' { @{ ok = $true } }
    'list' {
      $out = @(); $blocked = @(); $hidden = @()
      foreach ($p in Get-Process | Where-Object { $_.ProcessName -match $a.processes }) {
        foreach ($w in [SW]::Wins([uint32]$p.Id)) {
          if ([int]$w[3] -lt 300 -or [int]$w[4] -lt 200 -or $w[1] -eq '#32770') { continue }
          $isMain = $p.ProcessName -match 'Cubase|reaper' -and (Test-MainTitle $w[2])
          if ($isMain -and -not $a.deep) { continue }  # the host's main window is huge and is not a plug-in window
          try { $r = $AE::FromHandle([IntPtr][long]$w[0]); $e = $r.FindFirst($TS::Descendants, (New-Cond $AE::HelpTextProperty $ANCHOR)) } catch { $e = $null }
          if ($e) { $out += , @{ pid = $p.Id; process = $p.ProcessName; hwnd = [long]$w[0]; title = $w[2]; size = @([int]$w[3], [int]$w[4]); dpi = [SW]::GetDpiForWindow([IntPtr][long]$w[0]); iconic = [SW]::IsIconic([IntPtr][long]$w[0]); file = $p.Path } }
          elseif ($w[2] -match 'Scaler') { $blocked += , @{ pid = $p.Id; process = $p.ProcessName; hwnd = [long]$w[0]; title = $w[2] } }
        }
      }
      foreach ($p in Get-Process | Where-Object { $_.ProcessName -match $a.processes -and $_.ProcessName -match 'Cubase|reaper' }) {
        foreach ($w in [SW]::Wins([uint32]$p.Id, $false)) {
          if ($w[2] -match 'Scaler' -and -not (Test-MainTitle $w[2]) -and [int]$w[3] -ge 300 -and [int]$w[4] -ge 200) { $hidden += , @{ pid = $p.Id; process = $p.ProcessName; hwnd = [long]$w[0]; title = $w[2]; size = @([int]$w[3], [int]$w[4]); iconic = $false; hidden = $true; file = $p.Path } }
        }
      }
      $hosts = @(Get-Process | Where-Object { $_.ProcessName -match $a.processes } | ForEach-Object { @{ pid = $_.Id; process = $_.ProcessName; title = $_.MainWindowTitle } })
      @{ instances = @($out); hosts = $hosts; blocked = @($blocked); hidden = @($hidden) }
    }
    'target' { Set-Target $a.hwnd $a.pid $a.force; $r = New-Object SW+RECT; [void][SW]::GetWindowRect($script:root, [ref]$r); @{ surface = $script:surface.ToInt64(); size = @(($r.R - $r.L), ($r.B - $r.T)) } }
    'alive' { $p = 0; [void][SW]::GetWindowThreadProcessId($script:root, [ref]$p); @{ alive = ([SW]::IsWindow($script:root) -and $p -eq $script:pidT); iconic = [SW]::IsIconic($script:root) } }
    'tree' {
      $cr = New-Object System.Windows.Automation.CacheRequest
      foreach ($p in $AE::NameProperty, $AE::HelpTextProperty, $AE::ControlTypeProperty, $AE::BoundingRectangleProperty, [System.Windows.Automation.ValuePattern]::ValueProperty, [System.Windows.Automation.TogglePattern]::ToggleStateProperty) { $cr.Add($p) }
      $s = $cr.Activate(); try { $all = (Get-Root).FindAll($TS::Descendants, [System.Windows.Automation.Condition]::TrueCondition) } finally { $s.Dispose() }
      $o = New-Object Collections.ArrayList
      foreach ($e in $all) {
        $c = $e.Cached; if (-not $c.Name -and -not $c.HelpText) { continue }; $r = $c.BoundingRectangle
        $d = @{ type = ($c.ControlType.ProgrammaticName -replace 'ControlType\.', ''); name = $c.Name; help = $c.HelpText }
        if (-not $r.IsEmpty) { $d.rect = @([int]$r.X, [int]$r.Y, [int]$r.Width, [int]$r.Height) }
        $v = $e.GetCachedPropertyValue([System.Windows.Automation.ValuePattern]::ValueProperty, $true); if ($v -is [string]) { $d.value = $v }
        $t = $e.GetCachedPropertyValue([System.Windows.Automation.TogglePattern]::ToggleStateProperty, $true); if ($t -is [System.Windows.Automation.ToggleState]) { $d.on = ($t -eq 'On') }
        [void]$o.Add($d)
      }
      @{ elements = $o; total = $all.Count }
    }
    'find' { $o = @(); foreach ($e in (Find-All $a)) { $o += , (Read-El $e) }; @{ elements = $o } }
    'invoke' { $e = Pick $a; $p = Get-Pat $e ([System.Windows.Automation.InvokePattern]); if (-not $p) { throw 'NOPATTERN: Invoke' }; $p.Invoke(); @{ done = $true } }
    'setrange' { $e = Pick $a; $p = Get-Pat $e ([System.Windows.Automation.RangeValuePattern]); if (-not $p) { throw 'NOPATTERN: RangeValue' }
      if ($a.value -lt $p.Current.Minimum -or $a.value -gt $p.Current.Maximum) { throw "RANGE: $($p.Current.Minimum)..$($p.Current.Maximum)" }; $p.SetValue([double]$a.value); @{ done = $true } }
    'click' {
      # JUCE ignores clicks in a background window; if the user switched away, stop instead of clicking blindly
      $fp = 0; [void][SW]::GetWindowThreadProcessId([SW]::GetForegroundWindow(), [ref]$fp); if ($fp -ne $script:pidT) { throw 'NOTFRONT: another window became active' }
      $pt = New-Object SW+POINT; $pt.X = [int]$a.x; $pt.Y = [int]$a.y; $r = New-Object SW+RECT; [void][SW]::GetWindowRect($script:surface, [ref]$r)
      if ($pt.X -lt $r.L -or $pt.X -ge $r.R -or $pt.Y -lt $r.T -or $pt.Y -ge $r.B) { throw 'OUTSIDE: the point is not inside the Scaler window' }
      [void][SW]::ScreenToClient($script:surface, [ref]$pt); $l = [IntPtr](($pt.Y -shl 16) -bor ($pt.X -band 0xffff)); $h = $script:surface
      [void][SW]::PostMessage($h, 0x200, [IntPtr]0, $l)
      if ($a.right) { [void][SW]::PostMessage($h, 0x204, [IntPtr]2, $l); [void][SW]::PostMessage($h, 0x205, [IntPtr]0, $l) }
      else { [void][SW]::PostMessage($h, 0x201, [IntPtr]1, $l); [void][SW]::PostMessage($h, 0x202, [IntPtr]0, $l) }
      @{ done = $true }
    }
    'fields' {
      $o = @(); foreach ($e in (Get-Root).FindAll($TS::Descendants, (New-Cond $AE::ControlTypeProperty $CT::Edit))) { $x = $null; if ($e.TryGetCurrentPattern([System.Windows.Automation.TextPattern]::Pattern, [ref]$x)) { $o += $x.DocumentRange.GetText(200) } }
      @{ fields = @($o) }
    }
    'settext' {
      # typing without focus would trigger Scaler's keyboard shortcuts (space = play), so focus is proved first
      $f = $null; $tp = $null
      foreach ($e in (Get-Root).FindAll($TS::Descendants, (New-Cond $AE::ControlTypeProperty $CT::Edit))) { $x = $null; if ($e.TryGetCurrentPattern([System.Windows.Automation.TextPattern]::Pattern, [ref]$x)) { if ($x.DocumentRange.GetText(200) -eq $a.current) { $f = $e; $tp = $x; break } } }
      if (-not $f) { throw "NOTFOUND: text field containing '$($a.current)'" }
      $b = $f.Current.BoundingRectangle; [void](Do-Op ([pscustomobject]@{ op = 'click'; args = [pscustomobject]@{ x = [int]($b.X + $b.Width - 20); y = [int]($b.Y + $b.Height / 2) } }))
      for ($i = 0; $i -lt 20 -and -not $f.Current.HasKeyboardFocus; $i++) { Start-Sleep -Milliseconds 50 }
      if (-not $f.Current.HasKeyboardFocus) { throw 'NOFOCUS: nothing was typed' }
      foreach ($i in 1..([Math]::Max(1, $a.current.Length + 1))) { [void][SW]::PostMessage($script:surface, 0x100, [IntPtr]8, [IntPtr]1); [void][SW]::PostMessage($script:surface, 0x101, [IntPtr]8, [IntPtr]1); Start-Sleep -Milliseconds 8 }
      foreach ($c in ([string]$a.text).ToCharArray()) { if (-not $f.Current.HasKeyboardFocus) { throw 'NOFOCUS: lost while typing' }; [void][SW]::PostMessage($script:surface, 0x102, [IntPtr][int]$c, [IntPtr]1); Start-Sleep -Milliseconds 8 }
      Start-Sleep -Milliseconds 150; $got = $tp.DocumentRange.GetText(200); if ($got -ne $a.text) { throw "MISMATCH: the field reads '$got'" }
      @{ text = $got }
    }
    'menu' { $c = New-Cond $AE::ControlTypeProperty $CT::MenuItem; $o = @(); foreach ($t in $AE::RootElement.FindAll($TS::Children, (New-Cond $AE::ProcessIdProperty $script:pidT))) { foreach ($e in $t.FindAll($TS::Descendants, $c)) { $o += $e.Current.Name } }; @{ items = @($o) } }
    'menu_close' { [void][SW]::PostMessage($script:surface, 0x100, [IntPtr]0x1B, [IntPtr]1); [void][SW]::PostMessage($script:surface, 0x101, [IntPtr]0x1B, [IntPtr]1); @{ done = $true } }
    'menu_checked' {
      # ticks of an open menu: name -> $true / $false, $null where the item does not say
      $o = @{}; foreach ($t in $AE::RootElement.FindAll($TS::Children, (New-Cond $AE::ProcessIdProperty $script:pidT))) { foreach ($e in $t.FindAll($TS::Descendants, (New-Cond $AE::ControlTypeProperty $CT::MenuItem))) {
        $x = Get-Pat $e ([System.Windows.Automation.TogglePattern]); $o[$e.Current.Name] = $(if ($x) { $x.Current.ToggleState -eq 'On' } else { $null }) } }; @{ checked = $o }
    }
    'pick' {
      $c = New-Object System.Windows.Automation.AndCondition((New-Cond $AE::ControlTypeProperty $CT::MenuItem), (New-Cond $AE::NameProperty $a.name))
      foreach ($t in $AE::RootElement.FindAll($TS::Children, (New-Cond $AE::ProcessIdProperty $script:pidT))) {
        $m = $t.FindFirst($TS::Descendants, $c)
        if ($m) { if ($a.expand) { (Get-Pat $m ([System.Windows.Automation.ExpandCollapsePattern])).Expand() } else { (Get-Pat $m ([System.Windows.Automation.InvokePattern])).Invoke() }; return @{ done = $true } }
      }
      throw "NOTFOUND: menu item '$($a.name)'"
    }
    'dialogs' { @{ dialogs = @([SW]::Wins([uint32]$script:pidT) | Where-Object { $_[1] -eq '#32770' } | ForEach-Object { @{ hwnd = [long]$_[0]; title = $_[2] } }) } }
    'dialog_submit' {
      # The dialog restores its last file name while it is loading. OK is pressed only when the field really holds OUR path twice in a row.
      $h = [IntPtr][long]$a.hwnd; $good = 0
      for ($n = 0; $n -lt 30 -and $good -lt 2; $n++) {
        Start-Sleep -Milliseconds 120
        $d = $AE::FromHandle($h); $e = $null
        foreach ($id in '1148', '1001') { if (-not $e) { $e = $d.FindFirst($TS::Descendants, (New-Object System.Windows.Automation.AndCondition((New-Cond $AE::AutomationIdProperty $id), (New-Cond $AE::ClassNameProperty 'Edit')))) } }
        if (-not $e -or $e.Current.NativeWindowHandle -eq 0) { $good = 0; continue }
        $f = [IntPtr]$e.Current.NativeWindowHandle; $x = [IntPtr]::Zero; $sb = New-Object Text.StringBuilder(1024)
        [void][SW]::GetText($f, 0x0D, [IntPtr]1024, $sb, 2, 2000, [ref]$x)
        if ($sb.ToString() -eq [string]$a.path) { $good++ } else { $good = 0; [void][SW]::SendInt($f, 0xB1, [IntPtr]0, [IntPtr](-1), 2, 2000, [ref]$x); [void][SW]::SendMessageTimeout($f, 0xC2, [IntPtr]1, [string]$a.path, 2, 3000, [ref]$x) }
      }
      if ($good -lt 2) { throw 'MISMATCH: the file name field did not keep the path; nothing was saved or opened' }
      [void][SW]::PostMessage($h, 0x111, [IntPtr]1, [SW]::GetDlgItem($h, 1)); @{ done = $true }
    }
    'dialog_info' { $d = $AE::FromHandle([IntPtr][long]$a.hwnd); @{ elements = @($d.FindAll($TS::Descendants, [System.Windows.Automation.Condition]::TrueCondition) | Select-Object -First 40 | ForEach-Object { Read-El $_ }) } }
    'dialog_cancel' {
      # the least committing button there is: Cancel, No, then OK of a plain message
      $h = [IntPtr][long]$a.hwnd; $d = $AE::FromHandle($h); $bs = $d.FindAll($TS::Descendants, (New-Cond $AE::ControlTypeProperty $CT::Button)); $done = $false
      foreach ($id in '2', '7', '1') { foreach ($b in $bs) { if (-not $done -and $b.Current.AutomationId -eq $id) { $p = Get-Pat $b ([System.Windows.Automation.InvokePattern]); if ($p) { $p.Invoke(); $done = $true } } } }
      if (-not $done) {
        # a Windows task dialog: TDM_CLICK_BUTTON (WM_USER+102) with Cancel, No, OK
        foreach ($id in 2, 7, 1) { if ([SW]::IsWindow($h)) { [void][SW]::PostMessage($h, 0x466, [IntPtr]$id, [IntPtr]0); Start-Sleep -Milliseconds 250 } }
        if ([SW]::IsWindow($h)) { [void][SW]::PostMessage($h, 0x10, [IntPtr]0, [IntPtr]0) }
      }
      for ($i = 0; $i -lt 20 -and [SW]::IsWindow($h); $i++) { Start-Sleep -Milliseconds 50 }; @{ closed = -not [SW]::IsWindow($h) }
    }
    'front' { $f = [SW]::GetForegroundWindow(); $top = [SW]::GetAncestor($script:root, 2); if ($f -ne $top) { $script:back = $f }; [void](Show-Root); $ok = $false; for ($i = 0; $i -lt 40 -and -not $ok; $i++) { $ok = [SW]::Front($top); if (-not $ok) { Start-Sleep -Milliseconds 60 } }; @{ front = ($ok -and [SW]::IsWindowVisible($script:root)) } }
    'pointer' {
      # onto the title bar of Scaler's window, where no menu item lies under it; 'restore' puts it back unless the user has moved it meanwhile
      $p = New-Object SW+POINT; [void][SW]::GetCursorPos([ref]$p)
      if ([SW]::MonitorFromPoint($p, 2) -eq [SW]::MonitorFromWindow($script:surface, 2)) { return @{ moved = $false } }
      $r = New-Object SW+RECT; [void][SW]::GetWindowRect($script:root, [ref]$r); $script:ptrOld = $p
      [void][SW]::SetCursorPos([int]($r.L + ($r.R - $r.L) * 0.4), [int]([Math]::Max($r.T, 0) + 14)); Start-Sleep -Milliseconds 120
      $n = New-Object SW+POINT; [void][SW]::GetCursorPos([ref]$n); $script:ptrNew = $n; @{ moved = $true }
    }
    'restore' {
      if ($script:ptrOld) { $p = New-Object SW+POINT; [void][SW]::GetCursorPos([ref]$p); if ($p.X -eq $script:ptrNew.X -and $p.Y -eq $script:ptrNew.Y) { [void][SW]::SetCursorPos($script:ptrOld.X, $script:ptrOld.Y) }; $script:ptrOld = $null }
      $r = $false; if ($script:back -ne [IntPtr]::Zero -and [SW]::IsWindow($script:back)) { for ($i = 0; $i -lt 10 -and -not $r; $i++) { $r = [SW]::Front($script:back); if (-not $r) { Start-Sleep -Milliseconds 60 } } }; $script:back = [IntPtr]::Zero; @{ restored = $r } }
    'playing' {
      # The Play button says nothing to UI Automation, but it is drawn as a bright square while Scaler plays and as a triangle otherwise:
      # the upper right corner of the symbol is filled only in the square. Read from the window itself, relative to the named button.
      $e = Pick $a; $q = $e.Current.BoundingRectangle; $r = New-Object SW+RECT; [void][SW]::GetWindowRect($script:root, [ref]$r)
      $b = New-Object System.Drawing.Bitmap(($r.R - $r.L), ($r.B - $r.T)); $g = [System.Drawing.Graphics]::FromImage($b)
      try {
        $dc = $g.GetHdc(); $ok = [SW]::PrintWindow($script:root, $dc, 2); $g.ReleaseHdc($dc); $v = @()
        foreach ($p in @(0.70, 0.30), @(0.70, 0.70), @(0.42, 0.50)) { $c = $b.GetPixel([int]($q.X - $r.L + $q.Width * $p[0]), [int]($q.Y - $r.T + $q.Height * $p[1])); $v += [int](($c.R + $c.G + $c.B) / 3) }
      } finally { $g.Dispose(); $b.Dispose() }
      $s = $null; if ($ok -and $v[2] -gt 90) { $s = ($v[0] -gt 90 -and $v[1] -gt 90) }; @{ playing = $s; light = $v }
    }
    'shot' {
      $r = New-Object SW+RECT; [void][SW]::GetWindowRect($script:root, [ref]$r); $b = New-Object System.Drawing.Bitmap(($r.R - $r.L), ($r.B - $r.T)); $g = [System.Drawing.Graphics]::FromImage($b)
      try { $dc = $g.GetHdc(); $ok = [SW]::PrintWindow($script:root, $dc, 2); $g.ReleaseHdc($dc); $b.Save($a.path) } finally { $g.Dispose(); $b.Dispose() }; @{ path = $a.path; ok = $ok }
    }
    default { throw "unknown op $($q.op)" }
  }
}
while ($null -ne ($line = [Console]::In.ReadLine())) {
  if (-not $line.Trim()) { continue }
  try { $q = $line | ConvertFrom-Json; if ($q.op -eq 'quit') { break }; $r = @{ ok = $true; result = (Do-Op $q) } }
  catch { $r = @{ ok = $false; error = $_.Exception.Message } }
  [Console]::Out.WriteLine(($r | ConvertTo-Json -Depth 8 -Compress)); [Console]::Out.Flush()
}
