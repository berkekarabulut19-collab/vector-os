@echo off
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command ^
  "Add-Type -AssemblyName System.Windows.Forms,System.Drawing; " ^
  "$ni = New-Object System.Windows.Forms.NotifyIcon; " ^
  "$ni.Icon = [System.Drawing.SystemIcons]::Application; " ^
  "$ni.Text = 'VECTOR-APEX AI Studio'; " ^
  "$ni.Visible = $true; " ^
  "$menu = New-Object System.Windows.Forms.ContextMenuStrip; " ^
  "$m1 = $menu.Items.Add('HUD Ac (http://127.0.0.1:8765)'); $m1.Add_Click({ Start-Process 'http://127.0.0.1:8765' }); " ^
  "$m2 = $menu.Items.Add('Sunucuyu Baslat'); $m2.Add_Click({ Start-Process '%~dp0BASLAT.cmd' }); " ^
  "$m3 = $menu.Items.Add('Cikis'); $m3.Add_Click({ $ni.Visible = $false; [System.Windows.Forms.Application]::Exit() }); " ^
  "$ni.ContextMenuStrip = $menu; " ^
  "$ni.ShowBalloonTip(2500, 'VECTOR-APEX', 'Sistem tepsisinde aktif. Sag tiklayarak HUD veya sunucuyu acabilirsin.', [System.Windows.Forms.ToolTipIcon]::Info); " ^
  "[System.Windows.Forms.Application]::Run()"
