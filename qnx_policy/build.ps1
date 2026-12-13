param(
    [string]$Sdk = 'C:/Users/Alpha/qnx800',
    [string]$OutputDir = 'out/qnx-policy'
)
$ErrorActionPreference = 'Stop'
$env:QNX_HOST = "$Sdk/host/win64/x86_64"
$env:QNX_TARGET = "$Sdk/target/qnx"
$compiler = "$env:QNX_HOST/usr/bin/x86_64-pc-nto-qnx8.0.0-g++.exe"
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
foreach ($entry in @(@('replay','policy_replay'), @('service','policy_service'), @('publisher','policy_publish'), @('fault_test','policy_fault_test'), @('input_test','policy_input_test'))) {
    $arguments = @('-D_QNX_SOURCE','-std=c++17','-O2','-Wall','-Wextra','-Werror',"$PSScriptRoot/$($entry[0]).cpp",'-o',"$OutputDir/$($entry[1])")
    if ($entry[0] -eq 'service') { $arguments += '-lslog2' }
    & $compiler @arguments
    if ($LASTEXITCODE -ne 0) { throw "Failed to build $($entry[0])" }
}
