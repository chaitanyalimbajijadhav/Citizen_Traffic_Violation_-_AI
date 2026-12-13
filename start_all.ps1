$ports = @(8000, 5173, 5174)

foreach ($port in $ports) {
    $connections = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
    foreach ($connection in $connections) {
        $processId = $connection.OwningProcess
        if ($processId -and (Get-Process -Id $processId -ErrorAction SilentlyContinue)) {
            Stop-Process -Id $processId -Force
        }
    }
}

Start-Sleep -Seconds 2

Start-Process -FilePath "powershell.exe" `
    -WorkingDirectory "D:\mcafinal\Citizen_Traffic_Violation_-_AI\backend" `
    -WindowStyle Minimized `
    -ArgumentList "-NoProfile", "-Command", "python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

Start-Process -FilePath "powershell.exe" `
    -WorkingDirectory "D:\mcafinal\Citizen_Traffic_Violation_-_AI\frontend\admin_dashboard" `
    -WindowStyle Minimized `
    -ArgumentList "-NoProfile", "-Command", "D:\nodejs\npm.cmd run dev -- --host 127.0.0.1 --port 5173"

Start-Process -FilePath "powershell.exe" `
    -WorkingDirectory "D:\mcafinal\Citizen_Traffic_Violation_-_AI" `
    -WindowStyle Minimized `
    -ArgumentList "-NoProfile", "-Command", "python -m http.server 5174 --bind 127.0.0.1 --directory D:\mcafinal\Citizen_Traffic_Violation_-_AI\frontend\citizen_app\build\web"

Write-Host ""
Write-Host "FastAPI Backend: http://127.0.0.1:8000"
Write-Host "React RTO Admin: http://127.0.0.1:5173"
Write-Host "Citizen App: http://127.0.0.1:5174"
