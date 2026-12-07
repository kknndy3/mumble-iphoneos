# Mumble New (App Store, "Mumble for iOS 1.5.2 (15235)") vs mumble.kernfama.com — 2026-12-06

| Test | Result |
|---|---|
| Hear server while app backgrounded (banner + audio) | PASS 11:59 |
| BT headphones output | PASS |
| BT headset mic (rms -27 dBFS vs -42 phone mic) | PASS 12:00 |
| Receive while screen locked (~30s) | PASS 12:03 |
| Transmit while locked (voice activation) | PASS (Kyle) |
| Long lock (10 min) | FAIL: held ~8 min (5-min beep OK), then a Wi-Fi blip at 12:14 → one auto-reconnect, dropped again 12:14:41 and gave up; app was back on its server list when opened. Something earlier still showed "connected" (indicator?) |
| Wi-Fi -> cellular handoff (locked, Wi-Fi off via Control Center) | PASS 12:24: 2 quick Wi-Fi reconnects then on cellular at +18s; beep heard 12:25 |
| Network returns (Airplane ~30s, off) | PASS: server timeout 12:27:45, auto-reconnect on cellular 12:28:41, stable; app played its own beeps meanwhile |
| Headset button PTT | pending |

Notes: before accepting an in-app permission (~11:55) the client flapped (phone-initiated disconnect every 1-80s, ~30x). Stable since 11:57:55.
