#!/bin/bash
ORIENTACAO=$(python3 -c "import json;print(json.load(open('/opt/player/config.json')).get('orientacao','horizontal'))")
ROTACAO=$(python3 -c "import json;print(json.load(open('/opt/player/config.json')).get('rotacao','right'))")
SAIDA=$(xrandr | grep " connected" | head -n1 | cut -d' ' -f1)
if [ "$ORIENTACAO" = "vertical" ]; then xrandr --output "$SAIDA" --rotate "$ROTACAO" --mode 1920x1080; else xrandr --output "$SAIDA" --rotate normal --mode 1920x1080; fi
