#!/usr/bin/env bash
# First-time setup of NyayMitra on a fresh Ubuntu VM. Safe to run again.
#
#   git clone https://github.com/mahendraSpatil/NyayMitra.git
#   cd NyayMitra/deploy && bash setup.sh
#
# It: installs Docker, adds swap, writes .env.prod (asks for the domain and
# the Cloudinary values, generates the other secrets), gets the AI model
# and checks its SHA-256, starts everything, then creates the demo
# accounts with a fresh random password.
set -euo pipefail
cd "$(dirname "$0")"

MODEL_FILE_DEFAULT="nyaymitra-v2.gguf"
# From Vedant's manifest.json for nyaymitra-v2.gguf (same check as
# demo/install_v2_model.ps1 on the laptop).
MODEL_SHA256="92ddbb44a5bed92ea23d890dd72a0cd849e28dcc4b2eb07fbe16d4d79addbb70"
COMPOSE=(docker compose -f docker-compose.prod.yml --env-file .env.prod)

say() { printf '\n\033[1;32m== %s\033[0m\n' "$*"; }
die() { printf '\n\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }
secret() { python3 -c "import secrets; print(secrets.token_urlsafe(36))"; }
# Prints KEY's value from .env.prod ('' if missing).
envget() { grep -E "^$1=" .env.prod 2>/dev/null | head -1 | cut -d= -f2- || true; }
envset() {
  if grep -qE "^$1=" .env.prod; then
    python3 - "$1" "$2" <<'EOF'
import sys
key, value = sys.argv[1], sys.argv[2]
lines = open(".env.prod").read().splitlines()
lines = [f"{key}={value}" if l.startswith(key + "=") else l for l in lines]
open(".env.prod", "w").write("\n".join(lines) + "\n")
EOF
  else
    echo "$1=$2" >> .env.prod
  fi
}

# --- 1. Docker ---------------------------------------------------------------
if ! command -v docker >/dev/null; then
  say "Installing Docker"
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER"
fi
if ! docker info >/dev/null 2>&1; then
  # Group membership only applies to new logins; use sudo for this run.
  COMPOSE=(sudo docker compose -f docker-compose.prod.yml --env-file .env.prod)
fi

# --- 2. Swap: the 4.4 GB model + OCR spikes on 8 GB RAM need a cushion -------
if [ "$(swapon --show --noheadings | wc -l)" -eq 0 ]; then
  say "Adding 4 GB swap"
  if sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile \
     && sudo mkswap /swapfile >/dev/null && sudo swapon /swapfile; then
    grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
  else
    echo "(could not add swap; continuing without it)"
  fi
fi

# --- 2b. Open ports 80/443 in the VM's own firewall ------------------------------
# Oracle Cloud's Ubuntu images ship iptables rules that reject everything
# except SSH, on top of the cloud's own security list. Insert the two
# rules before that REJECT and keep them across reboots.
if sudo iptables -S INPUT 2>/dev/null | grep -q -- "-j REJECT"; then
  for port in 80 443; do
    if ! sudo iptables -C INPUT -p tcp --dport "$port" -m state --state NEW -j ACCEPT 2>/dev/null; then
      say "Opening port $port in the VM firewall"
      reject_line="$(sudo iptables -L INPUT --line-numbers -n | awk '/REJECT/ {print $1; exit}')"
      sudo iptables -I INPUT "${reject_line:-1}" -p tcp --dport "$port" -m state --state NEW -j ACCEPT
    fi
  done
  if command -v netfilter-persistent >/dev/null; then
    sudo netfilter-persistent save >/dev/null
  fi
fi

# --- 3. .env.prod --------------------------------------------------------------
if [ ! -f .env.prod ]; then
  cat > .env.prod <<'ENV'
# Written by setup.sh. Never commit this file.
DOMAIN=
POSTGRES_PASSWORD=
JWT_SECRET=
CLOUDINARY_CLOUD_NAME=
CLOUDINARY_API_KEY=
CLOUDINARY_API_SECRET=
MODEL_FILE=nyaymitra-v2.gguf
MODEL_NAME=nyaymitra-v2
LLM_PROMPT_FORMAT=alpaca
LLAMA_THREADS=2
ENV
fi
chmod 600 .env.prod
if [ -z "$(envget DOMAIN)" ]; then
  # No domain of your own? <ip>.sslip.io always resolves to that IP, and
  # Caddy can get a real HTTPS certificate for it.
  ip="$(curl -fsS --max-time 10 https://api.ipify.org || true)"
  suggested="${ip:+${ip//./-}.sslip.io}"
  read -rp "Domain [${suggested:-none found, type one}]: " v
  envset DOMAIN "${v:-$suggested}"
fi
for key in CLOUDINARY_CLOUD_NAME CLOUDINARY_API_KEY CLOUDINARY_API_SECRET; do
  if [ -z "$(envget "$key")" ]; then
    read -rp "$key (from your laptop's backend\\.env): " v
    envset "$key" "$v"
  fi
done
for key in POSTGRES_PASSWORD JWT_SECRET; do
  [ -n "$(envget "$key")" ] || envset "$key" "$(secret)"
done
for key in DOMAIN CLOUDINARY_CLOUD_NAME CLOUDINARY_API_KEY CLOUDINARY_API_SECRET; do
  [ -n "$(envget "$key")" ] || die "$key is empty in deploy/.env.prod"
done

# --- 4. The AI model -----------------------------------------------------------
MODEL_FILE="$(envget MODEL_FILE)"; MODEL_FILE="${MODEL_FILE:-$MODEL_FILE_DEFAULT}"
mkdir -p models
if [ ! -f "models/$MODEL_FILE" ]; then
  say "The AI model models/$MODEL_FILE is not here yet"
  echo "Either copy it from your laptop (see README step 4), or paste a Google"
  echo "Drive file ID / link that is shared as 'Anyone with the link'."
  read -rp "Google Drive file ID or link (empty = I'll copy it myself): " gd
  [ -n "$gd" ] || die "Copy the model to $(pwd)/models/$MODEL_FILE, then run setup.sh again."
  command -v pipx >/dev/null || { sudo apt-get update -qq && sudo apt-get install -y -qq pipx; }
  pipx run --spec gdown gdown --fuzzy "$gd" -O "models/$MODEL_FILE"
fi
if [ "$MODEL_FILE" = "$MODEL_FILE_DEFAULT" ] && [ ! -f "models/.$MODEL_FILE.verified" ]; then
  say "Checking the model's SHA-256 (about a minute)"
  got="$(sha256sum "models/$MODEL_FILE" | cut -d' ' -f1)"
  [ "$got" = "$MODEL_SHA256" ] || die "models/$MODEL_FILE is damaged or not v2 (sha256 $got). Delete it and copy it again."
  touch "models/.$MODEL_FILE.verified"
fi

# --- 5. Start ------------------------------------------------------------------
say "Building and starting (first time: about 10 minutes)"
"${COMPOSE[@]}" up -d --build
say "Waiting for the backend"
for _ in $(seq 1 60); do
  if "${COMPOSE[@]}" exec -T backend python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=5)" 2>/dev/null; then
    break
  fi
  sleep 5
done

# --- 6. Demo accounts (once), with a random password, not the one in the repo --
if [ ! -f demo-accounts.txt ]; then
  say "Creating the demo accounts and demo cases"
  pw="Demo-$(python3 -c 'import secrets; print(secrets.token_urlsafe(12))')"
  "${COMPOSE[@]}" exec -T -e SEED_PASSWORD="$pw" backend python scripts/seed.py
  umask 077
  printf 'NyayMitra demo accounts on %s\n\nadvocate@nyaymitra.test\nngo@nyaymitra.test\nfamily@nyaymitra.test\npassword: %s\n' \
    "$(envget DOMAIN)" "$pw" > demo-accounts.txt
fi

DOMAIN="$(envget DOMAIN)"
say "Done"
echo "Server:    https://$DOMAIN"
echo "Health:    curl https://$DOMAIN/health   (llm:true once the model has loaded, ~2 min)"
echo "Accounts:  cat $(pwd)/demo-accounts.txt"
