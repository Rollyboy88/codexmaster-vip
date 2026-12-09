# codexmaster-vip

**CODEXMASTER VIP** menu files.

- `BRPlayerCharacterBase.lua` — BGMI `BRPlayerCharacterBase` with the in-game Lua menu.
  Branding `CODEXMASTER VIP`, config global `_G.CodexConfig`.
- `meow_online_lua.lua` — single-file online panel client, branded **CODEXMASTER**,
  new logo embedded, **BUY KEY** opens `https://raj.lvgames.shop/connect`.

## Login (Kuro panel)

Sirf ek cheez badalni hai — file ke top par:

```lua
ConnectionURL = "https://raj.lvgames.shop/connect",
```

Uske alawa kuch nahi (game `PUBG`, panel `staticWords`, RSA, key-id — kuch bhi nahi).

Login flow:

```
POST <ConnectionURL>
     game=PUBG&user_key=<key>&serial=<device id>
 -> { "status": true, "data": { "real": "...", "token": "<md5>", ... } }
```

- `token == md5(real)` client me check hota hai (panel secret client me nahi rakha)
- `real` ka prefix `PUBG-<key>-<serial>-` match hona zaroori hai
- Login ke baad har 5 minute panel recheck (expired / blocked / device limit)
- Key expiry `data.expired_date` se li jati hai
