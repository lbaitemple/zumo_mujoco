# Browser verification
Build completed with Vite. Local Chromium served the actual static site and
loaded the packaged MuJoCo 4.2.0 WASM and seed. CPU smoke:
- Initialized simulation, match step produced a real reward and sensor data.
- Two arenas, 32 steps each, one PPO update, 64 committed transitions.
- Completed 2-match baseline and post-update validation.
- Independent 4-match random-opponent test finished (1 win, 0 losses, 3 draws).
  This is a tiny software test, **not** evidence of target performance.
- Downloaded NPZ and JSON; reloaded JSON; native Python Actor.load accepted
  the browser NPZ (10,32,32,2).
- Mac command generator produced init/train/test commands.
- All 11 existing native Python unit tests passed.
- No physical Zumo, Apple M3, or hardware WebGPU device was tested here.

Reproduce browser engine CPU smoke after npm ci using `node smoke-node.mjs`
from web/. This uses the same worker code with a Node adapter for static assets.
The UI was also checked in a headless Chromium browser. Screenshots show the
actual lab; they are not evidence of a performance target.

## Browser-first import/export update
The rebuilt static site was tested again in local headless Chromium. The
browser completed a 64-transition CPU PPO update and a 4-match independent
test, exported a tested ZIP, saved JSON, restored settings from JSON, and
re-imported tested_actor.npz. The ZIP contained all eight expected entries
and passed the archive integrity check. Its evaluation correctly reported
TARGET NOT MET (one win, zero losses, three draws in this short smoke test).
The extracted header was compiled with desktop g++ and passed all eight
numerical test vectors; the NPZ also loaded in the native Python Actor.
This validates file interchange and desktop numerical inference, not an
Arduino upload, real-world robot behavior or Mac GPU acceleration.
