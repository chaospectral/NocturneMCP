# THIRD_PARTY_LICENSES

| Component | Use | Licence | Copied code? |
|---|---|---|---|
| NeoCP (bridge to Cubase) | separate installation with MusicAI, called as it is | see its folder | no |
| DAWproject schema (`Project.xsd`, `MetaData.xsd`, Bitwig) | bundled for validation in `src/nocturne/export/` | MIT (c) 2020 Bitwig (`DAWPROJECT_SCHEMA_LICENSE.txt`) | schema files only |
| MCP Python SDK, pydantic, mido, numpy, scipy, soundfile (libsndfile), lxml, pytest | dependencies | MIT / BSD / LGPL (libsndfile, loaded dynamically) | no |
| MusicAI (the user's own) | independent server | user-owned | no |

BS.1770-4 K-weighting is implemented from the public standard, the filters of the guitar chain from the common biquad formulas.
