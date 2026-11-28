# Contributing to Project Bluefin Homeserver

Thank you for contributing! This repository follows the [`kubestellar/console-marketplace`](https://github.com/kubestellar/console-marketplace) structure and schema for KubeStellar Console dashboards, card presets, and themes.

## Quick Start

1. Fork `projectbluefin/homeserver`
2. Add your dashboard, card preset, or theme
3. Register it in `registry.json`
4. Run `python3 scripts/validate.py`
5. Open a pull request

## Submitting a Dashboard

1. Create a kebab-case directory under `dashboards/`:
   ```text
   dashboards/my-dashboard/dashboard.json
   ```
2. Use the `kc-dashboard-v1` format with a 12-column layout (`x >= 0`, `y >= 0`, `w >= 1`, `h >= 1`, `x + w <= 12`) and `snake_case` `card_type` values supported by KubeStellar Console.
3. Add a matching entry to `items` in `registry.json`:
   ```json
   {
     "id": "my-dashboard",
     "name": "My Dashboard",
     "description": "Short 1-2 sentence description.",
     "author": "your-github-username",
     "version": "1.0.0",
     "downloadUrl": "https://raw.githubusercontent.com/projectbluefin/homeserver/main/dashboards/my-dashboard/dashboard.json",
     "tags": ["bluefin-server", "monitoring"],
     "cardCount": 6,
     "type": "dashboard"
   }
   ```
4. Validate locally:
   ```bash
   python3 scripts/validate.py
   ```
