# Chạy dbt với thông tin kết nối lấy từ kho/.env
# Cách dùng:  .\run_dbt.ps1 debug
#             .\run_dbt.ps1 build

# --- 1. Tìm file .env (nằm ở thư mục cha của thư mục chứa script) ---
$envFile = Join-Path $PSScriptRoot "..\.env"
if (-not (Test-Path $envFile)) {
    throw "Không tìm thấy file .env: $envFile"
}

# --- 2. Nạp từng dòng TÊN=giá_trị vào môi trường của phiên PowerShell ---
foreach ($line in Get-Content $envFile -Encoding UTF8) {
    $line = $line.Trim()
    # bỏ qua dòng trống, dòng chú thích và dòng không có dấu "="
    if ($line -eq "" -or $line.StartsWith("#") -or -not $line.Contains("=")) { continue }

    $name, $value = $line -split "=", 2
    # bỏ khoảng trắng và dấu nháy bao quanh giá trị
    $value = $value.Trim().Trim('"').Trim("'")
    Set-Item -Path "Env:$($name.Trim())" -Value $value
}

# --- 3. Tách NEON_CONNECTION_STRING thành các biến mà profiles.yml cần ---
# Dạng chuỗi: postgresql://user:password@host:port/dbname?...
# (dùng TryCreate để khi chuỗi sai, thông báo lỗi không in mật khẩu ra màn hình)
$uri = $null
if (-not [System.Uri]::TryCreate($env:NEON_CONNECTION_STRING, "Absolute", [ref]$uri) -or
    $uri.Scheme -notin "postgres", "postgresql") {
    throw "NEON_CONNECTION_STRING trong .env bị thiếu hoặc không phải dạng postgresql://..."
}

$user, $password = $uri.UserInfo -split ":", 2
$dbname = $uri.AbsolutePath.Trim("/")
if (-not ($uri.Host -and $user -and $password -and $dbname)) {
    throw "NEON_CONNECTION_STRING thiếu host, user, password hoặc tên database."
}

$env:DBT_PG_HOST = $uri.Host
# chuỗi không ghi port thì dùng 5432 (port mặc định của PostgreSQL)
$env:DBT_PG_PORT = if ($uri.Port -gt 0) { $uri.Port } else { 5432 }
# UnescapeDataString: đổi ký tự mã hóa trong URL (vd %40) về ký tự gốc (@)
$env:DBT_PG_USER = [System.Uri]::UnescapeDataString($user)
$env:DBT_PG_PASSWORD = [System.Uri]::UnescapeDataString($password)
$env:DBT_PG_DBNAME = [System.Uri]::UnescapeDataString($dbname)

# --- 4. Chạy dbt trong thư mục project, dùng profiles.yml tại đây ---
$env:DBT_PROFILES_DIR = $PSScriptRoot    # không đụng tới C:\Users\...\.dbt
# Windows mặc định đọc file bằng bảng mã cp1252, làm dbt lỗi khi gặp chữ tiếng Việt
# trong file .yml/.sql. PYTHONUTF8=1 buộc Python đọc file bằng UTF-8.
$env:PYTHONUTF8 = "1"
Push-Location $PSScriptRoot
try {
    # $args là toàn bộ tham số bạn gõ sau tên script
    if (Get-Command dbt -ErrorAction SilentlyContinue) {
        dbt @args
    }
    else {
        # lệnh dbt không có trong PATH thì gọi qua Python
        python -m dbt.cli.main @args
    }
    $exitCode = $LASTEXITCODE
}
finally {
    Pop-Location    # trở về thư mục cũ
}
exit $exitCode
