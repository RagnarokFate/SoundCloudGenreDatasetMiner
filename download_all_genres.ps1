# Download 10 tracks from each major genre
# Genres are normalized to standard categories automatically

# Clear output directory first
Write-Host "Clearing output directory..." -ForegroundColor Cyan
Remove-Item -Path .\output\* -Recurse -Force -ErrorAction SilentlyContinue
Write-Host "Output directory cleared" -ForegroundColor Green
Write-Host ""

$genres = @(
    "rock",
    "electronic", 
    "hip hop",
    "pop",
    "jazz",
    "folk",
    "blues",
    "country",
    "reggae",
    "ambient"
)

Write-Host "Starting multi-genre download: 10 tracks per genre" -ForegroundColor Cyan
Write-Host "Total genres: $($genres.Count)" -ForegroundColor Cyan
Write-Host "Expected total tracks: $($genres.Count * 10)" -ForegroundColor Cyan
Write-Host ""
Write-Host "Standard genre folders will be created: ROCK, POP, ELECTRONIC, JAZZ, FOLK, CLASSICAL, BLUES, COUNTRY, HIPHOP, REGGAE, AMBIENT, EXPERIMENTAL, INDIE, METAL, FUNK" -ForegroundColor Yellow
Write-Host ""

$successCount = 0
$failCount = 0

foreach ($genre in $genres) {
    Write-Host "========================================" -ForegroundColor Yellow
    Write-Host "Downloading: $genre (10 tracks)" -ForegroundColor Yellow
    Write-Host "========================================" -ForegroundColor Yellow
    
    try {
        python -m sc_downloader.cli genre $genre --limit 10 --output-dir ./output
        
        if ($LASTEXITCODE -eq 0) {
            $successCount++
            Write-Host "[OK] Completed: $genre" -ForegroundColor Green
        } else {
            $failCount++
            Write-Host "[FAIL] Failed: $genre" -ForegroundColor Red
        }
    } catch {
        $failCount++
        Write-Host "[ERROR] Error downloading $genre : $_" -ForegroundColor Red
    }
    
    Write-Host ""
    
    # Small delay between genres to avoid rate limiting
    Start-Sleep -Seconds 5
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Download Complete!" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Successful genres: $successCount" -ForegroundColor Green
Write-Host "Failed genres: $failCount" -ForegroundColor Red
Write-Host ""
Write-Host "Files saved to: .\output\" -ForegroundColor Yellow
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "  1. Validate downloads: python -m sc_downloader.cli validate" -ForegroundColor White
Write-Host "  2. Generate CSV: python -m sc_downloader.cli generate-csv --all" -ForegroundColor White
Write-Host "  3. View statistics: python -m sc_downloader.cli stats" -ForegroundColor White
