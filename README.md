# codexmaster-vip

**CODEXMASTER VIP** menu files.

- `BRPlayerCharacterBase.lua` — BGMI `BRPlayerCharacterBase` with the in-game Lua menu.
  Branding `CODEXMASTER VIP`, config global `_G.CodexConfig`.
- `meow_online_lua.lua` — single-file online panel client, branded **CODEXMASTER**,
  new logo embedded, **BUY KEY** opens `https://raj.lvgames.shop/connect`.

## Login (Kuro panel)

`meow_online_lua.lua` now talks to the Kuro panel directly — no RSA/JWT, no extra bypass:

```
POST https://raj.lvgames.shop/connect
     game=PUBG&user_key=<key>&serial=<device id>
 -> { "status": true, "data": { "real": "...", "token": "<md5>", ... } }
```

The client rebuilds `game-user_key-serial-staticWords`, checks `md5()` equals `token`,
then activates. The panel is re-checked every 5 minutes (expiry / block / device).

Editable settings at the top of `meow_online_lua.lua`:

| Field | Meaning |
| --- | --- |
| `ConnectionURL` | panel endpoint (`.../connect`) |
| `Game` / `GameAlternates` | panel game name used when the key was created |
| `StaticWords` | panel `staticWords` secret (token check) |
| `DisplayName` / `Telegram` | in-menu branding |
