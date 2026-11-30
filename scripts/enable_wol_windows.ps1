# language: PowerShell, file: scripts/enable_wol_windows.ps1, target: Windows 11
# Yönetici (Administrator) yetkisiyle çalıştırıldığında Ethernet kartında Wake-on-LAN'ı aktif eder.
$adapters = Get-NetAdapter | Where-Object { $_.Status -eq "Up" -and $_.InterfaceDescription -notlike "*VPN*" }
foreach ($nic in $adapters) {
    Write-Host "Ağ Kartı: $($nic.Name) | MAC: $($nic.MacAddress) | $($nic.InterfaceDescription)" -ForegroundColor Cyan
    try {
        Set-NetAdapterAdvancedProperty -Name $nic.Name -RegistryKeyword "*WakeOnMagicPacket" -RegistryValue 1 -ErrorAction SilentlyContinue
        Set-NetAdapterAdvancedProperty -Name $nic.Name -RegistryKeyword "*WakeOnPattern" -RegistryValue 1 -ErrorAction SilentlyContinue
        Set-NetAdapterAdvancedProperty -Name $nic.Name -RegistryKeyword "EnablePME" -RegistryValue 1 -ErrorAction SilentlyContinue
        Enable-NetAdapterPowerManagement -Name $nic.Name -WakeOnMagicPacket Enabled -ErrorAction SilentlyContinue
        Write-Host "[OK] $($nic.Name) için Wake-on-LAN Magic Packet etkinleştirildi." -ForegroundColor Green
    } catch {
        Write-Host "[Bilgi] Otomatik ayar için PowerShell'i Yönetici olarak çalıştırın: $_" -ForegroundColor Yellow
    }
}

Write-Host "`nBIOS Kontrol Listesi:" -ForegroundColor Cyan
Write-Host "  1) ErP / EuP Ready -> Disabled"
Write-Host "  2) Wake on PCI-E / PME / LAN -> Enabled"
Write-Host "  3) Windows Hızlı Başlatma (Fast Startup) kapalı olursa WoL daha kararlı çalışır."
