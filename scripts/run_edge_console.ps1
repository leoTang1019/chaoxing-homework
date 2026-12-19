param(
    [Parameter(Mandatory = $true)]
    [string]$ScriptPath,
    [long]$WindowHandle = 0,
    [switch]$OpenDevTools,
    [string[]]$ConsoleTabNames = @('控制台', 'Console'),
    [string[]]$PromptNames = @('控制台提示', 'Console prompt'),
    [int]$PasteDelayMs = 1200,
    [int]$WaitMs = 6000
)

$ErrorActionPreference = 'Stop'

if (-not (Test-Path -LiteralPath $ScriptPath)) {
    throw "Script file not found: $ScriptPath"
}

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

if (-not ('EdgeConsoleWin' -as [type])) {
    Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class EdgeConsoleWin {
    [DllImport("user32.dll")] public static extern void SwitchToThisWindow(IntPtr hWnd, bool fAltTab);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);
    [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint idAttach, uint idAttachTo, bool fAttach);
    [DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
}
"@
}

function Get-TargetWindow {
    if ($WindowHandle -ne 0) {
        return [IntPtr]$WindowHandle
    }
    $proc = Get-Process msedge -ErrorAction Stop |
        Where-Object { $_.MainWindowHandle -ne 0 } |
        Sort-Object StartTime -Descending |
        Select-Object -First 1
    if (-not $proc) {
        throw 'No visible Microsoft Edge window found. Open the Chaoxing assignment page first.'
    }
    return [IntPtr]$proc.MainWindowHandle
}

function Set-TargetForeground([IntPtr]$hwnd) {
    if ([EdgeConsoleWin]::IsIconic($hwnd)) {
        [EdgeConsoleWin]::ShowWindow($hwnd, 9) | Out-Null
    }
    [EdgeConsoleWin]::SwitchToThisWindow($hwnd, $true)
    [EdgeConsoleWin]::BringWindowToTop($hwnd) | Out-Null
    [EdgeConsoleWin]::SetForegroundWindow($hwnd) | Out-Null
    Start-Sleep -Milliseconds 300
    if ([EdgeConsoleWin]::GetForegroundWindow() -ne $hwnd) {
        $fg = [EdgeConsoleWin]::GetForegroundWindow()
        $fgPid = [uint32]0
        $fgThread = [EdgeConsoleWin]::GetWindowThreadProcessId($fg, [ref]$fgPid)
        $currentThread = [EdgeConsoleWin]::GetCurrentThreadId()
        [EdgeConsoleWin]::AttachThreadInput($currentThread, $fgThread, $true) | Out-Null
        [EdgeConsoleWin]::SetForegroundWindow($hwnd) | Out-Null
        [EdgeConsoleWin]::BringWindowToTop($hwnd) | Out-Null
        [EdgeConsoleWin]::AttachThreadInput($currentThread, $fgThread, $false) | Out-Null
        Start-Sleep -Milliseconds 300
    }
    if ([EdgeConsoleWin]::GetForegroundWindow() -ne $hwnd) {
        throw 'Could not bring the Edge window to the foreground. Minimize obstructing windows and retry, or pass -WindowHandle explicitly.'
    }
}

function Get-UiRoot([IntPtr]$hwnd) {
    return [System.Windows.Automation.AutomationElement]::FromHandle($hwnd)
}

function Select-ConsoleTab($root) {
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        $tabs = $root.FindAll(
            [System.Windows.Automation.TreeScope]::Descendants,
            [System.Windows.Automation.PropertyCondition]::new(
                [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
                [System.Windows.Automation.ControlType]::TabItem
            )
        )
        foreach ($tab in $tabs) {
            $rect = $tab.Current.BoundingRectangle
            if (($ConsoleTabNames -contains $tab.Current.Name) -and $rect.Y -lt 400) {
                $pattern = $null
                if ($tab.TryGetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern, [ref]$pattern)) {
                    $pattern.Select()
                    Start-Sleep -Milliseconds 700
                    return $true
                }
            }
        }
        Start-Sleep -Milliseconds 400
    }
    return $false
}

function Get-ConsolePrompt($root) {
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        foreach ($promptName in $PromptNames) {
            $edits = $root.FindAll(
                [System.Windows.Automation.TreeScope]::Descendants,
                [System.Windows.Automation.PropertyCondition]::new(
                    [System.Windows.Automation.AutomationElement]::NameProperty,
                    $promptName
                )
            )
            foreach ($edit in $edits) {
                $rect = $edit.Current.BoundingRectangle
                if ($rect.Width -gt 0 -and $rect.Height -gt 0) {
                    return $edit
                }
            }
        }
        Start-Sleep -Milliseconds 400
    }
    return $null
}

$hwnd = Get-TargetWindow
Set-TargetForeground $hwnd

if ($OpenDevTools) {
    [System.Windows.Forms.SendKeys]::SendWait('{F12}')
    Start-Sleep -Milliseconds 1800
}

$root = Get-UiRoot $hwnd
$tabSelected = Select-ConsoleTab $root
if (-not $tabSelected) {
    throw 'Could not locate the top-level Console tab in Edge DevTools. Open DevTools (F12) and select Console manually, then rerun.'
}

$prompt = Get-ConsolePrompt $root
if (-not $prompt) {
    throw 'Could not locate the DevTools Console prompt (控制台提示). Make sure the Console panel is visible.'
}

Set-TargetForeground $hwnd
$prompt.SetFocus()
Start-Sleep -Milliseconds 300

if ([EdgeConsoleWin]::GetForegroundWindow() -ne $hwnd -or -not $prompt.Current.HasKeyboardFocus) {
    throw 'Console lost focus. No script was pasted.'
}
$script = Get-Content -Raw -Encoding UTF8 -LiteralPath $ScriptPath
Set-Clipboard -Value $script
Start-Sleep -Milliseconds 250
[System.Windows.Forms.SendKeys]::SendWait('^v')
Start-Sleep -Milliseconds $PasteDelayMs
if ([EdgeConsoleWin]::GetForegroundWindow() -ne $hwnd -or -not $prompt.Current.HasKeyboardFocus) {
    throw 'Console lost focus. Check the page before continuing.'
}
[System.Windows.Forms.SendKeys]::SendWait('{ENTER}')
Start-Sleep -Milliseconds $WaitMs

$result = Get-Clipboard -Raw
if ($result -and $result -ne $script) {
    if ($result.Length -gt 4000) {
        $result = $result.Substring(0, 4000) + '...<truncated>'
    }
    Write-Output $result
} else {
    throw 'No execution result received. Check the page and Console before continuing.'
}
