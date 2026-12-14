# Tindahan

**A self-hostable store for small shops.**

[![License: AGPL-3.0-or-later](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](LICENSE)
[![Status: early development](https://img.shields.io/badge/status-early%20development-orange)](#status)


Tindahan is a self-hosted online store for a single shop. Run it on your own server, add your items, and you have a working store website in minutes — no platform fees, no account required, and your data stays on your machine.

It's **API-first**. The included storefront is only one way to use it: you can point your own frontend at the API, or connect your own tools to read your orders and sales data.

### Built for shop owners

- **Self-hosted** — your server, your data. No subscription, no middleman.
- **One shop, fully equipped** — catalog, cart, guest checkout, orders, inventory.
- **Headless-ready** — everything the built-in UI does is available over the REST API, so you can use your own frontend.
- **Extend with your own tools** *(planned)* — analytics and sales-statistics endpoints so you can pull reports into your own dashboards.

## Status

🚧 **Early development.** The data model and API are being built; expect breaking changes. Not ready for production yet.

## Project structure

```
apps/store-api/   FastAPI backend
apps/store-web/   Next.js storefront + dashboard
docker-compose.yml
```

## Requirements

- Docker and Docker Compose

For local development without Docker: Python 3.15+, [uv](https://docs.astral.sh/uv/).

## License

Tindahan is licensed under the **GNU Affero General Public License v3.0 or later** (`AGPL-3.0-or-later`). The full text is in [LICENSE](LICENSE).

In plain English:
- ✅ **Self-host it for your own store — free, forever.**
- ✅ Read, modify, and share the code.
- ⚠️ If you modify it and let others use it over a network, you must publish your changes under the same license.
