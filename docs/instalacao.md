# Instalacao

1. Orange Pi 3 LTS com Armbian Debian Bookworm Minimal no eMMC.
2. Instale chromium, python3, ffmpeg e Tailscale.
3. Copie `player/` para `/opt/player`, crie `config.json` a partir do exemplo.
4. Ative os servicos systemd `player` e `kiosk` descritos na conversa/docs.
5. Na VPS, instale `api/requirements.txt` e rode uvicorn atras de HTTPS.
6. Acesse `/painel`, cadastre TVs, anunciantes e campanhas horizontal/vertical.
