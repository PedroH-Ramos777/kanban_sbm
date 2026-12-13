#!/usr/bin/env bash
# ==============================================================================
# scripts/setup_lightsail_ubuntu.sh — Provisionamento e Hardening Ubuntu LTS
# ==============================================================================
# Preparado para instância AWS Lightsail Linux (2 vCPUs, 2 GB RAM) em sa-east-1.
# O que este script faz:
#   1. Atualiza pacotes e habilita atualizações automáticas de segurança.
#   2. Configura Swap de 2 GB para proteger builds Docker contra picos de RAM.
#   3. Instala Docker Engine + Docker Compose v2 (repositório oficial).
#   4. Configura firewall UFW (apenas portas 22, 80 e 443) e endurece SSH
#      desabilitando login por senha e login direto como root.
#
# Uso na instância (como usuário ubuntu com sudo):
#   chmod +x scripts/setup_lightsail_ubuntu.sh
#   sudo ./scripts/setup_lightsail_ubuntu.sh
# ==============================================================================

set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Execute com sudo: sudo $0"
  exit 1
fi

echo "[1/5] Atualizando sistema e ativando patches automáticos de segurança..."
apt-get update -y
DEBIAN_FRONTEND=noninteractive apt-get upgrade -y
DEBIAN_FRONTEND=noninteractive apt-get install -y \
  ca-certificates curl gnupg lsb-release ufw unattended-upgrades

dpkg-reconfigure -f noninteractive unattended-upgrades

echo "[2/5] Configurando Swap de 2 GB para proteção contra picos de memória..."
if ! swapon --show | grep -q "/swapfile"; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  if ! grep -q "/swapfile" /etc/fstab; then
    echo "/swapfile none swap sw 0 0" >> /etc/fstab
  fi
  sysctl vm.swappiness=10
  echo "vm.swappiness=10" > /etc/sysctl.d/99-sbm-swap.conf
fi

echo "[3/5] Instalando Docker Engine e Docker Compose v2..."
if ! command -v docker >/dev/null 2>&1; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
  chmod a+r /etc/apt/keyrings/docker.gpg
  echo \
    "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
    $(. /etc/os-release && echo "$VERSION_CODENAME") stable" > /etc/apt/sources.list.d/docker.list
  apt-get update -y
  DEBIAN_FRONTEND=noninteractive apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
  usermod -aG docker "${SUDO_USER:-ubuntu}" || true
fi

echo "[4/5] Configurando Firewall UFW (apenas 22, 80 e 443)..."
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp comment "SSH (restringir tambem por IP no Firewall do Lightsail)"
ufw allow 80/tcp comment "HTTP -> redirect HTTPS"
ufw allow 443/tcp comment "HTTPS"
ufw --force enable

echo "[5/5] Endurecendo SSH (somente chave, sem root)..."
cat > /etc/ssh/sshd_config.d/99-sbm-hardening.conf << 'EOF'
PasswordAuthentication no
PermitRootLogin no
PubkeyAuthentication yes
X11Forwarding no
EOF
systemctl reload ssh || systemctl reload sshd || true

echo "Provisionamento concluído! Próximos passos:"
echo "  1. No console do Lightsail, restrinja a porta 22/TCP apenas ao seu IP."
echo "  2. Configure o arquivo .env com DOMAIN_NAME, senhas fortes e chaves AWS S3."
echo "  3. Suba a aplicação: docker compose -f docker-compose.prod.yml up -d --build"
