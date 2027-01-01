# 2.0.0 · English and Russian bot interface

- Telegram language detection, personal language selection and persistent settings.
- Legacy wg-easy session API and opt-in v15 Basic authentication per server.
- Paginated server list, RX/TX counters, confirmation before deletion and server-bound controls.
- Optional reminder messages on days 3, 1 and 0. No automatic disconnection.
- Local PNG generation from WireGuard configurations without Cairo.
- SQLite client records retained. Server operations checked before updating local records.
- Docker Compose, offline tests and MIT license.

Back up the complete database directory before upgrading. Keep existing server keys.
Run /start after upgrading to replace old Telegram buttons.
