#!/usr/bin/env bash
# One command:  bash addon/AnkhReflect/interop/run.sh
# Builds the C# Core + FakeBroker host, starts the REAL Paytience backend and runs the A3 interop checks.
set -euo pipefail
cd "$(dirname "$0")/../../.."          # repo root
export PATH="$HOME/.dotnet:$PATH" DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1
PY="${PY:-.venv/bin/python}"
dotnet build addon/AnkhReflect/interop -c Release -v q --nologo | tail -3
INTEROP_DLL="$PWD/addon/AnkhReflect/interop/bin/Release/net8.0/Interop.dll" exec "$PY" addon/AnkhReflect/interop/run_interop.py
