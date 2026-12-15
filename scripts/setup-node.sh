#!/usr/bin/env bash
set -euo pipefail

export PATH="$HOME/.local/bin:$PATH"
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/node"

node_major=0
if command -v node >/dev/null 2>&1; then
  node_major="$(node -v | sed -E 's/^v([0-9]+).*/\1/')"
fi

if [ "$node_major" -lt 26 ]; then
  base_url="https://nodejs.org/dist/latest-v26.x"
  tmp_dir="$(mktemp -d)"
  tarball=""
  cleanup() {
    rm -f "$tmp_dir/SHA256"
    if [ -n "$tarball" ]; then
      rm -f "$tmp_dir/$tarball"
    fi
    rmdir "$tmp_dir" 2>/dev/null || true
  }
  trap cleanup EXIT

  sha_line="$(curl -fsSL "$base_url/SHASUMS256.txt" | grep -E 'node-v26\.[0-9]+\.[0-9]+-linux-x64\.tar\.xz$')"
  tarball="$(printf '%s\n' "$sha_line" | awk '{print $2}')"
  printf '%s\n' "$sha_line" > "$tmp_dir/SHA256"

  curl -fsSL "$base_url/$tarball" -o "$tmp_dir/$tarball"
  (cd "$tmp_dir" && sha256sum -c SHA256)

  dir_name="${tarball%.tar.xz}"
  tar -xJf "$tmp_dir/$tarball" -C "$HOME/.local/share/node"
  ln -sf "$HOME/.local/share/node/$dir_name/bin/node" "$HOME/.local/bin/node"
  ln -sf "$HOME/.local/share/node/$dir_name/bin/npm" "$HOME/.local/bin/npm"
  ln -sf "$HOME/.local/share/node/$dir_name/bin/npx" "$HOME/.local/bin/npx"
fi

pnpm_major=0
if command -v pnpm >/dev/null 2>&1; then
  pnpm_major="$(pnpm -v | cut -d. -f1)"
fi

if [ "$pnpm_major" -lt 12 ]; then
  npm install -g pnpm@12 --prefix "$HOME/.local"
fi

touch "$HOME/.bashrc"
if ! grep -Eq '^[[:space:]]*(export[[:space:]]+)?PATH=.*\.local/bin' "$HOME/.bashrc"; then
  printf '\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$HOME/.bashrc"
fi

node -v
pnpm -v
