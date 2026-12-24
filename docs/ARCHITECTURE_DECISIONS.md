# ARCHITECTURE_DECISIONS

1. **One host.** Nocturne knows Cubase only. No abstraction over several DAWs: every rule was measured in Cubase 16.0.5.
2. **The project (IR) is independent of the file format.** Beats are the time base. Clips record `source` and `locked`; generators never overwrite locked material.
3. **Theory is local and deterministic.** Seeds are stored. The client plans, Nocturne computes. Harmony and counterpoint are searches over scored candidates.
4. **Sounds are measured, not guessed.** Profiles come only from exported audio. Without them a style profile is used and named as an assumption.
5. **No invented interfaces.** A `.cpr` is neither read nor written. Chord Track, Arranger Track, automation and audio export have no interface: they are steps for the user.
6. **Changes in the open project**: plan, the user's yes (`confirm=true`), change, read back, take back what does not match. Saving stays with the user.
7. **The bridge is not modified.** The worker uses the installed NeoCP package as it is.
8. **Channel 1 for melodic tracks** (`midi/channels.py`): multitimbral instruments load the first sound there. Drums keep their channel.
9. **Key switches or Expression Map, never both** on one guitar track: the switches would come twice.
10. **Guitar sound as files, not as a plug-in.** The former effects ran in another host. A VST3 of our own is not worth it while amp plug-ins exist; the chain stays as an offline process and as starting values for inserts.
