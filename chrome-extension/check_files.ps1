# Extension File Checker
# Verifies all required files exist

Write-Host "🔍 Checking Chrome Extension Files..." -ForegroundColor Cyan
Write-Host ""

$errors = 0
$warnings = 0

function Test-FileExists {
    param($path, $description)
    
    if (Test-Path $path) {
        Write-Host "✅ $description" -ForegroundColor Green
        return $true
    } else {
        Write-Host "❌ MISSING: $description" -ForegroundColor Red
        Write-Host "   Path: $path" -ForegroundColor Yellow
        $script:errors++
        return $false
    }
}

# Check manifest
Test-FileExists ".\manifest.json" "Manifest file"

# Check background
Test-FileExists ".\src\background\service-worker.js" "Background service worker"

# Check content scripts
Test-FileExists ".\src\content\content.js" "Content script"
Test-FileExists ".\src\content\content.css" "Content styles"

# Check popup
Test-FileExists ".\src\popup\popup.html" "Popup HTML"
Test-FileExists ".\src\popup\popup.js" "Popup script"
Test-FileExists ".\src\popup\popup.css" "Popup styles"

# Check options
Test-FileExists ".\src\options\options.html" "Options HTML"
Test-FileExists ".\src\options\options.js" "Options script"

# Check utils
Test-FileExists ".\src\utils\websocket-client.js" "WebSocket client"

Write-Host ""
Write-Host "📊 Summary:" -ForegroundColor Cyan
Write-Host "   Errors: $errors" -ForegroundColor $(if ($errors -gt 0) { "Red" } else { "Green" })
Write-Host "   Warnings: $warnings" -ForegroundColor Yellow

if ($errors -eq 0) {
    Write-Host ""
    Write-Host "✅ All required files present!" -ForegroundColor Green
    Write-Host ""
    Write-Host "📝 Next steps:" -ForegroundColor Cyan
    Write-Host "   1. Open Chrome and go to: chrome://extensions/" -ForegroundColor White
    Write-Host "   2. Enable 'Developer mode' (top right)" -ForegroundColor White
    Write-Host "   3. Click 'Load unpacked'" -ForegroundColor White
    Write-Host "   4. Select this folder: $PWD" -ForegroundColor White
} else {
    Write-Host ""
    Write-Host "❌ Some files are missing. Extension may not load." -ForegroundColor Red
    Write-Host "   Run the build process again or check file paths." -ForegroundColor Yellow
}

Write-Host ""
