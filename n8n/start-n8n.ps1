# n8n 실행 스크립트 (PC 시작 시 자동 실행용). 비밀값은 여기 적지 않고 video-review-loop\.env 에서 읽는다.
$ErrorActionPreference = 'Stop'
$envFile = Join-Path $PSScriptRoot '..\.env'
if (Test-Path $envFile) {
    foreach ($line in Get-Content $envFile -Encoding UTF8) {
        $l = $line.Trim()
        if ($l -and -not $l.StartsWith('#') -and $l.Contains('=')) {
            $k, $v = $l.Split('=', 2)
            Set-Item "env:$($k.Trim())" $v.Trim().Trim('"').Trim("'")
        }
    }
}

# 내 PC에서만 접속 (외부 공개 안 함)
$env:N8N_LISTEN_ADDRESS = '127.0.0.1'
$env:N8N_HOST = 'localhost'
$env:N8N_PORT = '5678'
$env:N8N_PROTOCOL = 'http'

# 사용 통계·버전 알림·템플릿·설문 끄기
$env:N8N_DIAGNOSTICS_ENABLED = 'false'
$env:N8N_VERSION_NOTIFICATIONS_ENABLED = 'false'
$env:N8N_TEMPLATES_ENABLED = 'false'
$env:N8N_PERSONALIZATION_ENABLED = 'false'
$env:N8N_HIRING_BANNER_ENABLED = 'false'

$env:GENERIC_TIMEZONE = 'Asia/Seoul'
$env:TZ = 'Asia/Seoul'
# 워크플로가 .env 의 네이버 키를 $env 로 읽게 허용
$env:N8N_BLOCK_ENV_ACCESS_IN_NODE = 'false'
# 엑셀 저장 폴더 (n8n 이 파일을 쓸 수 있는 유일한 곳)
$out = Join-Path $env:USERPROFILE 'Documents\n8n\FINIS'
New-Item -ItemType Directory -Force $out | Out-Null
$env:N8N_RESTRICT_FILE_ACCESS_TO = $out

# n8n 전용 Node 24 (시스템 Node 26 에서는 n8n 부품 일부가 설치되지 않아 따로 둠)
$node = Join-Path $env:LOCALAPPDATA 'n8n-runtime\node-v24.22.3-win-x64'
$env:Path = "$node;$env:Path"

$log = Join-Path $env:USERPROFILE '.n8n\start-n8n.log'
New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null
& "$node\n8n.cmd" start *>> $log
