# THIRD_PARTY_LICENSES

| Component | How RMIM uses it | Licence | Copied code? |
|---|---|---|---|
| reaper-daemon (wretcher207) | runtime dependency: the REAPER bridge (separate install, unmodified); RMIM speaks its documented file protocol | MIT © 2026 David Russell | no |
| DAWproject schema `Project.xsd`, `MetaData.xsd` (Bitwig) | bundled for validation in `src/rmim/export/` | MIT © 2020 Bitwig (`DAWPROJECT_SCHEMA_LICENSE.txt`) | schema files only |
| MCP Python SDK | dependency | MIT | no |
| pydantic, mido, numpy, scipy, soundfile (libsndfile), lxml, pytest | dependencies | MIT / BSD / LGPL (libsndfile, dynamically loaded) / BSD | no |
| Reaper-MCP (xDarkzx), TwelveTake, bonfire, Orpheus, dschuler36 | studied for design ideas only | Apache-2.0 / MIT | no |
| reascript-mcp (cclawton) | studied only | no licence (all rights reserved) | no |
| DawVert | not used; may be invoked as an external tool by the user | GPL-3.0 | no |
| MusicAI (user's own) | not imported; independent server | user-owned | no |

BS.1770-4 K-weighting coefficients are public-standard formulas (implemented from the standard's definitions).
