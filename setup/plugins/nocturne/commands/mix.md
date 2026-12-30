---
description: Mix the piece open in Cubase («микшируем», «сводим») - phase, frequency conflicts, resonances, saturation, dynamics, with proof
argument-hint: "[folder with an export of all tracks, or nothing]"
---

The whole mixing pass for the project that is open in Cubase 16, with the Nocturne MCP server. Request or folder: $ARGUMENTS

1. `workflow_mix_project` without `folder` gives the process and how to export. Follow it from step 0 to the end.
2. Copy of the project first, then an export of all channels, then `workflow_mix_project(folder=...)`.
3. Treat in this order: phase, frequencies, resonances, saturation, dynamics. Show the treatment as a table once.
4. Export again and call `workflow_mix_project(folder=new, before=old)`. Work off its warnings: lost level, flattened peaks, new clipping.
5. Never without asking: notes, automation, main bus, plug-ins the user has set. No limiter, no brick.
6. Say what was measured and what did not improve. The verdict belongs to the user's ears.
