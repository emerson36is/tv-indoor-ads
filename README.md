# TV Indoor Ads

Rede de TV Indoor comercial para estabelecimentos, com player em Orange Pi, campanhas horizontal e vertical, ultimas noticias e relatorio de exibicoes para o anunciante.

## Como funciona

- **Player (Orange Pi, Armbian/Debian):** Chromium em modo kiosk, toca video e imagem offline, sincroniza playlist quando tem internet e registra cada exibicao.
- **API (FastAPI):** cadastra TVs, anunciantes e campanhas, entrega a playlist certa para cada TV e recebe heartbeat e exibicoes.
- **Painel:** cadastro visual de TV, anunciante e campanha, com arte separada para TV horizontal e vertical.
- **Noticias:** ticker continuo e tela de Ultimas Noticias a cada X anuncios, com portal escolhido por TV: G1, G1 Alagoas, UOL, R7 ou GazetaWeb.
- **Orientacao:** a mesma rede mistura TV horizontal e vertical; cada TV recebe a arte no formato dela.

## Estrutura

- `player/` player do Orange Pi
- `api/` API, painel e relatorios
- `docs/` instalacao, operacao e comercial

## Inicio rapido

Veja `docs/instalacao.md`.

## Seguranca

Nunca suba `player/config.json`, `.env`, `dados.db` ou midias de anunciantes. O `.gitignore` ja bloqueia esses arquivos.
