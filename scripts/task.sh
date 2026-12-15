#!/usr/bin/env bash
# bash ~/chemlab/scripts/task.sh T03          run Downloads/t03.sh, then write Downloads/T03.patch
# bash ~/chemlab/scripts/task.sh T03 report   only write Downloads/T03.patch
# If Downloads is not found: DL=/mnt/c/Users/<you>/Downloads bash ~/chemlab/scripts/task.sh T03
set -uo pipefail

main() {
  T=${1:?usage: task.sh Txx [report]}
  cd "$(dirname "$0")/.."
  D=${DL:-$(wslpath "$(cmd.exe /c 'echo %USERPROFILE%' 2>/dev/null | tr -d '\r')" 2>/dev/null)/Downloads}
  [ -d "$D" ] || { echo "Downloads folder not found: $D"; exit 1; }
  LOG="$D/$T.log"
  if [ "${2:-}" != report ]; then
    S="$D/${T,,}.sh"
    [ -f "$S" ] || { echo "Not found: $S"; exit 1; }
    if [ -f "$D/$T.md" ]; then
      mkdir -p docs/tasks
      cp "$D/$T.md" docs/tasks/
    fi
    sed -i 's/\r$//' "$S"
    bash "$S" 2>&1 | tee "$LOG"
  fi
  echo "Checking and building, please wait..."
  {
    echo "== script log (tail)"; tail -n 20 "$LOG" 2>/dev/null
    echo "== make check"; make check 2>&1 | tail -n 15
    if [ -f compose.yml ] && docker info >/dev/null 2>&1; then
      echo "== make up"; make up 2>&1 | tail -n 8
      make ps 2>&1 | cut -c1-110
      echo "== smoke"; make smoke 2>&1
      if grep -q '^migrate:' Makefile 2>/dev/null; then
        echo "== migrate"; make migrate 2>&1
      fi
      if grep -q '^dbcheck:' Makefile 2>/dev/null; then
        echo "== dbcheck"; make dbcheck 2>&1 | tail -n 5
      fi
    else
      echo "== docker: not available, skipped"
    fi
    echo "== git"; git status --short; git log --oneline -3
    if [ -n "$(git status --porcelain)" ]; then
      echo "== UNCOMMITTED changes"; git add -N .; git diff HEAD -- . ':(exclude)*.lock' ':(exclude)*-lock.yaml'
    fi
    B=$(git branch --show-current)
    if [ "$B" != "main" ]; then
      echo "== branch $B"
      git log --oneline main..HEAD
      git diff --stat main...HEAD
      git diff main...HEAD -- . ':(exclude)*.lock' ':(exclude)*-lock.yaml' ':(exclude)GEMINI.md' ':(exclude)docs/*'
    else
      git show --stat HEAD
      git show HEAD -- . ':(exclude)*.lock' ':(exclude)*-lock.yaml' ':(exclude)GEMINI.md' ':(exclude)docs/*'
    fi
  } > "$D/$T.patch" 2>&1
  grep -E "CHECK: (PASS|FAIL)|^== smoke" -A1 "$D/$T.patch" | head -n 4
  echo "Upload this file to Claude: $D/$T.patch"
}

main "$@"
