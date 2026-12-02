# Development Home Assistant

A throwaway Home Assistant in Docker for trying the integration. It runs in WSL
Docker; nothing is stored in the repository except `config/configuration.yaml`.

1. Build the dashboard card (otherwise the integration loads, but the card is
   missing): `wsl -- bash -l scripts/wsl_card.sh`
2. Start it: `docker compose -f dev/compose.yaml up -d`, then open
   http://localhost:8123 and finish onboarding.
3. Add the core Roborock integration. This needs your own Roborock account;
   the credentials stay in `dev/config` and are never committed.
4. Add Roborock Clean History.
5. Stop it when done: `docker compose -f dev/compose.yaml down`.

The integration folder is bind-mounted into `/config/custom_components`, so
edits show up after a Home Assistant restart.

Never commit `dev/config` contents (tokens, `.storage`). Everything there is
git-ignored except `configuration.yaml`.
