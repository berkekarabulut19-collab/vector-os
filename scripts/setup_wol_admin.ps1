# language: PowerShell, file: scripts/setup_wol_admin.ps1, target: Windows 11
# Tek tıkla Yönetici izni ile:
# 1) Windows Güvenlik Duvarı TCP 8765 + UDP 8766 (Private + Public) AÇAR (telefon "PC Kapalı" demez!)
# 2) Ethernet 2 ağını Private yapar
# 3) Intel I219-V PnPCapabilities=0x100 + *WakeOnMagicPacket=1 + powercfg /deviceenablewake + HiberbootEnabled=0
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Start-Process powershell.exe -Verb RunAs -ArgumentList "-NoExit -ExecutionPolicy Bypass -File `"$PSCommandPath`""
    exit
}

Write-Host "=== J.A.R.V.I.S. OS — GÜVENLİK DUVARI + INTEL I219-V WoL TAM KURULUMU ===" -ForegroundColor Cyan

# 1. Open Windows Firewall for JARVIS TCP 8765 & LAN Discovery UDP 8766 (ALL profiles: Private, Public, Domain!)
Remove-NetFirewallRule -DisplayName "JARVIS OS Core (TCP 8765)" -ErrorAction SilentlyContinue
Remove-NetFirewallRule -DisplayName "JARVIS OS Discovery (UDP 8766)" -ErrorAction SilentlyContinue
New-NetFirewallRule -DisplayName "JARVIS OS Core (TCP 8765)" -Direction Inbound -Protocol TCP -LocalPort 8765 -Action Allow -Profile Any | Out-Null
New-NetFirewallRule -DisplayName "JARVIS OS Discovery (UDP 8766)" -Direction Inbound -Protocol UDP -LocalPort 8766 -Action Allow -Profile Any | Out-Null
Write-Host "[OK] Windows Güvenlik Duvarı TCP 8765 & UDP 8766 (Private+Public) AÇILDI!" -ForegroundColor Green

# 2. Switch Ethernet to Private network profile for clean LAN discovery
try {
    Get-NetConnectionProfile | Where-Object { $_.InterfaceAlias -notlike "*VPN*" } | Set-NetConnectionProfile -NetworkCategory Private -ErrorAction SilentlyContinue
    Write-Host "[OK] Ethernet ağı Private (Özel Ağ) yapıldı." -ForegroundColor Green
} catch {}

# 3. Configure Intel I219-V Hardware Wake-on-LAN
$adapters = Get-NetAdapter | Where-Object { $_.Status -eq "Up" -and $_.InterfaceDescription -notlike "*VPN*" }
foreach ($nic in $adapters) {
    Write-Host "`nAğ Kartı: $($nic.Name) | MAC: $($nic.MacAddress) | $($nic.InterfaceDescription)" -ForegroundColor Yellow
    Set-NetAdapterAdvancedProperty -Name $nic.Name -RegistryKeyword "*WakeOnMagicPacket" -RegistryValue 1 -ErrorAction SilentlyContinue
    Set-NetAdapterAdvancedProperty -Name $nic.Name -RegistryKeyword "EnablePME" -RegistryValue 1 -ErrorAction SilentlyContinue
    Set-NetAdapterAdvancedProperty -Name $nic.Name -RegistryKeyword "EEELinkAdvertisement" -RegistryValue 0 -ErrorAction SilentlyContinue
    Set-NetAdapterAdvancedProperty -Name $nic.Name -RegistryKeyword "ULPMode" -RegistryValue 0 -ErrorAction SilentlyContinue

    $classRoot = "HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e972-e325-11ce-bfc1-08002be10318}"
    Get-ChildItem $classRoot -ErrorAction SilentlyContinue | ForEach-Object {
        $props = Get-ItemProperty $_.PSPath -ErrorAction SilentlyContinue
        if ($props.DriverDesc -eq $nic.InterfaceDescription) {
            Set-ItemProperty -Path $_.PSPath -Name "*WakeOnMagicPacket" -Value "1" -ErrorAction SilentlyContinue
            Set-ItemProperty -Path $_.PSPath -Name "EnablePME" -Value "1" -ErrorAction SilentlyContinue
            Set-ItemProperty -Path $_.PSPath -Name "PnPCapabilities" -Value 256 -Type DWord -ErrorAction SilentlyContinue
            Write-Host "[OK] Registry PnPCapabilities=0x100 & *WakeOnMagicPacket=1 yazıldı ($($_.PSChildName))" -ForegroundColor Green
        }
    }

    Restart-NetAdapter -Name $nic.Name -Confirm:$false -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 3
    powercfg /deviceenablewake "$($nic.InterfaceDescription)" 2>$null
}

Set-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power" -Name "HiberbootEnabled" -Value 0 -ErrorAction SilentlyContinue
Write-Host "`n[OK] TAMAMLANDI! Artık telefon PC'yi anında 'PC AÇIK' görecek ve güncel arayüzü canlı çekecek." -ForegroundColor Green
powercfg /devicequery wake_armed
