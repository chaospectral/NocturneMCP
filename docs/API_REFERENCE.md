# API_REFERENCE — JSON Schemas of all Nocturne operations


## `arpeggio_generate`

Arpeggiator over chords (up/down/updown/random/order, octaves, gate, ratchets, accents).

```json
{
 "properties": {
  "chords": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Chords",
   "type": "array"
  },
  "rate": {
   "default": 0.25,
   "title": "Rate",
   "type": "number"
  },
  "direction": {
   "default": "up",
   "title": "Direction",
   "type": "string"
  },
  "octaves": {
   "default": 1,
   "title": "Octaves",
   "type": "integer"
  },
  "gate": {
   "default": 0.8,
   "title": "Gate",
   "type": "number"
  },
  "ratchet_prob": {
   "default": 0.0,
   "title": "Ratchet Prob",
   "type": "number"
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  },
  "pitch_range": {
   "anyOf": [
    {
     "items": {
      "type": "integer"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Pitch Range"
  }
 },
 "required": [
  "chords"
 ],
 "type": "object"
}
```

## `arrangement_analyze`

Dramaturgy analysis: intensity curve, entries/exits, climax position, contrast, verbatim repetition.

```json
{
 "properties": {},
 "type": "object"
}
```

## `arrangement_compare_variants`

Compare stored arrangement/harmony variants of the project.

```json
{
 "properties": {
  "family": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Family"
  }
 },
 "type": "object"
}
```

## `arrangement_create`

Create a full arrangement (form A/B/C/D…, intensity curve, instrument entries/exits, transitions) — alias of composition_generate with an explicit section plan.

```json
{
 "properties": {
  "sections": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Sections",
   "type": "array"
  },
  "title": {
   "default": "Nocturne Arrangement",
   "title": "Title",
   "type": "string"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "root": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Root"
  },
  "mode": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Mode"
  },
  "tempo": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tempo"
  },
  "seed": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Seed"
  },
  "roles": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Roles"
  }
 },
 "required": [
  "sections"
 ],
 "type": "object"
}
```

## `arrangement_develop_section`

Develop one section (new seed / intensity / mode), keeping user-edited parts.

```json
{
 "properties": {
  "block": {
   "title": "Block",
   "type": "string"
  },
  "seed": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Seed"
  },
  "intensity": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Intensity"
  },
  "mode": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Mode"
  }
 },
 "required": [
  "block"
 ],
 "type": "object"
}
```

## `arrangement_orchestrate`

Show orchestration per section (which roles play, registers, densities) and role thresholds.

```json
{
 "properties": {},
 "type": "object"
}
```

## `arrangement_suggest_improvements`

Concrete improvement suggestions for the arrangement.

```json
{
 "properties": {},
 "type": "object"
}
```

## `audio_analyze`

Full measurement of an audio file (loudness, true peak, dynamics, spectrum, MFCC, chroma, HPSS, onsets, stereo, clipping, DC).

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  },
  "pitch": {
   "default": false,
   "title": "Pitch",
   "type": "boolean"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `audio_analyze_dynamics`

Dynamics: LUFS-I/short-term/momentary, LRA, RMS, peak, true peak, crest, dynamic range.

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `audio_analyze_spectrum`

Spectral analysis only (centroid, roll-off, flatness, flux, bands, MFCC, chroma).

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `audio_analyze_stereo`

Stereo: correlation, balance, side/mid, mono compatibility.

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `audio_compare`

Compare two renders (before/after or A/B): loudness, peak, spectrum bands, MFCC timbre distance, correlation.

```json
{
 "properties": {
  "path_a": {
   "title": "Path A",
   "type": "string"
  },
  "path_b": {
   "title": "Path B",
   "type": "string"
  }
 },
 "required": [
  "path_a",
  "path_b"
 ],
 "type": "object"
}
```

## `audio_detect_masking`

Spectral masking between two renders (per band overlap and dominance).

```json
{
 "properties": {
  "path_a": {
   "title": "Path A",
   "type": "string"
  },
  "path_b": {
   "title": "Path B",
   "type": "string"
  }
 },
 "required": [
  "path_a",
  "path_b"
 ],
 "type": "object"
}
```

## `audio_encode_mp3`

Make an MP3 of an exported WAV for listening elsewhere; the file is read back.

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  },
  "name": {
   "default": "",
   "title": "Name",
   "type": "string"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `automation_bind`

Bind a planned lane (e.g. filter_cutoff) to a parameter that the plug-in in Cubase really has. cubase_track and slot: where the plug-in is.

```json
{
 "properties": {
  "track": {
   "title": "Track",
   "type": "string"
  },
  "lane_id": {
   "title": "Lane Id",
   "type": "string"
  },
  "cubase_track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Cubase Track"
  },
  "slot": {
   "default": 0,
   "title": "Slot",
   "type": "integer"
  }
 },
 "required": [
  "track",
  "lane_id"
 ],
 "type": "object"
}
```

## `automation_create`

Create an automation lane in the IR (volume, pan, plugin param) with musical curve shapes (linear, s-curve, exponential, LFO, tempo-synced, slow evolution).

```json
{
 "properties": {
  "track": {
   "title": "Track",
   "type": "string"
  },
  "target": {
   "enum": [
    "volume",
    "pan",
    "plugin_param",
    "send",
    "width"
   ],
   "title": "Target",
   "type": "string"
  },
  "start_beat": {
   "title": "Start Beat",
   "type": "number"
  },
  "end_beat": {
   "title": "End Beat",
   "type": "number"
  },
  "shape": {
   "default": "linear",
   "enum": [
    "linear",
    "s_curve",
    "exponential",
    "step",
    "lfo",
    "slow_evolution"
   ],
   "title": "Shape",
   "type": "string"
  },
  "start_value": {
   "default": 0.3,
   "title": "Start Value",
   "type": "number"
  },
  "end_value": {
   "default": 0.8,
   "title": "End Value",
   "type": "number"
  },
  "cycles": {
   "default": 4.0,
   "title": "Cycles",
   "type": "number"
  },
  "param_name": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Param Name"
  },
  "param_index": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Param Index"
  },
  "resolution_beats": {
   "default": 1.0,
   "title": "Resolution Beats",
   "type": "number"
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  }
 },
 "required": [
  "track",
  "target",
  "start_beat",
  "end_beat"
 ],
 "type": "object"
}
```

## `automation_generate_evolution`

Slow evolving modulation across a block for a track (macro/filter/width).

```json
{
 "properties": {
  "track": {
   "title": "Track",
   "type": "string"
  },
  "block": {
   "title": "Block",
   "type": "string"
  },
  "target": {
   "default": "plugin_param",
   "enum": [
    "plugin_param",
    "volume",
    "pan"
   ],
   "title": "Target",
   "type": "string"
  },
  "param_name": {
   "default": "filter_cutoff",
   "title": "Param Name",
   "type": "string"
  },
  "depth": {
   "default": 0.3,
   "title": "Depth",
   "type": "number"
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  }
 },
 "required": [
  "track",
  "block"
 ],
 "type": "object"
}
```

## `automation_generate_transition`

Transition automation between two blocks (filter/reverb/volume).

```json
{
 "properties": {
  "from_block": {
   "title": "From Block",
   "type": "string"
  },
  "to_block": {
   "title": "To Block",
   "type": "string"
  },
  "kind": {
   "default": "filter_sweep",
   "enum": [
    "filter_sweep",
    "reverb_tail",
    "timbral_morph"
   ],
   "title": "Kind",
   "type": "string"
  }
 },
 "required": [
  "from_block",
  "to_block"
 ],
 "type": "object"
}
```

## `automation_steps`

The planned automation of a track as a table to draw in Cubase: lane, bar, beat, value in percent, shape of the curve. Nocturne does not write automation into Cubase.

```json
{
 "properties": {
  "track": {
   "title": "Track",
   "type": "string"
  }
 },
 "required": [
  "track"
 ],
 "type": "object"
}
```

## `bassline_generate`

Bass part from chords (pedal, root, root_fifth, ostinato, arpeggiated, berlin_sequence, synthwave, modal_walk, drone).

```json
{
 "properties": {
  "chords": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Chords",
   "type": "array"
  },
  "root": {
   "title": "Root",
   "type": "string"
  },
  "mode": {
   "title": "Mode",
   "type": "string"
  },
  "kind": {
   "default": "root",
   "title": "Kind",
   "type": "string"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  },
  "pitch_range": {
   "anyOf": [
    {
     "items": {
      "type": "integer"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Pitch Range"
  },
  "timbre_profile": {
   "anyOf": [
    {
     "additionalProperties": true,
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Timbre Profile"
  },
  "tempo_bpm": {
   "default": 90,
   "title": "Tempo Bpm",
   "type": "number"
  }
 },
 "required": [
  "chords",
  "root",
  "mode"
 ],
 "type": "object"
}
```

## `composition_analyze`

Analyse material (notes or current block): modes with confidence, phrases, motifs, contour.

```json
{
 "properties": {
  "notes": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Notes"
  },
  "block": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Block"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  }
 },
 "type": "object"
}
```

## `composition_choose`

Make a draft of composition_explore the current project.

```json
{
 "properties": {
  "variant_id": {
   "title": "Variant Id",
   "type": "integer"
  }
 },
 "required": [
  "variant_id"
 ],
 "type": "object"
}
```

## `composition_create_block`

Create a CompositionBlock (section/phrase/motif) with tonal centre, mode, function and intensity.

```json
{
 "properties": {
  "name": {
   "title": "Name",
   "type": "string"
  },
  "start_bar": {
   "title": "Start Bar",
   "type": "integer"
  },
  "bars": {
   "title": "Bars",
   "type": "integer"
  },
  "function": {
   "default": "theme_a",
   "title": "Function",
   "type": "string"
  },
  "root": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Root"
  },
  "mode": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Mode"
  },
  "intensity": {
   "default": 0.5,
   "title": "Intensity",
   "type": "number"
  },
  "level": {
   "default": "section",
   "enum": [
    "composition",
    "section",
    "phrase",
    "motif"
   ],
   "title": "Level",
   "type": "string"
  },
  "parent": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Parent"
  }
 },
 "required": [
  "name",
  "start_bar",
  "bars"
 ],
 "type": "object"
}
```

## `composition_develop_block`

Regenerate the generated (unlocked) parts of a block with a new seed / intensity / mode; user parts are kept.

```json
{
 "properties": {
  "block": {
   "title": "Block",
   "type": "string"
  },
  "seed": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Seed"
  },
  "intensity": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Intensity"
  },
  "mode": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Mode"
  },
  "root": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Root"
  },
  "boldness": {
   "default": 0.5,
   "title": "Boldness",
   "type": "number"
  },
  "avoid_old_harmony": {
   "default": true,
   "title": "Avoid Old Harmony",
   "type": "boolean"
  }
 },
 "required": [
  "block"
 ],
 "type": "object"
}
```

## `composition_explore`

Several drafts that are unlike each other and unlike older pieces: many are composed, those farthest apart in harmony, form, melody and scoring are kept. boldness 0..1 = how far from the usual form of the style. Each comes with form, scales, chords and a MIDI file to listen to; nothing becomes a project until composition_choose. Leave out root, mode, tempo, roles and sections where the user has no wish: they are varied then, away from the keys of the latest pieces.

```json
{
 "properties": {
  "title": {
   "default": "Nocturne Piece",
   "title": "Title",
   "type": "string"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "root": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Root"
  },
  "mode": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Mode"
  },
  "tempo": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tempo"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "bars": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Bars"
  },
  "sections": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Sections"
  },
  "roles": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Roles"
  },
  "melody": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Melody"
  },
  "concept": {
   "default": "",
   "title": "Concept",
   "type": "string"
  },
  "boldness": {
   "default": 0.7,
   "title": "Boldness",
   "type": "number"
  },
  "count": {
   "default": 4,
   "title": "Count",
   "type": "integer"
  },
  "pool": {
   "default": 14,
   "title": "Pool",
   "type": "integer"
  },
  "avoid_old_harmony": {
   "default": true,
   "title": "Avoid Old Harmony",
   "type": "boolean"
  },
  "reviewed_pairs": {
   "anyOf": [
    {
     "items": {
      "items": {
       "type": "string"
      },
      "type": "array"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Reviewed Pairs"
  }
 },
 "type": "object"
}
```

## `composition_generate`

Compose a complete multi-section piece (harmony, melody, counterpoint, bass, rhythm, transitions, modulations, automation) into the IR. Without seed every call gives another piece; the seed used is returned. boldness 0..1 = how far form, lengths, entries, centres, harmonic rhythm, bass and drone leave the usual form of the style (0 = always that form). avoid_old_harmony: chord turns of older pieces are avoided, and the answer names what still repeats. Without root or mode they are thrown too, away from the keys of the latest pieces. For a choice of several use composition_explore.

```json
{
 "properties": {
  "title": {
   "default": "Nocturne Piece",
   "title": "Title",
   "type": "string"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "root": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Root"
  },
  "mode": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Mode"
  },
  "tempo": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tempo"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "bars": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Bars"
  },
  "sections": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Sections"
  },
  "roles": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Roles"
  },
  "seed": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Seed"
  },
  "style_params": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "number"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Style Params"
  },
  "use_timbre_profiles": {
   "default": true,
   "title": "Use Timbre Profiles",
   "type": "boolean"
  },
  "concept": {
   "default": "",
   "title": "Concept",
   "type": "string"
  },
  "melody": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Melody"
  },
  "style_blend": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "number"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Style Blend"
  },
  "reviewed_pairs": {
   "anyOf": [
    {
     "items": {
      "items": {
       "type": "string"
      },
      "type": "array"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Reviewed Pairs"
  },
  "boldness": {
   "default": 0.5,
   "title": "Boldness",
   "type": "number"
  },
  "avoid_old_harmony": {
   "default": true,
   "title": "Avoid Old Harmony",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `composition_generate_variants`

Generate and store alternative versions (harmony / melody) of a block as A/B variants in project memory.

```json
{
 "properties": {
  "block": {
   "title": "Block",
   "type": "string"
  },
  "family": {
   "default": "harmony",
   "enum": [
    "harmony",
    "melody"
   ],
   "title": "Family",
   "type": "string"
  },
  "count": {
   "default": 3,
   "title": "Count",
   "type": "integer"
  },
  "seed": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Seed"
  }
 },
 "required": [
  "block"
 ],
 "type": "object"
}
```

## `composition_import_melody`

Import a melody (notes or a .mid file) into a block; analyses modes with confidence when none is given.

```json
{
 "properties": {
  "block": {
   "title": "Block",
   "type": "string"
  },
  "notes": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Notes"
  },
  "midi_path": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Midi Path"
  },
  "track_index": {
   "default": 1,
   "title": "Track Index",
   "type": "integer"
  },
  "harmonize": {
   "default": true,
   "title": "Harmonize",
   "type": "boolean"
  },
  "style": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Style"
  }
 },
 "required": [
  "block"
 ],
 "type": "object"
}
```

## `composition_rate`

Keep what the user thinks of a piece or draft: rating 1..5 and why, in his words. The current project, or variant_id of a draft. composition_explore then stays away from what is like the disliked ones; it does not copy the liked ones. Only after the user has listened and said it.

```json
{
 "properties": {
  "rating": {
   "title": "Rating",
   "type": "integer"
  },
  "why": {
   "default": "",
   "title": "Why",
   "type": "string"
  },
  "variant_id": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Variant Id"
  }
 },
 "required": [
  "rating"
 ],
 "type": "object"
}
```

## `composition_switch_variant`

Activate a stored variant (harmony/melody) in the IR; the original is preserved.

```json
{
 "properties": {
  "variant_id": {
   "title": "Variant Id",
   "type": "integer"
  }
 },
 "required": [
  "variant_id"
 ],
 "type": "object"
}
```

## `composition_taste`

What the user liked and disliked so far: judged pieces with his reasons, and what the liked and the disliked have in common. A few judgements are no taste: the count is given.

```json
{
 "properties": {},
 "type": "object"
}
```

## `composition_validate`

Validate musical quality: ranges, counterpoint metrics, voice-leading, dissonance per block.

```json
{
 "properties": {},
 "type": "object"
}
```

## `counterpoint_check`

Check two lines: motion types, parallels, crossings, strong-beat dissonance, rhythmic independence.

```json
{
 "properties": {
  "upper": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Upper",
   "type": "array"
  },
  "lower": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Lower",
   "type": "array"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "allow_parallels": {
   "default": false,
   "title": "Allow Parallels",
   "type": "boolean"
  }
 },
 "required": [
  "upper",
  "lower"
 ],
 "type": "object"
}
```

## `counterpoint_generate`

Generate counterpoint variants (roles: atmospheric_slow, active, ostinato, pedal, imitation, canon, rhythmic_independent).

```json
{
 "properties": {
  "melody": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Melody",
   "type": "array"
  },
  "root": {
   "title": "Root",
   "type": "string"
  },
  "mode": {
   "title": "Mode",
   "type": "string"
  },
  "role": {
   "default": "atmospheric_slow",
   "title": "Role",
   "type": "string"
  },
  "position": {
   "default": "below",
   "enum": [
    "below",
    "above"
   ],
   "title": "Position",
   "type": "string"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "chords": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Chords"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "variants": {
   "default": 3,
   "title": "Variants",
   "type": "integer"
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  },
  "tempo_bpm": {
   "default": 80.0,
   "title": "Tempo Bpm",
   "type": "number"
  },
  "melody_timbre": {
   "anyOf": [
    {
     "additionalProperties": true,
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Melody Timbre"
  },
  "counter_timbre": {
   "anyOf": [
    {
     "additionalProperties": true,
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Counter Timbre"
  },
  "pitch_range": {
   "anyOf": [
    {
     "items": {
      "type": "integer"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Pitch Range"
  }
 },
 "required": [
  "melody",
  "root",
  "mode"
 ],
 "type": "object"
}
```

## `counterpoint_generate_timbre_aware`

Timbre-aware counterpoint: uses stored TimbreProfiles of the melody and counter instruments (attack, release, spectral overlap).

```json
{
 "properties": {
  "melody": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Melody",
   "type": "array"
  },
  "root": {
   "title": "Root",
   "type": "string"
  },
  "mode": {
   "title": "Mode",
   "type": "string"
  },
  "melody_role": {
   "default": "lead",
   "title": "Melody Role",
   "type": "string"
  },
  "counter_role": {
   "default": "counter",
   "title": "Counter Role",
   "type": "string"
  },
  "role": {
   "default": "atmospheric_slow",
   "title": "Role",
   "type": "string"
  },
  "position": {
   "default": "below",
   "enum": [
    "below",
    "above"
   ],
   "title": "Position",
   "type": "string"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "tempo_bpm": {
   "default": 80.0,
   "title": "Tempo Bpm",
   "type": "number"
  },
  "variants": {
   "default": 3,
   "title": "Variants",
   "type": "integer"
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  }
 },
 "required": [
  "melody",
  "root",
  "mode"
 ],
 "type": "object"
}
```

## `cubase_archive_compare`

Compare two track archives, track by track: notes and automation points. Proves that an imported copy arrived (before = the written file, after = a new export from Cubase), or shows what changed between two versions of a project. tracks = {name before: name after} for renamed ones. Reads files only.

```json
{
 "properties": {
  "before": {
   "title": "Before",
   "type": "string"
  },
  "after": {
   "title": "After",
   "type": "string"
  },
  "tracks": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "string"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tracks"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  }
 },
 "required": [
  "before",
  "after"
 ],
 "type": "object"
}
```

## `cubase_archive_read`

Read a track archive that Cubase wrote (File > Export > Selected Tracks, .xml): tracks, plug-ins, notes of MIDI parts and patterns, every automation curve with its points (also written as CSV). Shows leftover points, places where a curve jumps, and curves that the bridge cannot see. track = details of one track. Reads files only.

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  },
  "track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `cubase_archive_write`

Write curves, patterns or notes into a COPY of a track archive that Cubase wrote; importing it saves drawing automation and patterns by mouse. curves = [{track, lane: volume | pan | send 1, or tag and device from cubase_archive_read, points: [{bar, db | value}], whole (default true; false keeps points outside the given bars)}]; patterns = {track: plan_id of cubase_pattern_plan}; notes = {track: MIDI file}. The changed tracks get new names (suffix). The copy is read back and compared; every other track stays as it was. Cubase is not touched: PLAN_ONLY.

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  },
  "curves": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Curves"
  },
  "patterns": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "string"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Patterns"
  },
  "notes": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "string"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Notes"
  },
  "suffix": {
   "default": " new",
   "title": "Suffix",
   "type": "string"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `cubase_capture_mixer`

Note down instruments, inserts and faders of the open Cubase project in the project memory; cubase_export_project puts them into its package.

```json
{
 "properties": {
  "tracks": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tracks"
  }
 },
 "type": "object"
}
```

## `cubase_check_before_export`

Before an export from Cubase: forgotten solo, mutes, armed tracks, cycle, running transport, names that occur twice (stems would get mixed up). mixer=true also looks at every track: empty instrument slot, fader above 0 dB or closed. Reads only.

```json
{
 "properties": {
  "mixer": {
   "default": false,
   "title": "Mixer",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `cubase_check_dependencies`

Run the Import Assistant checks (integrity, plugins, libraries) on an export folder.

```json
{
 "properties": {
  "export_root": {
   "title": "Export Root",
   "type": "string"
  }
 },
 "required": [
  "export_root"
 ],
 "type": "object"
}
```

## `cubase_check_sounding`

Which tracks really sound? Plays a passage of the open project and watches the meters of all tracks: silent ones that are not muted are named. With project_path (the .cpr that is open) Cubase also writes its MIDI file, and a track that is silent although it has notes here is told apart from one without a part. Finds a wrong MIDI channel, a missing sample library, a closed filter. Takes as long as the passage, once per 32 tracks; at most 64 bars.

```json
{
 "properties": {
  "from_bar": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "From Bar"
  },
  "to_bar": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "To Bar"
  },
  "section": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Section"
  },
  "project_path": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Project Path"
  }
 },
 "type": "object"
}
```

## `cubase_compare_projects`

Compare a MIDI file exported back from Cubase with the Nocturne project (note-exact per track name).

```json
{
 "properties": {
  "cubase_midi_path": {
   "title": "Cubase Midi Path",
   "type": "string"
  }
 },
 "required": [
  "cubase_midi_path"
 ],
 "type": "object"
}
```

## `cubase_export_arrangement`

Export arrangement maps (sections, markers, transitions, track structure).

```json
{
 "properties": {},
 "type": "object"
}
```

## `cubase_export_articulations`

Export articulation tables for Expression Maps.

```json
{
 "properties": {
  "maps": {
   "additionalProperties": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Maps",
   "type": "object"
  }
 },
 "required": [
  "maps"
 ],
 "type": "object"
}
```

## `cubase_export_automation`

Export automation (JSON/CSV, CC only for confirmed mappings).

```json
{
 "properties": {},
 "type": "object"
}
```

## `cubase_export_changes`

Hand the refined project back to Cubase: a MIDI file with only the changed and new tracks (named 'Lead (Nocturne 1)', no tempo or markers), to be imported into the open project next to the originals, plus step-by-step instructions. Nothing in Cubase is overwritten.

```json
{
 "properties": {
  "tracks": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tracks"
  }
 },
 "type": "object"
}
```

## `cubase_export_harmony`

Export harmony (guide MIDI, chord/scale/modulation maps, Scaler blocks).

```json
{
 "properties": {},
 "type": "object"
}
```

## `cubase_export_incremental`

INCREMENTAL export against a previous manifest: only changed objects, new versions, diff report; never overwrites Cubase edits.

```json
{
 "properties": {
  "previous_manifest": {
   "title": "Previous Manifest",
   "type": "string"
  }
 },
 "required": [
  "previous_manifest"
 ],
 "type": "object"
}
```

## `cubase_export_midi`

Export only MIDI (COMPOSITION_ONLY).

```json
{
 "properties": {},
 "type": "object"
}
```

## `cubase_export_presets`

Export plugin descriptors/presets and timbre profiles (SOUND_DESIGN).

```json
{
 "properties": {},
 "type": "object"
}
```

## `cubase_export_project`

Export the project as a package for a new Cubase 16 Pro project (default EDITABLE_PRODUCTION) and verify the package (EXPORT_VERIFIED).

```json
{
 "properties": {
  "mode": {
   "default": "EDITABLE_PRODUCTION",
   "title": "Mode",
   "type": "string"
  },
  "tracks": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tracks"
  },
  "regions": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Regions"
  },
  "stems": {
   "anyOf": [
    {
     "additionalProperties": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Stems"
  },
  "reference_mix": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Reference Mix"
  },
  "previous_manifest": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Previous Manifest"
  }
 },
 "type": "object"
}
```

## `cubase_export_selected_regions`

SELECTED_REGIONS export (blocks by name).

```json
{
 "properties": {
  "regions": {
   "items": {
    "type": "string"
   },
   "title": "Regions",
   "type": "array"
  }
 },
 "required": [
  "regions"
 ],
 "type": "object"
}
```

## `cubase_export_selected_tracks`

SELECTED_TRACKS export.

```json
{
 "properties": {
  "tracks": {
   "items": {
    "type": "string"
   },
   "title": "Tracks",
   "type": "array"
  }
 },
 "required": [
  "tracks"
 ],
 "type": "object"
}
```

## `cubase_export_stems`

Put audio exported from Cubase into a package (MIXING_STEMS): folder = one export with 'Multiple'. Files are matched to project tracks by name.

```json
{
 "properties": {
  "folder": {
   "title": "Folder",
   "type": "string"
  }
 },
 "required": [
  "folder"
 ],
 "type": "object"
}
```

## `cubase_export_tempo_map`

Tempo map as SMF conductor + JSON (ramps approximated with measured error).

```json
{
 "properties": {},
 "type": "object"
}
```

## `cubase_find_commands`

Search the key commands of Cubase that the bridge can send: words out of category and name (English, as in Edit > Key Commands). allowed=false: Nocturne does not send it.

```json
{
 "properties": {
  "query": {
   "title": "Query",
   "type": "string"
  },
  "limit": {
   "default": 30,
   "title": "Limit",
   "type": "integer"
  }
 },
 "required": [
  "query"
 ],
 "type": "object"
}
```

## `cubase_generate_import_report`

Regenerate the human-readable import report for an export folder.

```json
{
 "properties": {
  "export_root": {
   "title": "Export Root",
   "type": "string"
  }
 },
 "required": [
  "export_root"
 ],
 "type": "object"
}
```

## `cubase_list_changes`

What differs from the last file received from Cubase: changed and new tracks with bar numbers.

```json
{
 "properties": {},
 "type": "object"
}
```

## `cubase_live_apply`

Write the changed tracks into the project OPEN in Cubase. Without confirm=true only the plan: tracks, bars, seconds. Show it to the user and get a yes first. Cubase records the new bars in real time (hands off meanwhile), the previous part stays as a track version, every note is read back and compared, a mismatch is undone. New tracks must be added in Cubase by the user first (same name). The .cpr is not saved.

```json
{
 "properties": {
  "tracks": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tracks"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  },
  "max_seconds": {
   "default": 240,
   "title": "Max Seconds",
   "type": "integer"
  }
 },
 "type": "object"
}
```

## `cubase_live_open`

Work on the project that is OPEN in Cubase, no manual export: reads its notes, controllers, tempo and markers. project_path is the .cpr file (tells the folder; the file itself is not touched). The first call makes a Nocturne project, later calls take over what was edited in Cubase. Then edit with midi_read_track / midi_write_track or generators and write back with cubase_live_apply. Muted tracks are not readable.

```json
{
 "properties": {
  "project_path": {
   "title": "Project Path",
   "type": "string"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "sections": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Sections"
  },
  "on_conflict": {
   "default": "report",
   "enum": [
    "report",
    "cubase",
    "nocturne"
   ],
   "title": "On Conflict",
   "type": "string"
  }
 },
 "required": [
  "project_path"
 ],
 "type": "object"
}
```

## `cubase_live_status`

Is Cubase reachable, and what is in the project open right now: tracks with mute/solo/record state, tempo, position. Reads only.

```json
{
 "properties": {},
 "type": "object"
}
```

## `cubase_open_project`

Open a Cubase project for refinement: reads a MIDI file or DAWproject exported from Cubase (.cpr cannot be read), makes a Nocturne project of it (tracks, tempo, sections from markers, detected scales and chords) and remembers the original. Sections can be given: [{name, bar, bars}]. Then edit with midi_read_track / midi_write_track or any generator, and return the result with cubase_export_changes.

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  },
  "title": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Title"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "sections": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Sections"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `cubase_pattern_bass`

Compose a bass under voices that are already there, and plan it as patterns for the Melodic Pattern Sequencer. Per chord one low tone that makes no second, seventh or tritone with drone, melody, counterpoints and sequence and no muddy third with other low notes. grooves = {part or bars: hold | half | pulse | drive}: a part by letter or name, bars as '13-16' (they win); what is left out stays silent. export_id = an earlier export of Scaler; under = plan_ids of other patterns (e.g. the sequence) to respect. 4/4, 4-bar thinking. PLAN_ONLY.

```json
{
 "properties": {
  "export_id": {
   "title": "Export Id",
   "type": "string"
  },
  "grooves": {
   "additionalProperties": {
    "enum": [
     "hold",
     "half",
     "pulse",
     "drive"
    ],
    "type": "string"
   },
   "title": "Grooves",
   "type": "object"
  },
  "track": {
   "default": "Bass",
   "title": "Track",
   "type": "string"
  },
  "under": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Under"
  },
  "low": {
   "default": 24,
   "title": "Low",
   "type": "integer"
  },
  "high": {
   "default": 38,
   "title": "High",
   "type": "integer"
  }
 },
 "required": [
  "export_id",
  "grooves"
 ],
 "type": "object"
}
```

## `cubase_pattern_check`

Prove that the patterns of a plan are placed in the project OPEN in Cubase: Cubase writes its own MIDI file, every pattern is compared note by note (pitch, start, length, velocity). Tells apart a missing pattern, a transposition by the root note and notes moved by a wrong scale. Reads only; the track must not be muted. project_path = the .cpr file.

```json
{
 "properties": {
  "plan_id": {
   "title": "Plan Id",
   "type": "string"
  },
  "project_path": {
   "title": "Project Path",
   "type": "string"
  },
  "track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track"
  }
 },
 "required": [
  "plan_id",
  "project_path"
 ],
 "type": "object"
}
```

## `cubase_pattern_enter`

Play the notes of one planned pattern into the Pattern Editor that is OPEN in Cubase, step by step over MIDI. Before it by hand: the empty pattern with the planned number of steps, resolution, root and scale is on screen, Step Input and 'Record Note On Velocity' are on, the cursor is on the first step to fill. Without confirm only what would be sent. The bridge cannot see the editor: look at it, then place the pattern and prove it with cubase_pattern_check.

```json
{
 "properties": {
  "plan_id": {
   "title": "Plan Id",
   "type": "string"
  },
  "pattern": {
   "title": "Pattern",
   "type": "integer"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  },
  "from_step": {
   "default": 1,
   "title": "From Step",
   "type": "integer"
  },
  "to_step": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "To Step"
  }
 },
 "required": [
  "plan_id",
  "pattern"
 ],
 "type": "object"
}
```

## `cubase_pattern_plan`

Plan a one-voice part (sequence, bass, arpeggio) as pattern events for Cubase's Melodic Pattern Sequencer: one pattern per chord, cut at the Arranger parts, with steps, resolution, velocities, gates, ties, and root and scale from the Chord Track. Notes: given (beats, 0 = bar 1) or a MIDI file. Chords, parts and scales: from an earlier export of Scaler (export_id), or chords = [{bar, bars, chord}], parts = [{name, from_bar, to_bar}], scales = [{from_bar, to_bar, root, scale}]. octave moves the whole part. Cubase is not touched: PLAN_ONLY.

```json
{
 "properties": {
  "track": {
   "title": "Track",
   "type": "string"
  },
  "notes": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Notes"
  },
  "midi_path": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Midi Path"
  },
  "export_id": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Export Id"
  },
  "chords": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Chords"
  },
  "parts": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Parts"
  },
  "scales": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Scales"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "octave": {
   "default": 0,
   "title": "Octave",
   "type": "integer"
  }
 },
 "required": [
  "track"
 ],
 "type": "object"
}
```

## `cubase_pattern_sound`

Measure what the instrument makes of a planned part, on the exported audio of this ONE track (Cubase: Export Audio Mixdown, Multiple): in which octave it really sounds compared with the written notes, how much energy lies below 60 Hz and above 250 Hz (boomy or clear), how far long notes fade. Notes and meters show none of this. from_bar = the bar where the export begins; constant tempo. Reads files only.

```json
{
 "properties": {
  "plan_id": {
   "title": "Plan Id",
   "type": "string"
  },
  "audio_path": {
   "title": "Audio Path",
   "type": "string"
  },
  "from_bar": {
   "default": 1,
   "title": "From Bar",
   "type": "integer"
  }
 },
 "required": [
  "plan_id",
  "audio_path"
 ],
 "type": "object"
}
```

## `cubase_plan_export`

Plan an export (what goes into the package for a mode).

```json
{
 "properties": {
  "mode": {
   "default": "EDITABLE_PRODUCTION",
   "title": "Mode",
   "type": "string"
  },
  "tracks": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tracks"
  },
  "regions": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Regions"
  }
 },
 "type": "object"
}
```

## `cubase_play`

Play in the open Cubase project, so that the user can listen: from from_bar, or a section of the Nocturne project by name. With loop=true the range up to to_bar repeats (the locators are set). Not while Cubase records.

```json
{
 "properties": {
  "from_bar": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "From Bar"
  },
  "to_bar": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "To Bar"
  },
  "section": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Section"
  },
  "loop": {
   "default": false,
   "title": "Loop",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `cubase_prepare_import`

Prepare import (= dependency check + checklist).

```json
{
 "properties": {
  "export_root": {
   "title": "Export Root",
   "type": "string"
  }
 },
 "required": [
  "export_root"
 ],
 "type": "object"
}
```

## `cubase_restore_project`

Restore in Cubase: returns the ordered checklist; fully automatic restoration is not available (no verified Cubase API path).

```json
{
 "properties": {
  "export_root": {
   "title": "Export Root",
   "type": "string"
  }
 },
 "required": [
  "export_root"
 ],
 "type": "object"
}
```

## `cubase_revert_track`

Put a track back to the version last received from Cubase.

```json
{
 "properties": {
  "track": {
   "title": "Track",
   "type": "string"
  }
 },
 "required": [
  "track"
 ],
 "type": "object"
}
```

## `cubase_scan_capabilities`

What Nocturne can and cannot do with Cubase 16 (each with its proof).

```json
{
 "properties": {},
 "type": "object"
}
```

## `cubase_send_command`

Send one key command to the open Cubase project, by exact category and name from cubase_find_commands, for example Edit / Undo or File / Save New Version. It acts on what is selected in Cubase and may open a window. Commands that delete, close, record, import or render are refused. Without confirm only the plan. Cubase does not say what a command did: look, or read the project again.

```json
{
 "properties": {
  "category": {
   "title": "Category",
   "type": "string"
  },
  "command": {
   "title": "Command",
   "type": "string"
  },
  "times": {
   "default": 1,
   "title": "Times",
   "type": "integer"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  }
 },
 "required": [
  "category",
  "command"
 ],
 "type": "object"
}
```

## `cubase_set_switches`

Mute, solo and record state of tracks in the open Cubase project: changes = [{track, mute?, solo?, rec?}], read back. Without confirm only the plan.

```json
{
 "properties": {
  "changes": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Changes",
   "type": "array"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  }
 },
 "required": [
  "changes"
 ],
 "type": "object"
}
```

## `cubase_stop`

Stop playback in the open Cubase project. A recording is not touched.

```json
{
 "properties": {},
 "type": "object"
}
```

## `cubase_tempo_track`

Make a tempo that speeds up or slows down: a file for Cubase's File > Import > Tempo Track (.smt, one step per beat) and the time of every bar. points = [{bar, bpm, jump}], straight between them, jump = true: at once (tempo_in_steps plans a stair). 4/4. Pass the same points as tempo to the mixing checks, or they cut the audio at wrong places. Cubase is not touched: PLAN_ONLY.

```json
{
 "properties": {
  "points": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Points",
   "type": "array"
  },
  "end_bar": {
   "title": "End Bar",
   "type": "integer"
  },
  "name": {
   "default": "Tempo",
   "title": "Name",
   "type": "string"
  }
 },
 "required": [
  "points",
  "end_bar"
 ],
 "type": "object"
}
```

## `cubase_update_project`

Take over edits made in Cubase: reads a new export (.mid or .dawproject) of the current project and merges it track by track. A track changed on both sides is a conflict: on_conflict=report keeps Nocturne's version and lists it, cubase takes Cubase's, nocturne keeps Nocturne's.

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  },
  "on_conflict": {
   "default": "report",
   "enum": [
    "report",
    "cubase",
    "nocturne"
   ],
   "title": "On Conflict",
   "type": "string"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `cubase_verify_export`

Re-verify an export package (checksums, MIDI round-trip, tempo/meter/markers, DAWproject XSD, stems).

```json
{
 "properties": {
  "export_root": {
   "title": "Export Root",
   "type": "string"
  }
 },
 "required": [
  "export_root"
 ],
 "type": "object"
}
```

## `ezdrummer_midi`

Make an editable MIDI file: a test of single hits (kind=test, for ezdrummer_probe) or a groove. The default notes are General MIDI guesses. bpm = tempo of the Cubase project. Nothing changes in Cubase.

```json
{
 "properties": {
  "kind": {
   "default": "test",
   "title": "Kind",
   "type": "string"
  },
  "notes": {
   "anyOf": [
    {
     "additionalProperties": true,
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Notes"
  },
  "bars": {
   "default": 8,
   "title": "Bars",
   "type": "integer"
  },
  "bpm": {
   "default": 80,
   "title": "Bpm",
   "type": "number"
  },
  "density": {
   "default": 0.55,
   "title": "Density",
   "type": "number"
  },
  "seed": {
   "default": 1,
   "title": "Seed",
   "type": "integer"
  },
  "channel": {
   "default": 10,
   "title": "Channel",
   "type": "integer"
  },
  "gap_s": {
   "default": 5,
   "title": "Gap S",
   "type": "number"
  }
 },
 "type": "object"
}
```

## `ezdrummer_probe`

Measure the exported audio of an ezdrummer_midi test and bind the kit to the role rhythm of the current project. Needs the confirmed kit name and the source of the note names. notes = corrected names after listening (the same keys as in the test).

```json
{
 "properties": {
  "plan_id": {
   "title": "Plan Id",
   "type": "string"
  },
  "audio_path": {
   "title": "Audio Path",
   "type": "string"
  },
  "kit": {
   "title": "Kit",
   "type": "string"
  },
  "source": {
   "title": "Source",
   "type": "string"
  },
  "confirmed": {
   "default": false,
   "title": "Confirmed",
   "type": "boolean"
  },
  "notes": {
   "anyOf": [
    {
     "additionalProperties": true,
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Notes"
  },
  "cubase_track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Cubase Track"
  }
 },
 "required": [
  "plan_id",
  "audio_path",
  "kit",
  "source"
 ],
 "type": "object"
}
```

## `ezdrummer_scan`

Is EZdrummer installed in Cubase? Searches its plug-in list. Never loads or assumes a kit.

```json
{
 "properties": {},
 "type": "object"
}
```

## `finale_accelerate`

Write a finale in the manner of the Berlin school that gets faster, denser and more threatening: a sequence of nine densities with short minor-second neighbours, a driving bass, drums from single low toms to a roll, and the tempo. chords = [{bar, bars, chord}] of the finale, whole bars of 4/4, minor ones for dread. calm = [{bar, bars}]: a false calm with heartbeat and thin sequence; breath = [bar]: one hit, then nothing, before an attack. root and scale keep the neighbours in the scale. hold_s = 30: the tempo rises in steps at the stages and stays about 30 s on each; without it, it rises all the time. The part ends with one hit on the bar behind the last chord. PLAN_ONLY.

```json
{
 "properties": {
  "chords": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Chords",
   "type": "array"
  },
  "start_bpm": {
   "title": "Start Bpm",
   "type": "number"
  },
  "end_bpm": {
   "title": "End Bpm",
   "type": "number"
  },
  "calm": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Calm"
  },
  "breath": {
   "anyOf": [
    {
     "items": {
      "type": "integer"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Breath"
  },
  "after_bpm": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "After Bpm"
  },
  "low": {
   "default": 38,
   "title": "Low",
   "type": "integer"
  },
  "bass_from": {
   "default": 0.56,
   "title": "Bass From",
   "type": "number"
  },
  "root": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Root"
  },
  "scale": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Scale"
  },
  "seed": {
   "default": 21,
   "title": "Seed",
   "type": "integer"
  },
  "hold_s": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Hold S"
  }
 },
 "required": [
  "chords",
  "start_bpm",
  "end_bpm"
 ],
 "type": "object"
}
```

## `gie_analyze_wav`

Peak, level, clipping and first onset of a PCM WAV in workspace/gie.

```json
{
 "properties": {
  "wav_path": {
   "title": "Wav Path",
   "type": "string"
  }
 },
 "required": [
  "wav_path"
 ],
 "type": "object"
}
```

## `gie_capabilities`

Guitar engine (GIE): genres, tunings, known instruments, what it needs. It writes playable riffs, counterpoint, tapping solos and drums as MIDI.

```json
{
 "properties": {},
 "type": "object"
}
```

## `gie_generate`

Generate a guitar package: MIDI per track, with key switches and as clean MIDI for a Cubase Expression Map, tables of the articulations. Paths under workspace/gie. Preview unless confirmed. bpm in the config = tempo of the Cubase project. Next: gie_to_project.

```json
{
 "properties": {
  "config_path": {
   "title": "Config Path",
   "type": "string"
  },
  "output_dir": {
   "title": "Output Dir",
   "type": "string"
  },
  "confirmed": {
   "default": false,
   "title": "Confirmed",
   "type": "boolean"
  }
 },
 "required": [
  "config_path",
  "output_dir"
 ],
 "type": "object"
}
```

## `gie_measure_articulations`

Measure the exported audio of gie_test_articulations: does each articulation sound, on which pitch, how long and how bright, and does it differ from 'picked'? A switch that changes nothing is reported. A difference proves the switch does something, not that the name is right: listen.

```json
{
 "properties": {
  "plan_id": {
   "title": "Plan Id",
   "type": "string"
  },
  "audio_path": {
   "title": "Audio Path",
   "type": "string"
  }
 },
 "required": [
  "plan_id",
  "audio_path"
 ],
 "type": "object"
}
```

## `gie_studio_maps`

Key switch maps of Hydra and Odin II as observed in their windows. They count as unproved until gie_measure_articulations was run on the exported audio.

```json
{
 "properties": {},
 "type": "object"
}
```

## `gie_test_articulations`

Make a MIDI test that plays every articulation of a guitar library on a few notes (instrument = hydra | odin2 | odin2_keys, or your own map {articulation: rule}). The user puts it on the track and exports the audio, gie_measure_articulations then shows which switches really do something. bpm = tempo of the Cubase project.

```json
{
 "properties": {
  "instrument": {
   "default": "custom",
   "title": "Instrument",
   "type": "string"
  },
  "mapping": {
   "anyOf": [
    {
     "additionalProperties": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Mapping"
  },
  "pitches": {
   "anyOf": [
    {
     "items": {
      "type": "integer"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Pitches"
  },
  "bpm": {
   "default": 120,
   "title": "Bpm",
   "type": "number"
  },
  "channel": {
   "default": 1,
   "title": "Channel",
   "type": "integer"
  }
 },
 "type": "object"
}
```

## `gie_to_project`

Put the tracks of a guitar package into the current project from at_bar on. route=keyswitches: MIDI with key switches and controllers; route=expression_map: clean MIDI, the articulations are set in the Key Editor from the tables (never both on one track, or switches come twice). tracks = {package track: project track} (default: guitars and drums, same names). Existing notes there stop it unless replace=true. Then cubase_live_apply writes them into the project open in Cubase and compares every note.

```json
{
 "properties": {
  "output_dir": {
   "title": "Output Dir",
   "type": "string"
  },
  "route": {
   "default": "keyswitches",
   "enum": [
    "keyswitches",
    "expression_map"
   ],
   "title": "Route",
   "type": "string"
  },
  "at_bar": {
   "default": 1,
   "title": "At Bar",
   "type": "integer"
  },
  "tracks": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "string"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tracks"
  },
  "replace": {
   "default": false,
   "title": "Replace",
   "type": "boolean"
  }
 },
 "required": [
  "output_dir"
 ],
 "type": "object"
}
```

## `gie_verify_package`

Check the files of a guitar package against their hashes. Says nothing about playback.

```json
{
 "properties": {
  "output_dir": {
   "title": "Output Dir",
   "type": "string"
  }
 },
 "required": [
  "output_dir"
 ],
 "type": "object"
}
```

## `guitar_process_audio`

Send a dry guitar recording (DI, exported from Cubase) through amp, cabinet, EQ and chorus into a new WAV. tone = clean | crunch | high_gain, changes = single values, stages = part of [amp, cab, eq, chorus]. The source file stays.

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  },
  "tone": {
   "default": "clean",
   "title": "Tone",
   "type": "string"
  },
  "changes": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "number"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Changes"
  },
  "stages": {
   "anyOf": [
    {
     "items": {
      "enum": [
       "amp",
       "cab",
       "eq",
       "chorus"
      ],
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Stages"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `guitar_render`

Render a guitar part to audio without a plug-in, as a sketch: plucked strings, then amp, cabinet, EQ and chorus. Source: a track of the current project, or package_dir (all guitar tracks of a package, with palm mutes and harmonics). tone = clean | crunch | high_gain, changes = single values. Writes dry and processed WAV files from bar 1 for an audio track in Cubase.

```json
{
 "properties": {
  "track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track"
  },
  "package_dir": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Package Dir"
  },
  "tone": {
   "default": "clean",
   "title": "Tone",
   "type": "string"
  },
  "changes": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "number"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Changes"
  },
  "seed": {
   "default": 1,
   "title": "Seed",
   "type": "integer"
  }
 },
 "type": "object"
}
```

## `guitar_tone_plan`

How to build the guitar sound with inserts in Cubase: amp, cabinet, EQ, chorus, room with starting values. search=true also lists matching plug-ins installed in Cubase, third party first. Load and set them with plugin_load and plugin_set_parameters.

```json
{
 "properties": {
  "search": {
   "default": false,
   "title": "Search",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `harmony_analyze`

Identify chords in polyphonic notes (per onset window) with roman numerals and functions.

```json
{
 "properties": {
  "notes": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Notes",
   "type": "array"
  },
  "root": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Root"
  },
  "mode": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Mode"
  },
  "window_beats": {
   "default": 1.0,
   "title": "Window Beats",
   "type": "number"
  }
 },
 "required": [
  "notes"
 ],
 "type": "object"
}
```

## `harmony_analyze_voice_leading`

Voice-leading analysis of voicings (parallels, crossings, leaps, motion, common tones).

```json
{
 "properties": {
  "voicings": {
   "items": {
    "items": {
     "type": "integer"
    },
    "type": "array"
   },
   "title": "Voicings",
   "type": "array"
  },
  "allow_parallels": {
   "default": false,
   "title": "Allow Parallels",
   "type": "boolean"
  }
 },
 "required": [
  "voicings"
 ],
 "type": "object"
}
```

## `harmony_check_repetition`

Does this harmony repeat an older piece? Per section the longest chain of chords that an older piece has too, in whatever key, with its title. chords = symbols in order; default: the current project.

```json
{
 "properties": {
  "chords": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Chords"
  }
 },
 "type": "object"
}
```

## `harmony_detect_scale`

Detect scale/mode candidates with confidence (metric accents, durations, phrase endings).

```json
{
 "properties": {
  "notes": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Notes",
   "type": "array"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "top": {
   "default": 5,
   "title": "Top",
   "type": "integer"
  }
 },
 "required": [
  "notes"
 ],
 "type": "object"
}
```

## `harmony_generate_modulation`

Plan a modulation (pivot, common-tone pedal, modal degree substitution, chromatic voice-leading, mediant).

```json
{
 "properties": {
  "from_root": {
   "title": "From Root",
   "type": "string"
  },
  "from_mode": {
   "title": "From Mode",
   "type": "string"
  },
  "to_root": {
   "title": "To Root",
   "type": "string"
  },
  "to_mode": {
   "title": "To Mode",
   "type": "string"
  },
  "bars": {
   "default": 2,
   "title": "Bars",
   "type": "integer"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  }
 },
 "required": [
  "from_root",
  "from_mode",
  "to_root",
  "to_mode"
 ],
 "type": "object"
}
```

## `harmony_generate_progression`

Generate chord progressions (several variants) for a mode/style/length. Without seed every call gives others; surprise 0..1 leads away from the usual path; turns of older pieces are avoided.

```json
{
 "properties": {
  "root": {
   "title": "Root",
   "type": "string"
  },
  "mode": {
   "title": "Mode",
   "type": "string"
  },
  "bars": {
   "default": 8,
   "title": "Bars",
   "type": "integer"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "beats_per_chord": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Beats Per Chord"
  },
  "count": {
   "default": 3,
   "title": "Count",
   "type": "integer"
  },
  "seed": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Seed"
  },
  "pedal": {
   "default": false,
   "title": "Pedal",
   "type": "boolean"
  },
  "complexity": {
   "default": 0.5,
   "title": "Complexity",
   "type": "number"
  },
  "surprise": {
   "default": 0.35,
   "title": "Surprise",
   "type": "number"
  },
  "avoid_old_harmony": {
   "default": true,
   "title": "Avoid Old Harmony",
   "type": "boolean"
  }
 },
 "required": [
  "root",
  "mode"
 ],
 "type": "object"
}
```

## `harmony_harmonize_melody`

Harmonise a melody: ranked distinct variants with voicings, roman numerals, borrowed chords and melody-fit scores.

```json
{
 "properties": {
  "notes": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Notes",
   "type": "array"
  },
  "root": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Root"
  },
  "mode": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Mode"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "beats_per_chord": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Beats Per Chord"
  },
  "variants": {
   "default": 3,
   "title": "Variants",
   "type": "integer"
  },
  "seed": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Seed"
  },
  "borrow": {
   "default": true,
   "title": "Borrow",
   "type": "boolean"
  },
  "complexity": {
   "default": 0.5,
   "title": "Complexity",
   "type": "number"
  },
  "fixed": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "string"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Fixed"
  },
  "surprise": {
   "default": 0.2,
   "title": "Surprise",
   "type": "number"
  },
  "avoid_old_harmony": {
   "default": true,
   "title": "Avoid Old Harmony",
   "type": "boolean"
  }
 },
 "required": [
  "notes"
 ],
 "type": "object"
}
```

## `harmony_history`

Older pieces that new harmony is compared with. ignore = titles that shall not count (sketches, versions of the song at work), use_again = titles that count again.

```json
{
 "properties": {
  "ignore": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Ignore"
  },
  "use_again": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Use Again"
  }
 },
 "type": "object"
}
```

## `harmony_learn`

Take the harmony of older pieces into the memory that new compositions stay away from: MIDI and DAWproject files, folders with them, or the memory.sqlite of another Nocturne or of its predecessor. Own Nocturne projects are known anyway. Files are only read. Needs whole songs or their chord tracks: a single voice has no chords and is listed as skipped. A .cpr cannot be read.

```json
{
 "properties": {
  "paths": {
   "items": {
    "type": "string"
   },
   "title": "Paths",
   "type": "array"
  }
 },
 "required": [
  "paths"
 ],
 "type": "object"
}
```

## `harmony_register_mode`

Register a user-defined mode (any number of steps).

```json
{
 "properties": {
  "name": {
   "title": "Name",
   "type": "string"
  },
  "intervals": {
   "items": {
    "type": "integer"
   },
   "title": "Intervals",
   "type": "array"
  }
 },
 "required": [
  "name",
  "intervals"
 ],
 "type": "object"
}
```

## `harmony_suggest`

Suggest next chords after a progression in a mode/style.

```json
{
 "properties": {
  "chords": {
   "items": {
    "type": "string"
   },
   "title": "Chords",
   "type": "array"
  },
  "root": {
   "title": "Root",
   "type": "string"
  },
  "mode": {
   "title": "Mode",
   "type": "string"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "top": {
   "default": 6,
   "title": "Top",
   "type": "integer"
  }
 },
 "required": [
  "chords",
  "root",
  "mode"
 ],
 "type": "object"
}
```

## `mastering_analyze`

Master analysis: loudness, LRA, true peak, tonal balance, stereo, clipping.

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `mastering_check_platform`

What a streaming platform will do with this master: by how many dB it is turned, whether the true peak leaves room for lossy coding, what to change. platform = spotify, apple_music, tidal, amazon_music, deezer, soundcloud or all. Every figure says whether it comes from the platform or was only observed. Loudness is a playback level, not a goal: quiet, dynamic music may stay quiet.

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  },
  "platform": {
   "default": "all",
   "title": "Platform",
   "type": "string"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `melody_develop_motif`

Develop a motif: inversion, retrograde, augmentation, diminution, sequence, interval expand/contract, rhythmic transforms, extension, truncation, question-answer.

```json
{
 "properties": {
  "notes": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Notes",
   "type": "array"
  },
  "root": {
   "title": "Root",
   "type": "string"
  },
  "mode": {
   "title": "Mode",
   "type": "string"
  },
  "operation": {
   "title": "Operation",
   "type": "string"
  },
  "steps": {
   "default": -1,
   "title": "Steps",
   "type": "integer"
  },
  "repeats": {
   "default": 2,
   "title": "Repeats",
   "type": "integer"
  },
  "factor": {
   "default": 2.0,
   "title": "Factor",
   "type": "number"
  },
  "beats": {
   "default": 4.0,
   "title": "Beats",
   "type": "number"
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  }
 },
 "required": [
  "notes",
  "root",
  "mode",
  "operation"
 ],
 "type": "object"
}
```

## `melody_dialogue`

Split a melody of one voice between two instruments that talk to each other (question and answer), with legato inside a turn and crossfades at the joints. Notes (beats, 0 = bar 1) or a track of the project. turns = [{start (beat of its first note), voice: question | answer}]; without them a turn ends at a rest or after longest_turn beats, and the voices alternate: show the turns, the meaning is for the user. crossfade = beats that the entering voice starts earlier while the other one still fades; soften = which voices do so. against = tracks of the project to look for semitone rubs. Writes a MIDI file; Cubase is not touched: PLAN_ONLY.

```json
{
 "properties": {
  "notes": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Notes"
  },
  "track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track"
  },
  "turns": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Turns"
  },
  "question": {
   "default": "Question",
   "title": "Question",
   "type": "string"
  },
  "answer": {
   "default": "Answer",
   "title": "Answer",
   "type": "string"
  },
  "question_octave": {
   "default": 0,
   "title": "Question Octave",
   "type": "integer"
  },
  "answer_octave": {
   "default": -1,
   "title": "Answer Octave",
   "type": "integer"
  },
  "crossfade": {
   "default": 0.5,
   "title": "Crossfade",
   "type": "number"
  },
  "soften": {
   "default": "answer",
   "enum": [
    "answer",
    "both",
    "none"
   ],
   "title": "Soften",
   "type": "string"
  },
  "rest": {
   "default": 1.0,
   "title": "Rest",
   "type": "number"
  },
  "longest_turn": {
   "default": 16.0,
   "title": "Longest Turn",
   "type": "number"
  },
  "against": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Against"
  },
  "bpm": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Bpm"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  }
 },
 "type": "object"
}
```

## `melody_generate`

Generate a phrase-planned motivic melody (seeded, register/chord/timbre aware).

```json
{
 "properties": {
  "root": {
   "title": "Root",
   "type": "string"
  },
  "mode": {
   "title": "Mode",
   "type": "string"
  },
  "bars": {
   "default": 8,
   "title": "Bars",
   "type": "integer"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "seed": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Seed"
  },
  "pitch_range": {
   "anyOf": [
    {
     "items": {
      "type": "integer"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Pitch Range"
  },
  "chords": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Chords"
  },
  "motif": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Motif"
  },
  "timbre_profile": {
   "anyOf": [
    {
     "additionalProperties": true,
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Timbre Profile"
  }
 },
 "required": [
  "root",
  "mode"
 ],
 "type": "object"
}
```

## `melody_generate_variation`

Variations of a melody: alternative endings + a set of developments for comparison.

```json
{
 "properties": {
  "notes": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Notes",
   "type": "array"
  },
  "root": {
   "title": "Root",
   "type": "string"
  },
  "mode": {
   "title": "Mode",
   "type": "string"
  },
  "count": {
   "default": 3,
   "title": "Count",
   "type": "integer"
  }
 },
 "required": [
  "notes",
  "root",
  "mode"
 ],
 "type": "object"
}
```

## `memory_context`

Full musical context of the current project for a newly connected client.

```json
{
 "properties": {},
 "type": "object"
}
```

## `memory_recall`

Recall project memory (by kind/key); include_history shows superseded decisions.

```json
{
 "properties": {
  "kind": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Kind"
  },
  "key": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Key"
  },
  "include_history": {
   "default": false,
   "title": "Include History",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `memory_remember`

Store a project fact/decision (concept, motif, decision with reason, rejected option…). Secrets are refused.

```json
{
 "properties": {
  "kind": {
   "title": "Kind",
   "type": "string"
  },
  "key": {
   "title": "Key",
   "type": "string"
  },
  "value": {
   "title": "Value"
  },
  "reason": {
   "default": "",
   "title": "Reason",
   "type": "string"
  }
 },
 "required": [
  "kind",
  "key",
  "value"
 ],
 "type": "object"
}
```

## `midi_analyze`

Analyse MIDI (notes or .mid file): modes, phrases, motifs, chords.

```json
{
 "properties": {
  "notes": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Notes"
  },
  "midi_path": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Midi Path"
  },
  "track_index": {
   "default": 1,
   "title": "Track Index",
   "type": "integer"
  }
 },
 "type": "object"
}
```

## `midi_edit`

Edit notes: transpose, diatonic shift, velocity scale/offset, length scale, legato.

```json
{
 "properties": {
  "notes": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Notes",
   "type": "array"
  },
  "transpose": {
   "default": 0,
   "title": "Transpose",
   "type": "integer"
  },
  "diatonic_steps": {
   "default": 0,
   "title": "Diatonic Steps",
   "type": "integer"
  },
  "root": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Root"
  },
  "mode": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Mode"
  },
  "velocity_scale": {
   "default": 1.0,
   "title": "Velocity Scale",
   "type": "number"
  },
  "velocity_add": {
   "default": 0,
   "title": "Velocity Add",
   "type": "integer"
  },
  "length_scale": {
   "default": 1.0,
   "title": "Length Scale",
   "type": "number"
  },
  "legato": {
   "default": false,
   "title": "Legato",
   "type": "boolean"
  },
  "humanize": {
   "default": 0.0,
   "title": "Humanize",
   "type": "number"
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  }
 },
 "required": [
  "notes"
 ],
 "type": "object"
}
```

## `midi_export`

Export the current project (or selected tracks) as SMF type 1.

```json
{
 "properties": {
  "filename": {
   "default": "",
   "title": "Filename",
   "type": "string"
  },
  "tracks": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tracks"
  }
 },
 "type": "object"
}
```

## `midi_map_to_mode`

Map notes into a mode (white-keys mapping / scale lock) offline, after recording.

```json
{
 "properties": {
  "notes": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Notes",
   "type": "array"
  },
  "root": {
   "title": "Root",
   "type": "string"
  },
  "mode": {
   "title": "Mode",
   "type": "string"
  },
  "map_mode": {
   "default": "white_keys",
   "title": "Map Mode",
   "type": "string"
  },
  "anchor": {
   "default": 60,
   "title": "Anchor",
   "type": "integer"
  }
 },
 "required": [
  "notes",
  "root",
  "mode"
 ],
 "type": "object"
}
```

## `midi_quantize`

Quantize notes (grid incl. triplets/dotted, strength, swing, window, groove, duration quantize). With track instead of notes: the notes of a project track; write=true puts the result back there (a backup is kept).

```json
{
 "properties": {
  "notes": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Notes"
  },
  "track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track"
  },
  "grid": {
   "default": "1/16",
   "title": "Grid",
   "type": "string"
  },
  "strength": {
   "default": 1.0,
   "title": "Strength",
   "type": "number"
  },
  "swing": {
   "default": 0.0,
   "title": "Swing",
   "type": "number"
  },
  "quantize_ends": {
   "default": false,
   "title": "Quantize Ends",
   "type": "boolean"
  },
  "duration_grid": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Duration Grid"
  },
  "window": {
   "default": 1.0,
   "title": "Window",
   "type": "number"
  },
  "groove": {
   "anyOf": [
    {
     "items": {
      "type": "number"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Groove"
  },
  "write": {
   "default": false,
   "title": "Write",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `midi_read_track`

Read the notes of a project track (times in project beats, 0 = bar 1), for a section or a beat range.

```json
{
 "properties": {
  "track": {
   "title": "Track",
   "type": "string"
  },
  "block": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Block"
  },
  "start": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Start"
  },
  "end": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "End"
  }
 },
 "required": [
  "track"
 ],
 "type": "object"
}
```

## `midi_write_track`

Write notes into a project track. mode=replace swaps the notes that start in the range (section, or start/end beats, or the whole track), merge adds to them; controllers stay. relative=true: note times count from the start of the range (output of the generators). create=true makes a new track with the given role. A backup of the project is written first.

```json
{
 "properties": {
  "track": {
   "title": "Track",
   "type": "string"
  },
  "notes": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Notes",
   "type": "array"
  },
  "block": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Block"
  },
  "start": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Start"
  },
  "end": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "End"
  },
  "mode": {
   "default": "replace",
   "enum": [
    "replace",
    "merge"
   ],
   "title": "Mode",
   "type": "string"
  },
  "relative": {
   "default": false,
   "title": "Relative",
   "type": "boolean"
  },
  "create": {
   "default": false,
   "title": "Create",
   "type": "boolean"
  },
  "role": {
   "default": "other",
   "title": "Role",
   "type": "string"
  }
 },
 "required": [
  "track",
  "notes"
 ],
 "type": "object"
}
```

## `mixing_analyze`

Analyse rendered stems: loudness per role, spectrum, stereo, pairwise masking.

```json
{
 "properties": {
  "stems": {
   "additionalProperties": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Stems",
   "type": "object"
  }
 },
 "required": [
  "stems"
 ],
 "type": "object"
}
```

## `mixing_apply`

Move faders in the open Cubase project and read them back: moves = [{track, db}] (level) or [{track, by_db}] (change). Not while it plays. Without confirm only the plan. A fader with volume automation is moved back by Cubase on playback.

```json
{
 "properties": {
  "moves": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Moves",
   "type": "array"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  }
 },
 "required": [
  "moves"
 ],
 "type": "object"
}
```

## `mixing_check_drive`

Does the effect chain of a group (an Instrument Stack, a bus) distort? Compares its exported output with the exported tracks that feed it and measures per band the part that no level and no EQ explains: saturation and overload, also when no meter is near 0 dB. Finds the section where rising automation drives a saturator while the output does not get louder. group and inputs = track names of one export with 'Multiple'; sections as in mixing_check_stems; before = an earlier export (before_tempo when its tempo was another one): cleaner or dirtier. Reads files only.

```json
{
 "properties": {
  "folder": {
   "title": "Folder",
   "type": "string"
  },
  "group": {
   "title": "Group",
   "type": "string"
  },
  "inputs": {
   "items": {
    "type": "string"
   },
   "title": "Inputs",
   "type": "array"
  },
  "sections": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Sections"
  },
  "before": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Before"
  },
  "from_bar": {
   "default": 1,
   "title": "From Bar",
   "type": "integer"
  },
  "before_from_bar": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Before From Bar"
  },
  "bpm": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Bpm"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "tempo": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tempo"
  },
  "before_tempo": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Before Tempo"
  }
 },
 "required": [
  "folder",
  "group",
  "inputs"
 ],
 "type": "object"
}
```

## `mixing_check_levels`

Level of the tracks bar by bar in one export: jumps from bar to bar, and with expect = fade_out or rise every bar that goes the other way and the tracks behind it. Finds points of automation that were left behind when a section was prolonged. from_bar..to_bar = what to look at; export_from_bar = the bar where the export begins; tempo = [{bar, bpm}] when it changes; phrase = bars taken together, 4 or 8 for a rise over many bars. Reads files only.

```json
{
 "properties": {
  "folder": {
   "title": "Folder",
   "type": "string"
  },
  "from_bar": {
   "title": "From Bar",
   "type": "integer"
  },
  "to_bar": {
   "title": "To Bar",
   "type": "integer"
  },
  "expect": {
   "anyOf": [
    {
     "enum": [
      "fade_out",
      "rise"
     ],
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Expect"
  },
  "tracks": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tracks"
  },
  "export_from_bar": {
   "default": 1,
   "title": "Export From Bar",
   "type": "integer"
  },
  "bpm": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Bpm"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "tempo": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tempo"
  },
  "phrase": {
   "default": 1,
   "title": "Phrase",
   "type": "integer"
  }
 },
 "required": [
  "folder",
  "from_bar",
  "to_bar"
 ],
 "type": "object"
}
```

## `mixing_check_movement`

Does a pad or drone really move while a chord is held? Measures on the exported audio of ONE track how far its spectrum travels inside each span (0 = stands still). spans = [{from_bar, to_bar}] of held chords; default: the chords of the current project.

```json
{
 "properties": {
  "audio_path": {
   "title": "Audio Path",
   "type": "string"
  },
  "from_bar": {
   "default": 1,
   "title": "From Bar",
   "type": "integer"
  },
  "spans": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Spans"
  },
  "bpm": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Bpm"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  }
 },
 "required": [
  "audio_path"
 ],
 "type": "object"
}
```

## `mixing_check_overload`

Look for overload in an export of all tracks: peaks, flat tops, and per track how much noise lies between the partials (distortion inside a synthesizer shows there although every level is fine). before = an earlier export of the same bars: tells per track cleaner, dirtier or same. Drums, choirs and grains are noisy by nature: compare, or export the layers of the instrument one by one. Reads files only.

```json
{
 "properties": {
  "folder": {
   "title": "Folder",
   "type": "string"
  },
  "before": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Before"
  }
 },
 "required": [
  "folder"
 ],
 "type": "object"
}
```

## `mixing_check_stems`

Check an export of all tracks from Cubase: tracks that cancel each other in the lows (30-130 Hz), stereo per band, silent tracks, loudness and dynamics of the main output per section (squashed or alive), silences and clicks. folder = one export with 'Multiple' (WAV); from_bar = the bar where it begins; sections = [{name, from_bar, to_bar}], default: those of the current project; tempo = [{bar, bpm}] when it changes. Reads files only.

```json
{
 "properties": {
  "folder": {
   "title": "Folder",
   "type": "string"
  },
  "from_bar": {
   "default": 1,
   "title": "From Bar",
   "type": "integer"
  },
  "sections": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Sections"
  },
  "bpm": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Bpm"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "tempo": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tempo"
  }
 },
 "required": [
  "folder"
 ],
 "type": "object"
}
```

## `mixing_compare`

Compare two mix renders (before/after).

```json
{
 "properties": {
  "before": {
   "title": "Before",
   "type": "string"
  },
  "after": {
   "title": "After",
   "type": "string"
  }
 },
 "required": [
  "before",
  "after"
 ],
 "type": "object"
}
```

## `mixing_compare_exports`

What did a change of the mix do? Two exports of all tracks, before and after, section by section: level, peak, crest, bands, and each track against the mix. Finds what an average hides: a compressor that lifts the quiet bars more than the loud ones (intro rises and fades get flat), a voice that sinks behind a heavier pad, flat tops. folder = new export, before = old one; from_bar, before_from_bar = the bars where they begin; sections as in mixing_check_stems; tempo = [{bar, bpm}] when it changes; before_tempo = that of the old export when it was another one. Reads files only.

```json
{
 "properties": {
  "folder": {
   "title": "Folder",
   "type": "string"
  },
  "before": {
   "title": "Before",
   "type": "string"
  },
  "sections": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Sections"
  },
  "from_bar": {
   "default": 1,
   "title": "From Bar",
   "type": "integer"
  },
  "before_from_bar": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Before From Bar"
  },
  "tracks": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tracks"
  },
  "bpm": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Bpm"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "tempo": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tempo"
  },
  "before_tempo": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Before Tempo"
  }
 },
 "required": [
  "folder",
  "before"
 ],
 "type": "object"
}
```

## `mixing_create_plan`

Mix plan: gain staging by role, EQ cuts where masking is measured, phase checks (style-aware, no generic presets).

```json
{
 "properties": {
  "analysis": {
   "additionalProperties": true,
   "title": "Analysis",
   "type": "object"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "lead": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Lead"
  }
 },
 "required": [
  "analysis"
 ],
 "type": "object"
}
```

## `mpe_check`

Prove that an MPE part of mpe_melody is in the project OPEN in Cubase: Cubase writes its own MIDI file, held notes and the sounding pitch (note plus bend) of every written note are compared. Reads only; the track must not be muted. project_path = the .cpr file.

```json
{
 "properties": {
  "plan_id": {
   "title": "Plan Id",
   "type": "string"
  },
  "project_path": {
   "title": "Project Path",
   "type": "string"
  },
  "track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track"
  }
 },
 "required": [
  "plan_id",
  "project_path"
 ],
 "type": "object"
}
```

## `mpe_melody`

Write a melody for an MPE instrument (Falcon, Pigments, Equator...) as a MIDI file with bend, pressure and CC 74 per note. style=legato (default): one held note per phrase, the pitch glides from note to note, so only the start of a phrase is struck; separate: every note on its own. notes = [{pitch, start, duration, peak?, brightness?, vibrato? (cents), voice?, phrase?}] in beats, 0 = bar 1; one line per `voice`. phrase=true marks the first note of a phrase; without marks phrases end at rests and after longest_phrase beats. Constant tempo (default: the project). Cubase is not touched: PLAN_ONLY.

```json
{
 "properties": {
  "notes": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Notes",
   "type": "array"
  },
  "name": {
   "default": "MPE Melody",
   "title": "Name",
   "type": "string"
  },
  "bpm": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Bpm"
  },
  "style": {
   "default": "legato",
   "enum": [
    "legato",
    "separate"
   ],
   "title": "Style",
   "type": "string"
  },
  "longest_phrase": {
   "default": 16,
   "title": "Longest Phrase",
   "type": "number"
  },
  "bend_range": {
   "default": 48,
   "title": "Bend Range",
   "type": "number"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  }
 },
 "required": [
  "notes"
 ],
 "type": "object"
}
```

## `nocturne_version`

Read running Nocturne code and installed distribution versions without contacting Cubase.

```json
{
 "properties": {},
 "type": "object"
}
```

## `palette_status`

Are the measured sounds of all roles still valid, and which of them fill the same range? Overlap is a hint to listen, not a verdict. check_cubase=true also compares the plug-in settings in Cubase with those at the measurement.

```json
{
 "properties": {
  "roles": {
   "items": {
    "type": "string"
   },
   "title": "Roles",
   "type": "array"
  },
  "reviewed_pairs": {
   "anyOf": [
    {
     "items": {
      "items": {
       "type": "string"
      },
      "type": "array"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Reviewed Pairs"
  },
  "check_cubase": {
   "default": false,
   "title": "Check Cubase",
   "type": "boolean"
  }
 },
 "required": [
  "roles"
 ],
 "type": "object"
}
```

## `plugin_get_parameters`

Real parameters of a loaded plug-in in Cubase: index, name, normalized value, what is displayed. slot 0 = instrument, 1.. = inserts; text filters names. Some plug-ins (Acustica Audio) show them only after their window was opened once.

```json
{
 "properties": {
  "track": {
   "title": "Track",
   "type": "string"
  },
  "slot": {
   "default": 0,
   "title": "Slot",
   "type": "integer"
  },
  "text": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Text"
  },
  "limit": {
   "default": 1024,
   "title": "Limit",
   "type": "integer"
  }
 },
 "required": [
  "track"
 ],
 "type": "object"
}
```

## `plugin_list_presets`

List .vstpreset files on disk for a plug-in, ranked by the words of a timbre kind when one is given. Loading one is a click in the header of the plug-in window.

```json
{
 "properties": {
  "plugin_name": {
   "title": "Plugin Name",
   "type": "string"
  },
  "kind": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Kind"
  },
  "limit": {
   "default": 30,
   "title": "Limit",
   "type": "integer"
  }
 },
 "required": [
  "plugin_name"
 ],
 "type": "object"
}
```

## `plugin_load`

Load a plug-in into a slot of a track in the open Cubase project, by its exact name from plugin_scan. An occupied slot is left alone unless replace=true (its settings are lost then). Without confirm only what would be done. The project is not saved.

```json
{
 "properties": {
  "track": {
   "title": "Track",
   "type": "string"
  },
  "name": {
   "title": "Name",
   "type": "string"
  },
  "slot": {
   "default": 1,
   "title": "Slot",
   "type": "integer"
  },
  "vendor": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Vendor"
  },
  "replace": {
   "default": false,
   "title": "Replace",
   "type": "boolean"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  }
 },
 "required": [
  "track",
  "name"
 ],
 "type": "object"
}
```

## `plugin_restore_state`

Put back parameter values saved by plugin_save_state or by plugin_set_parameters (undo_label), read back afterwards. Only values that differ are set. Without confirm only the list.

```json
{
 "properties": {
  "label": {
   "title": "Label",
   "type": "string"
  },
  "track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track"
  },
  "slot": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Slot"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  }
 },
 "required": [
  "label"
 ],
 "type": "object"
}
```

## `plugin_save_state`

Save the parameter values of a plug-in in Cubase under a label. This is a list of parameters, not a VST3 preset: samples and internal settings are not in it.

```json
{
 "properties": {
  "track": {
   "title": "Track",
   "type": "string"
  },
  "label": {
   "title": "Label",
   "type": "string"
  },
  "slot": {
   "default": 0,
   "title": "Slot",
   "type": "integer"
  }
 },
 "required": [
  "track",
  "label"
 ],
 "type": "object"
}
```

## `plugin_scan`

Plug-ins installed in Cubase, from its own list: name, vendor, category, uid. query searches name, vendor and category (acustica also finds the vendor name Acqua); kind = instrument | effect. track: any track with such a slot (default: the selected one). Reads only.

```json
{
 "properties": {
  "query": {
   "default": "",
   "title": "Query",
   "type": "string"
  },
  "kind": {
   "anyOf": [
    {
     "enum": [
      "instrument",
      "effect"
     ],
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Kind"
  },
  "track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track"
  },
  "limit": {
   "default": 100,
   "title": "Limit",
   "type": "integer"
  }
 },
 "type": "object"
}
```

## `plugin_scan_capabilities`

Capability profile from a real scan in Cubase: which parameters look like cutoff, attack, release, macro..., .vstpreset files on disk, known limits of the plug-in.

```json
{
 "properties": {
  "track": {
   "title": "Track",
   "type": "string"
  },
  "slot": {
   "default": 0,
   "title": "Slot",
   "type": "integer"
  }
 },
 "required": [
  "track"
 ],
 "type": "object"
}
```

## `plugin_set_parameters`

Set parameters of a plug-in in Cubase and read them back. values = [{index, normalized 0..1}] or [{index, display: '250 Hz'}]; index from plugin_get_parameters. plugin = its expected name, a guard against the wrong slot. The values before are saved under undo_label (plugin_restore_state). Without confirm only the plan.

```json
{
 "properties": {
  "track": {
   "title": "Track",
   "type": "string"
  },
  "values": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Values",
   "type": "array"
  },
  "slot": {
   "default": 0,
   "title": "Slot",
   "type": "integer"
  },
  "plugin": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Plugin"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  }
 },
 "required": [
  "track",
  "values"
 ],
 "type": "object"
}
```

## `plugin_slots`

Instrument, inserts, fader, pan and mute of tracks in the open Cubase project. Slot 0 = instrument, 1.. = inserts. Selects the tracks one after another, changes nothing.

```json
{
 "properties": {
  "tracks": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tracks"
  }
 },
 "type": "object"
}
```

## `preset_backup`

Back up the preset catalogue (sounds, ratings, measurements, use in projects) into one file that is read back and compared. Preset files and Cubase projects are not in it. A second copy goes to the backup folder named in the config.

```json
{
 "properties": {
  "label": {
   "default": "",
   "title": "Label",
   "type": "string"
  }
 },
 "type": "object"
}
```

## `preset_backup_list`

Backups of the preset catalogue, newest first, each one checked, with what is in it.

```json
{
 "properties": {},
 "type": "object"
}
```

## `preset_index`

Take every .vstpreset file on disk into the preset catalogue, which all projects share: name, plug-in, bank, tags of the file. Looks in the VST3 preset folders (OneDrive too), in the preset folders of the config and in folders. Files are only read; ratings and measurements stay when it runs again. Factory sounds inside the browser of a plug-in or in .vstsound are not visible.

```json
{
 "properties": {
  "folders": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Folders"
  }
 },
 "type": "object"
}
```

## `preset_rate`

Keep the judgement of the user on a sound in the catalogue: rating 1..5, avoid, a note, own tags (they replace the former own tags), used_in = name of a project it sounds in (preset_use also keeps track and role). The sound: its id, or plugin and preset by name; a new name is taken in, so only names that the user gave or that were read in the plug-in.

```json
{
 "properties": {
  "preset_id": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Preset Id"
  },
  "plugin": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Plugin"
  },
  "preset": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Preset"
  },
  "rating": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Rating"
  },
  "avoid": {
   "anyOf": [
    {
     "type": "boolean"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Avoid"
  },
  "note": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Note"
  },
  "tags": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tags"
  },
  "used_in": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Used In"
  }
 },
 "type": "object"
}
```

## `preset_release`

A preset no longer sounds in a project: close its record (it stays in the history), by track and slot, by role, or by id for all its places. mistake=true deletes a record that was wrong from the beginning.

```json
{
 "properties": {
  "track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track"
  },
  "role": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Role"
  },
  "preset_id": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Preset Id"
  },
  "project": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Project"
  },
  "slot": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Slot"
  },
  "mistake": {
   "default": false,
   "title": "Mistake",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `preset_restore`

Bring the preset catalogue back from a backup: file = a name from preset_backup_list, or a path. It replaces the present catalogue; projects and preset files are not touched. Without confirm only what would be lost and what comes back. The present state is backed up first.

```json
{
 "properties": {
  "file": {
   "title": "File",
   "type": "string"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  }
 },
 "required": [
  "file"
 ],
 "type": "object"
}
```

## `preset_search`

Find sounds for a task in the preset catalogue. kind = a timbre kind of sound_design_create_plan; targets = own ranges of measured values, e.g. {"attack_s": [2, 10], "spectral_centroid_hz": [80, 700], "pitched": true}; text = words that all have to appear in name, plug-in, bank, tags or note; note_range = [lowest, highest] MIDI note of the part; not_used_in = projects whose sounds shall not come back. 'measured' is ranked by exported audio, 'by_name_only' is a guess from words: measure before praising. Sounds marked avoid are left out.

```json
{
 "properties": {
  "kind": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Kind"
  },
  "text": {
   "default": "",
   "title": "Text",
   "type": "string"
  },
  "plugin": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Plugin"
  },
  "targets": {
   "anyOf": [
    {
     "additionalProperties": {
      "anyOf": [
       {
        "type": "boolean"
       },
       {
        "items": {
         "type": "number"
        },
        "type": "array"
       }
      ]
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Targets"
  },
  "note_range": {
   "anyOf": [
    {
     "items": {
      "type": "integer"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Note Range"
  },
  "not_used_in": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Not Used In"
  },
  "min_rating": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Min Rating"
  },
  "limit": {
   "default": 8,
   "title": "Limit",
   "type": "integer"
  }
 },
 "type": "object"
}
```

## `preset_usage`

Which presets sound in which project. With project (or the current one): every track with its preset, what was there before, and sounds shared with other projects. all_projects=true: the projects, the most used presets, and those used in several projects. The id of a preset: every place of one preset. check_cubase=true compares with the open Cubase project: tracks without a record, another plug-in, changed settings.

```json
{
 "properties": {
  "project": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Project"
  },
  "preset_id": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Preset Id"
  },
  "all_projects": {
   "default": false,
   "title": "All Projects",
   "type": "boolean"
  },
  "check_cubase": {
   "default": false,
   "title": "Check Cubase",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `preset_use`

Record that a preset now sounds in a project: on a track (slot 0 = instrument, 1.. = inserts), or in a role if there is no track yet. The preset that was there before goes into the history. project: default the current one. The sound: its id, or plugin and preset by name. check_cubase=true also keeps the plug-in settings of the track in the open Cubase project, so that preset_usage can notice changes. Call it whenever the user has loaded or changed a sound; Nocturne cannot see the name of a preset in Cubase.

```json
{
 "properties": {
  "preset_id": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Preset Id"
  },
  "plugin": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Plugin"
  },
  "preset": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Preset"
  },
  "track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track"
  },
  "role": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Role"
  },
  "project": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Project"
  },
  "slot": {
   "default": 0,
   "title": "Slot",
   "type": "integer"
  },
  "note": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Note"
  },
  "check_cubase": {
   "default": false,
   "title": "Check Cubase",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `project_analyze`

Analyse the current project: form/dramaturgy, harmony, counterpoint quality, repetition.

```json
{
 "properties": {},
 "type": "object"
}
```

## `project_create`

Create a new Nocturne project (notes, form, memory). Cubase is not touched.

```json
{
 "properties": {
  "title": {
   "title": "Title",
   "type": "string"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "root": {
   "default": "D",
   "title": "Root",
   "type": "string"
  },
  "mode": {
   "default": "phrygian",
   "title": "Mode",
   "type": "string"
  },
  "tempo": {
   "default": 60.0,
   "title": "Tempo",
   "type": "number"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "concept": {
   "default": "",
   "title": "Concept",
   "type": "string"
  },
  "style_params": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "number"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Style Params"
  }
 },
 "required": [
  "title"
 ],
 "type": "object"
}
```

## `project_get_capabilities`

What this installation can really do right now (verified vs. not). check_cubase=true also asks the open Cubase.

```json
{
 "properties": {
  "check_cubase": {
   "default": false,
   "title": "Check Cubase",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `project_get_state`

Current project state: summary of the Nocturne project and, on request, what is open in Cubase right now.

```json
{
 "properties": {
  "include_cubase": {
   "default": false,
   "title": "Include Cubase",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `project_list`

List stored Nocturne projects.

```json
{
 "properties": {},
 "type": "object"
}
```

## `project_load`

Load a stored project by id or title and make it current (memory context included).

```json
{
 "properties": {
  "key": {
   "title": "Key",
   "type": "string"
  }
 },
 "required": [
  "key"
 ],
 "type": "object"
}
```

## `project_restore`

Restore the Nocturne project from a stored snapshot id. The present state is kept as a snapshot first.

```json
{
 "properties": {
  "variant_id": {
   "title": "Variant Id",
   "type": "integer"
  }
 },
 "required": [
  "variant_id"
 ],
 "type": "object"
}
```

## `project_save`

Store the Nocturne project and its memory. The .cpr is saved by the user in Cubase (Ctrl+S).

```json
{
 "properties": {},
 "type": "object"
}
```

## `project_snapshot`

Snapshot of the Nocturne project (not of the .cpr); restore it with project_restore.

```json
{
 "properties": {
  "label": {
   "default": "",
   "title": "Label",
   "type": "string"
  }
 },
 "type": "object"
}
```

## `reference_analyze`

Analyse a reference: tempo, key/mode hypotheses, sections, dynamics, spectrum, space, tension (all with confidence).

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  },
  "max_seconds": {
   "default": 600,
   "title": "Max Seconds",
   "type": "number"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `reference_analyze_structure`

Structure only: section boundaries and form labels with confidence.

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `reference_compare_project`

Compare a project render with a reference (loudness, spectrum, stereo, dynamics).

```json
{
 "properties": {
  "project_render": {
   "title": "Project Render",
   "type": "string"
  },
  "reference_path": {
   "title": "Reference Path",
   "type": "string"
  }
 },
 "required": [
  "project_render",
  "reference_path"
 ],
 "type": "object"
}
```

## `reference_extract_style_profile`

Build a ReferenceStyleProfile from one or more references (principles only, never notes).

```json
{
 "properties": {
  "paths": {
   "items": {
    "type": "string"
   },
   "title": "Paths",
   "type": "array"
  }
 },
 "required": [
  "paths"
 ],
 "type": "object"
}
```

## `reference_generate_composition_plan`

Turn a ReferenceStyleProfile into a composition plan (style blend, tempo, modes, section plan).

```json
{
 "properties": {
  "style_profile": {
   "additionalProperties": true,
   "title": "Style Profile",
   "type": "object"
  },
  "bars": {
   "default": 64,
   "title": "Bars",
   "type": "integer"
  }
 },
 "required": [
  "style_profile"
 ],
 "type": "object"
}
```

## `reference_import`

Import a local reference file (audio/MIDI) into the workspace (links/streams: only with permitted local copies).

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `rhythm_create_variation`

Variation of a drum part: density change, accent shift, ghost notes, humanize.

```json
{
 "properties": {
  "notes": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Notes",
   "type": "array"
  },
  "density": {
   "default": 1.0,
   "title": "Density",
   "type": "number"
  },
  "shift_accents": {
   "default": 0,
   "title": "Shift Accents",
   "type": "integer"
  },
  "humanize": {
   "default": 0.3,
   "title": "Humanize",
   "type": "number"
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  }
 },
 "required": [
  "notes"
 ],
 "type": "object"
}
```

## `rhythm_euclidean`

Euclidean rhythm pattern (pulses over steps with rotation).

```json
{
 "properties": {
  "pulses": {
   "title": "Pulses",
   "type": "integer"
  },
  "steps": {
   "title": "Steps",
   "type": "integer"
  },
  "rotate": {
   "default": 0,
   "title": "Rotate",
   "type": "integer"
  }
 },
 "required": [
  "pulses",
  "steps"
 ],
 "type": "object"
}
```

## `rhythm_generate`

Rhythm part (ritual, four_floor, halftime, cinematic, march, sequencer, polyrhythm, euclidean, sparse) with swing, humanize, ghost notes, fills.

```json
{
 "properties": {
  "kind": {
   "default": "ritual",
   "title": "Kind",
   "type": "string"
  },
  "bars": {
   "default": 4,
   "title": "Bars",
   "type": "integer"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  },
  "density": {
   "default": 0.5,
   "title": "Density",
   "type": "number"
  },
  "swing": {
   "default": 0.0,
   "title": "Swing",
   "type": "number"
  },
  "humanize": {
   "default": 0.3,
   "title": "Humanize",
   "type": "number"
  },
  "drum_map": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "integer"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Drum Map"
  },
  "fill_last_bar": {
   "default": true,
   "title": "Fill Last Bar",
   "type": "boolean"
  },
  "accent_pattern": {
   "anyOf": [
    {
     "items": {
      "type": "integer"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Accent Pattern"
  },
  "timbre_profile": {
   "anyOf": [
    {
     "additionalProperties": true,
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Timbre Profile"
  },
  "tempo_bpm": {
   "default": 90,
   "title": "Tempo Bpm",
   "type": "number"
  }
 },
 "type": "object"
}
```

## `rhythm_generate_fill`

Fill-in for transitions.

```json
{
 "properties": {
  "length_beats": {
   "default": 2.0,
   "title": "Length Beats",
   "type": "number"
  },
  "kind": {
   "default": "cinematic",
   "title": "Kind",
   "type": "string"
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  },
  "drum_map": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "integer"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Drum Map"
  }
 },
 "type": "object"
}
```

## `rhythm_generate_timbre_aware`

Rhythm using the stored drum TimbreProfile and the discovered drum map of the loaded kit (never assumes GM).

```json
{
 "properties": {
  "kind": {
   "default": "ritual",
   "title": "Kind",
   "type": "string"
  },
  "bars": {
   "default": 4,
   "title": "Bars",
   "type": "integer"
  },
  "role": {
   "default": "rhythm",
   "title": "Role",
   "type": "string"
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  },
  "density": {
   "default": 0.5,
   "title": "Density",
   "type": "number"
  },
  "tempo_bpm": {
   "default": 90,
   "title": "Tempo Bpm",
   "type": "number"
  }
 },
 "type": "object"
}
```

## `scaler_analyze`

Analyse harmony and voices: tonal centres along the piece, chords with functions, tension, voice leading, independence. source = 'scaler' (read now) or a plan_id.

```json
{
 "properties": {
  "source": {
   "default": "scaler",
   "title": "Source",
   "type": "string"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  }
 },
 "type": "object"
}
```

## `scaler_apply_arrangement`

Write a plan into Scaler: harmony to the Main Track, each voice to its own User Track, then read back and compare every note. Without confirm it only shows what would happen.

```json
{
 "properties": {
  "plan_id": {
   "title": "Plan Id",
   "type": "string"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  },
  "tracks": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tracks"
  },
  "harmony": {
   "default": true,
   "title": "Harmony",
   "type": "boolean"
  },
  "variant": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Variant"
  },
  "replace_existing": {
   "default": false,
   "title": "Replace Existing",
   "type": "boolean"
  },
  "set_tempo": {
   "default": true,
   "title": "Set Tempo",
   "type": "boolean"
  },
  "check_sound": {
   "default": true,
   "title": "Check Sound",
   "type": "boolean"
  }
 },
 "required": [
  "plan_id"
 ],
 "type": "object"
}
```

## `scaler_apply_modulation`

Write the chosen modulation into Scaler. Appended to the current harmony when it was planned with continue_from_scaler; replaces nothing without replace_existing.

```json
{
 "properties": {
  "plan_id": {
   "title": "Plan Id",
   "type": "string"
  },
  "variant": {
   "title": "Variant",
   "type": "string"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  },
  "replace_existing": {
   "default": false,
   "title": "Replace Existing",
   "type": "boolean"
  },
  "check_sound": {
   "default": true,
   "title": "Check Sound",
   "type": "boolean"
  }
 },
 "required": [
  "plan_id",
  "variant"
 ],
 "type": "object"
}
```

## `scaler_capabilities`

Scaler Capability Matrix: what was really proved, reading and writing apart, for the connected host.

```json
{
 "properties": {},
 "type": "object"
}
```

## `scaler_check_balance`

Listen: exports the audio of Scaler track by track and measures whether the melody and every other voice are heard, whether a sound only strikes or throbs, and whether the mix may clip. Suggests sounds or faders for scaler_set_sounds. Uses Solo and Mute for a moment and puts them back; about 13 seconds per track, Scaler's window stays in front. tracks = only these against the rest. Runs by itself after a verified write or change of sounds (check_sound=false skips it).

```json
{
 "properties": {
  "tracks": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tracks"
  }
 },
 "type": "object"
}
```

## `scaler_check_in_cubase`

Prove that an export of scaler_export_to_cubase is in the project OPEN in Cubase: Cubase writes its own MIDI file, every voice is compared with its track note by note. Reads only. project_path = the .cpr file. Muted tracks and muted events are not readable. Chord Track and Arranger Track cannot be read by any interface of Cubase: look at them.

```json
{
 "properties": {
  "export_id": {
   "title": "Export Id",
   "type": "string"
  },
  "project_path": {
   "title": "Project Path",
   "type": "string"
  }
 },
 "required": [
  "export_id",
  "project_path"
 ],
 "type": "object"
}
```

## `scaler_clear_sketch`

Empty the Sketch lanes that SIE wrote and nobody changed since; every other lane stays. Lanes are not part of a version, so scaler_rollback leaves them alone.

```json
{
 "properties": {
  "lanes": {
   "anyOf": [
    {
     "items": {
      "type": "integer"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Lanes"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `scaler_compose`

Compose from a Russian or English prompt, or from a structured task: tonal map, harmony in 3 variants, modulations, independent voices, quality scores. Returns a plan; with confirm=true it is also written into the connected Scaler and verified by readback. timbre_profiles = measured TimbreProfiles by role; those of the open Nocturne project are used by themselves.

```json
{
 "$defs": {
  "ModulationSpec": {
   "additionalProperties": false,
   "properties": {
    "root": {
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "title": "Mode",
     "type": "string"
    },
    "bars": {
     "default": 16,
     "description": "length of the transition itself",
     "maximum": 64,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "at_bar": {
     "anyOf": [
      {
       "minimum": 1,
       "type": "integer"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "1-based first bar of the transition; None = spread evenly",
     "title": "At Bar"
    },
    "variant": {
     "anyOf": [
      {
       "enum": [
        "seamless",
        "dark_cinematic",
        "abyssal"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Variant"
    }
   },
   "required": [
    "root",
    "mode"
   ],
   "title": "ModulationSpec",
   "type": "object"
  },
  "ScalerTask": {
   "additionalProperties": false,
   "description": "What to compose. Every field has a musically sensible default; explicit values override genre advice.",
   "properties": {
    "prompt": {
     "default": "",
     "title": "Prompt",
     "type": "string"
    },
    "root": {
     "default": "D",
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "default": "phrygian",
     "title": "Mode",
     "type": "string"
    },
    "styles": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Styles",
     "type": "object"
    },
    "bars": {
     "default": 16,
     "maximum": 512,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "bpm": {
     "default": 60.0,
     "maximum": 300,
     "minimum": 20,
     "title": "Bpm",
     "type": "number"
    },
    "meter": {
     "default": 4,
     "maximum": 12,
     "minimum": 2,
     "title": "Meter",
     "type": "integer"
    },
    "voices": {
     "default": 4,
     "maximum": 8,
     "minimum": 2,
     "title": "Voices",
     "type": "integer"
    },
    "voice_leading": {
     "anyOf": [
      {
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Voice Leading"
    },
    "tracks": {
     "items": {
      "type": "string"
     },
     "title": "Tracks",
     "type": "array"
    },
    "dials": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Dials",
     "type": "object"
    },
    "bars_per_chord": {
     "anyOf": [
      {
       "exclusiveMinimum": 0,
       "maximum": 16,
       "type": "number"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Bars Per Chord"
    },
    "modulations": {
     "items": {
      "$ref": "#/$defs/ModulationSpec"
     },
     "title": "Modulations",
     "type": "array"
    },
    "melody": {
     "anyOf": [
      {
       "items": {
        "additionalProperties": true,
        "type": "object"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "source melody: {pitch,start,duration,velocity} in beats",
     "title": "Melody"
    },
    "chords": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "existing progression as chord symbols, one per slot",
     "title": "Chords"
    },
    "form": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Form"
    },
    "counterpoint": {
     "anyOf": [
      {
       "enum": [
        "free",
        "imitation",
        "canon",
        "inversion",
        "augmentation",
        "diminution"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "None = what the style suggests",
     "title": "Counterpoint"
    },
    "variants": {
     "default": 3,
     "maximum": 6,
     "minimum": 1,
     "title": "Variants",
     "type": "integer"
    },
    "seed": {
     "default": 0,
     "title": "Seed",
     "type": "integer"
    },
    "timbres": {
     "additionalProperties": {
      "type": "string"
     },
     "description": "role -> instrument / timbre id",
     "title": "Timbres",
     "type": "object"
    },
    "assumptions": {
     "items": {
      "type": "string"
     },
     "title": "Assumptions",
     "type": "array"
    }
   },
   "title": "ScalerTask",
   "type": "object"
  }
 },
 "properties": {
  "prompt": {
   "default": "",
   "title": "Prompt",
   "type": "string"
  },
  "task": {
   "anyOf": [
    {
     "$ref": "#/$defs/ScalerTask"
    },
    {
     "type": "null"
    }
   ],
   "default": null
  },
  "character": {
   "default": "atmospheric_smooth",
   "enum": [
    "atmospheric_smooth",
    "dark_expressive",
    "experimental"
   ],
   "title": "Character",
   "type": "string"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  },
  "replace_existing": {
   "default": false,
   "title": "Replace Existing",
   "type": "boolean"
  },
  "timbre_profiles": {
   "anyOf": [
    {
     "additionalProperties": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Timbre Profiles"
  },
  "check_sound": {
   "default": true,
   "title": "Check Sound",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `scaler_connect`

Connect to an ALREADY OPEN Scaler 3 (plug-in window in Cubase 16, or standalone). Reads only. SCALER_FIRST works inside Scaler, SCALER_ASSISTED prepares and checks while the user acts, NOCTURNE_FIRST only plans. Cubase stays open.

```json
{
 "properties": {
  "mode": {
   "default": "SCALER_FIRST",
   "enum": [
    "SCALER_FIRST",
    "SCALER_ASSISTED",
    "NOCTURNE_FIRST"
   ],
   "title": "Mode",
   "type": "string"
  },
  "pid": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Pid"
  },
  "hwnd": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Hwnd"
  },
  "midi_port": {
   "default": "MusicAI Keys",
   "title": "Midi Port",
   "type": "string"
  }
 },
 "type": "object"
}
```

## `scaler_create_sketch`

Put alternatives into separate EMPTY Sketch lanes (8 chords each); Main Track and filled lanes are never touched.

```json
{
 "properties": {
  "plan_id": {
   "title": "Plan Id",
   "type": "string"
  },
  "variants": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Variants"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  }
 },
 "required": [
  "plan_id"
 ],
 "type": "object"
}
```

## `scaler_create_track`

Create one new User Track with exact notes (given, or one role of a plan).

```json
{
 "properties": {
  "name": {
   "title": "Name",
   "type": "string"
  },
  "notes": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Notes"
  },
  "plan_id": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Plan Id"
  },
  "role": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Role"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  },
  "check_sound": {
   "default": true,
   "title": "Check Sound",
   "type": "boolean"
  }
 },
 "required": [
  "name"
 ],
 "type": "object"
}
```

## `scaler_disconnect`

End the Scaler session. Scaler and Cubase stay open; versions, backups and plans are kept in the workspace.

```json
{
 "properties": {},
 "type": "object"
}
```

## `scaler_doctor`

Check everything the Scaler engine needs: Scaler, windows, MIDI port, UI Automation, interface scale, workspace. Changes nothing.

```json
{
 "properties": {},
 "type": "object"
}
```

## `scaler_edit_track`

Change a range of bars of a voice in Scaler and prove that all other bars stayed the same. operation: replace (with notes), transpose (semitones), delete, or rework (new independent, more expressive line). The new version becomes a new track; the old one is removed only if SIE made it or replace_original=true.

```json
{
 "properties": {
  "track": {
   "title": "Track",
   "type": "string"
  },
  "from_bar": {
   "title": "From Bar",
   "type": "integer"
  },
  "to_bar": {
   "title": "To Bar",
   "type": "integer"
  },
  "operation": {
   "default": "replace",
   "enum": [
    "replace",
    "transpose",
    "delete",
    "rework"
   ],
   "title": "Operation",
   "type": "string"
  },
  "notes": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Notes"
  },
  "semitones": {
   "default": 0,
   "title": "Semitones",
   "type": "integer"
  },
  "prompt": {
   "default": "",
   "title": "Prompt",
   "type": "string"
  },
  "replace_original": {
   "default": false,
   "title": "Replace Original",
   "type": "boolean"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  },
  "check_sound": {
   "default": true,
   "title": "Check Sound",
   "type": "boolean"
  }
 },
 "required": [
  "track",
  "from_bar",
  "to_bar"
 ],
 "type": "object"
}
```

## `scaler_export_midi`

Export MIDI: from Scaler itself, or of a plan (EXPORTED_MIDI_ONLY: that is not a change in Scaler).

```json
{
 "properties": {
  "source": {
   "default": "scaler",
   "title": "Source",
   "type": "string"
  },
  "path": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Path"
  }
 },
 "type": "object"
}
```

## `scaler_export_to_cubase`

Hand the piece over to Cubase as files: every voice as exact MIDI cut at the parts, the Main Track's repeated chords tied to held ones, a chord guide for the Chord Track, scales, and the parts for the Arranger Track. parts = [{name, from_bar, to_bar}] covering every bar; left out, they are suggested from the entries of the voices. track_names = {Scaler track: Cubase track} is needed for scaler_check_in_cubase. Cubase itself is not touched: EXPORTED_MIDI_ONLY.

```json
{
 "properties": {
  "parts": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Parts"
  },
  "track_names": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "string"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track Names"
  },
  "source": {
   "default": "scaler",
   "title": "Source",
   "type": "string"
  },
  "title": {
   "default": "Scaler",
   "title": "Title",
   "type": "string"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  }
 },
 "type": "object"
}
```

## `scaler_generate_bass`

Bass or drone under existing harmony.

```json
{
 "$defs": {
  "ModulationSpec": {
   "additionalProperties": false,
   "properties": {
    "root": {
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "title": "Mode",
     "type": "string"
    },
    "bars": {
     "default": 16,
     "description": "length of the transition itself",
     "maximum": 64,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "at_bar": {
     "anyOf": [
      {
       "minimum": 1,
       "type": "integer"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "1-based first bar of the transition; None = spread evenly",
     "title": "At Bar"
    },
    "variant": {
     "anyOf": [
      {
       "enum": [
        "seamless",
        "dark_cinematic",
        "abyssal"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Variant"
    }
   },
   "required": [
    "root",
    "mode"
   ],
   "title": "ModulationSpec",
   "type": "object"
  },
  "ScalerTask": {
   "additionalProperties": false,
   "description": "What to compose. Every field has a musically sensible default; explicit values override genre advice.",
   "properties": {
    "prompt": {
     "default": "",
     "title": "Prompt",
     "type": "string"
    },
    "root": {
     "default": "D",
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "default": "phrygian",
     "title": "Mode",
     "type": "string"
    },
    "styles": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Styles",
     "type": "object"
    },
    "bars": {
     "default": 16,
     "maximum": 512,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "bpm": {
     "default": 60.0,
     "maximum": 300,
     "minimum": 20,
     "title": "Bpm",
     "type": "number"
    },
    "meter": {
     "default": 4,
     "maximum": 12,
     "minimum": 2,
     "title": "Meter",
     "type": "integer"
    },
    "voices": {
     "default": 4,
     "maximum": 8,
     "minimum": 2,
     "title": "Voices",
     "type": "integer"
    },
    "voice_leading": {
     "anyOf": [
      {
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Voice Leading"
    },
    "tracks": {
     "items": {
      "type": "string"
     },
     "title": "Tracks",
     "type": "array"
    },
    "dials": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Dials",
     "type": "object"
    },
    "bars_per_chord": {
     "anyOf": [
      {
       "exclusiveMinimum": 0,
       "maximum": 16,
       "type": "number"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Bars Per Chord"
    },
    "modulations": {
     "items": {
      "$ref": "#/$defs/ModulationSpec"
     },
     "title": "Modulations",
     "type": "array"
    },
    "melody": {
     "anyOf": [
      {
       "items": {
        "additionalProperties": true,
        "type": "object"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "source melody: {pitch,start,duration,velocity} in beats",
     "title": "Melody"
    },
    "chords": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "existing progression as chord symbols, one per slot",
     "title": "Chords"
    },
    "form": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Form"
    },
    "counterpoint": {
     "anyOf": [
      {
       "enum": [
        "free",
        "imitation",
        "canon",
        "inversion",
        "augmentation",
        "diminution"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "None = what the style suggests",
     "title": "Counterpoint"
    },
    "variants": {
     "default": 3,
     "maximum": 6,
     "minimum": 1,
     "title": "Variants",
     "type": "integer"
    },
    "seed": {
     "default": 0,
     "title": "Seed",
     "type": "integer"
    },
    "timbres": {
     "additionalProperties": {
      "type": "string"
     },
     "description": "role -> instrument / timbre id",
     "title": "Timbres",
     "type": "object"
    },
    "assumptions": {
     "items": {
      "type": "string"
     },
     "title": "Assumptions",
     "type": "array"
    }
   },
   "title": "ScalerTask",
   "type": "object"
  }
 },
 "properties": {
  "source": {
   "default": "scaler",
   "title": "Source",
   "type": "string"
  },
  "kind": {
   "default": "modal",
   "enum": [
    "modal",
    "drone",
    "pedal",
    "root",
    "root_fifth",
    "ostinato",
    "berlin_sequence",
    "synthwave",
    "modal_walk"
   ],
   "title": "Kind",
   "type": "string"
  },
  "prompt": {
   "default": "",
   "title": "Prompt",
   "type": "string"
  },
  "task": {
   "anyOf": [
    {
     "$ref": "#/$defs/ScalerTask"
    },
    {
     "type": "null"
    }
   ],
   "default": null
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  }
 },
 "type": "object"
}
```

## `scaler_generate_counterpoint`

Independent counterpoint to a voice of the current material: free, imitation, canon, inversion, augmentation, diminution, or strict species 1-4. count=2 writes two complementary lines.

```json
{
 "$defs": {
  "ModulationSpec": {
   "additionalProperties": false,
   "properties": {
    "root": {
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "title": "Mode",
     "type": "string"
    },
    "bars": {
     "default": 16,
     "description": "length of the transition itself",
     "maximum": 64,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "at_bar": {
     "anyOf": [
      {
       "minimum": 1,
       "type": "integer"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "1-based first bar of the transition; None = spread evenly",
     "title": "At Bar"
    },
    "variant": {
     "anyOf": [
      {
       "enum": [
        "seamless",
        "dark_cinematic",
        "abyssal"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Variant"
    }
   },
   "required": [
    "root",
    "mode"
   ],
   "title": "ModulationSpec",
   "type": "object"
  },
  "ScalerTask": {
   "additionalProperties": false,
   "description": "What to compose. Every field has a musically sensible default; explicit values override genre advice.",
   "properties": {
    "prompt": {
     "default": "",
     "title": "Prompt",
     "type": "string"
    },
    "root": {
     "default": "D",
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "default": "phrygian",
     "title": "Mode",
     "type": "string"
    },
    "styles": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Styles",
     "type": "object"
    },
    "bars": {
     "default": 16,
     "maximum": 512,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "bpm": {
     "default": 60.0,
     "maximum": 300,
     "minimum": 20,
     "title": "Bpm",
     "type": "number"
    },
    "meter": {
     "default": 4,
     "maximum": 12,
     "minimum": 2,
     "title": "Meter",
     "type": "integer"
    },
    "voices": {
     "default": 4,
     "maximum": 8,
     "minimum": 2,
     "title": "Voices",
     "type": "integer"
    },
    "voice_leading": {
     "anyOf": [
      {
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Voice Leading"
    },
    "tracks": {
     "items": {
      "type": "string"
     },
     "title": "Tracks",
     "type": "array"
    },
    "dials": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Dials",
     "type": "object"
    },
    "bars_per_chord": {
     "anyOf": [
      {
       "exclusiveMinimum": 0,
       "maximum": 16,
       "type": "number"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Bars Per Chord"
    },
    "modulations": {
     "items": {
      "$ref": "#/$defs/ModulationSpec"
     },
     "title": "Modulations",
     "type": "array"
    },
    "melody": {
     "anyOf": [
      {
       "items": {
        "additionalProperties": true,
        "type": "object"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "source melody: {pitch,start,duration,velocity} in beats",
     "title": "Melody"
    },
    "chords": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "existing progression as chord symbols, one per slot",
     "title": "Chords"
    },
    "form": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Form"
    },
    "counterpoint": {
     "anyOf": [
      {
       "enum": [
        "free",
        "imitation",
        "canon",
        "inversion",
        "augmentation",
        "diminution"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "None = what the style suggests",
     "title": "Counterpoint"
    },
    "variants": {
     "default": 3,
     "maximum": 6,
     "minimum": 1,
     "title": "Variants",
     "type": "integer"
    },
    "seed": {
     "default": 0,
     "title": "Seed",
     "type": "integer"
    },
    "timbres": {
     "additionalProperties": {
      "type": "string"
     },
     "description": "role -> instrument / timbre id",
     "title": "Timbres",
     "type": "object"
    },
    "assumptions": {
     "items": {
      "type": "string"
     },
     "title": "Assumptions",
     "type": "array"
    }
   },
   "title": "ScalerTask",
   "type": "object"
  }
 },
 "properties": {
  "source": {
   "default": "scaler",
   "title": "Source",
   "type": "string"
  },
  "against": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Against"
  },
  "kind": {
   "default": "free",
   "enum": [
    "free",
    "imitation",
    "canon",
    "inversion",
    "augmentation",
    "diminution",
    "species1",
    "species2",
    "species3",
    "species4"
   ],
   "title": "Kind",
   "type": "string"
  },
  "count": {
   "default": 1,
   "enum": [
    1,
    2
   ],
   "title": "Count",
   "type": "integer"
  },
  "position": {
   "default": "below",
   "enum": [
    "below",
    "above"
   ],
   "title": "Position",
   "type": "string"
  },
  "prompt": {
   "default": "",
   "title": "Prompt",
   "type": "string"
  },
  "task": {
   "anyOf": [
    {
     "$ref": "#/$defs/ScalerTask"
    },
    {
     "type": "null"
    }
   ],
   "default": null
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  }
 },
 "type": "object"
}
```

## `scaler_generate_harmony`

Harmony only, in at least three variants (atmospheric smooth, dark expressive, experimental).

```json
{
 "$defs": {
  "ModulationSpec": {
   "additionalProperties": false,
   "properties": {
    "root": {
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "title": "Mode",
     "type": "string"
    },
    "bars": {
     "default": 16,
     "description": "length of the transition itself",
     "maximum": 64,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "at_bar": {
     "anyOf": [
      {
       "minimum": 1,
       "type": "integer"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "1-based first bar of the transition; None = spread evenly",
     "title": "At Bar"
    },
    "variant": {
     "anyOf": [
      {
       "enum": [
        "seamless",
        "dark_cinematic",
        "abyssal"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Variant"
    }
   },
   "required": [
    "root",
    "mode"
   ],
   "title": "ModulationSpec",
   "type": "object"
  },
  "ScalerTask": {
   "additionalProperties": false,
   "description": "What to compose. Every field has a musically sensible default; explicit values override genre advice.",
   "properties": {
    "prompt": {
     "default": "",
     "title": "Prompt",
     "type": "string"
    },
    "root": {
     "default": "D",
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "default": "phrygian",
     "title": "Mode",
     "type": "string"
    },
    "styles": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Styles",
     "type": "object"
    },
    "bars": {
     "default": 16,
     "maximum": 512,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "bpm": {
     "default": 60.0,
     "maximum": 300,
     "minimum": 20,
     "title": "Bpm",
     "type": "number"
    },
    "meter": {
     "default": 4,
     "maximum": 12,
     "minimum": 2,
     "title": "Meter",
     "type": "integer"
    },
    "voices": {
     "default": 4,
     "maximum": 8,
     "minimum": 2,
     "title": "Voices",
     "type": "integer"
    },
    "voice_leading": {
     "anyOf": [
      {
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Voice Leading"
    },
    "tracks": {
     "items": {
      "type": "string"
     },
     "title": "Tracks",
     "type": "array"
    },
    "dials": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Dials",
     "type": "object"
    },
    "bars_per_chord": {
     "anyOf": [
      {
       "exclusiveMinimum": 0,
       "maximum": 16,
       "type": "number"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Bars Per Chord"
    },
    "modulations": {
     "items": {
      "$ref": "#/$defs/ModulationSpec"
     },
     "title": "Modulations",
     "type": "array"
    },
    "melody": {
     "anyOf": [
      {
       "items": {
        "additionalProperties": true,
        "type": "object"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "source melody: {pitch,start,duration,velocity} in beats",
     "title": "Melody"
    },
    "chords": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "existing progression as chord symbols, one per slot",
     "title": "Chords"
    },
    "form": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Form"
    },
    "counterpoint": {
     "anyOf": [
      {
       "enum": [
        "free",
        "imitation",
        "canon",
        "inversion",
        "augmentation",
        "diminution"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "None = what the style suggests",
     "title": "Counterpoint"
    },
    "variants": {
     "default": 3,
     "maximum": 6,
     "minimum": 1,
     "title": "Variants",
     "type": "integer"
    },
    "seed": {
     "default": 0,
     "title": "Seed",
     "type": "integer"
    },
    "timbres": {
     "additionalProperties": {
      "type": "string"
     },
     "description": "role -> instrument / timbre id",
     "title": "Timbres",
     "type": "object"
    },
    "assumptions": {
     "items": {
      "type": "string"
     },
     "title": "Assumptions",
     "type": "array"
    }
   },
   "title": "ScalerTask",
   "type": "object"
  }
 },
 "properties": {
  "prompt": {
   "default": "",
   "title": "Prompt",
   "type": "string"
  },
  "task": {
   "anyOf": [
    {
     "$ref": "#/$defs/ScalerTask"
    },
    {
     "type": "null"
    }
   ],
   "default": null
  }
 },
 "type": "object"
}
```

## `scaler_generate_melody`

Main melody over existing harmony, developed from one motif.

```json
{
 "$defs": {
  "ModulationSpec": {
   "additionalProperties": false,
   "properties": {
    "root": {
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "title": "Mode",
     "type": "string"
    },
    "bars": {
     "default": 16,
     "description": "length of the transition itself",
     "maximum": 64,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "at_bar": {
     "anyOf": [
      {
       "minimum": 1,
       "type": "integer"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "1-based first bar of the transition; None = spread evenly",
     "title": "At Bar"
    },
    "variant": {
     "anyOf": [
      {
       "enum": [
        "seamless",
        "dark_cinematic",
        "abyssal"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Variant"
    }
   },
   "required": [
    "root",
    "mode"
   ],
   "title": "ModulationSpec",
   "type": "object"
  },
  "ScalerTask": {
   "additionalProperties": false,
   "description": "What to compose. Every field has a musically sensible default; explicit values override genre advice.",
   "properties": {
    "prompt": {
     "default": "",
     "title": "Prompt",
     "type": "string"
    },
    "root": {
     "default": "D",
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "default": "phrygian",
     "title": "Mode",
     "type": "string"
    },
    "styles": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Styles",
     "type": "object"
    },
    "bars": {
     "default": 16,
     "maximum": 512,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "bpm": {
     "default": 60.0,
     "maximum": 300,
     "minimum": 20,
     "title": "Bpm",
     "type": "number"
    },
    "meter": {
     "default": 4,
     "maximum": 12,
     "minimum": 2,
     "title": "Meter",
     "type": "integer"
    },
    "voices": {
     "default": 4,
     "maximum": 8,
     "minimum": 2,
     "title": "Voices",
     "type": "integer"
    },
    "voice_leading": {
     "anyOf": [
      {
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Voice Leading"
    },
    "tracks": {
     "items": {
      "type": "string"
     },
     "title": "Tracks",
     "type": "array"
    },
    "dials": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Dials",
     "type": "object"
    },
    "bars_per_chord": {
     "anyOf": [
      {
       "exclusiveMinimum": 0,
       "maximum": 16,
       "type": "number"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Bars Per Chord"
    },
    "modulations": {
     "items": {
      "$ref": "#/$defs/ModulationSpec"
     },
     "title": "Modulations",
     "type": "array"
    },
    "melody": {
     "anyOf": [
      {
       "items": {
        "additionalProperties": true,
        "type": "object"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "source melody: {pitch,start,duration,velocity} in beats",
     "title": "Melody"
    },
    "chords": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "existing progression as chord symbols, one per slot",
     "title": "Chords"
    },
    "form": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Form"
    },
    "counterpoint": {
     "anyOf": [
      {
       "enum": [
        "free",
        "imitation",
        "canon",
        "inversion",
        "augmentation",
        "diminution"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "None = what the style suggests",
     "title": "Counterpoint"
    },
    "variants": {
     "default": 3,
     "maximum": 6,
     "minimum": 1,
     "title": "Variants",
     "type": "integer"
    },
    "seed": {
     "default": 0,
     "title": "Seed",
     "type": "integer"
    },
    "timbres": {
     "additionalProperties": {
      "type": "string"
     },
     "description": "role -> instrument / timbre id",
     "title": "Timbres",
     "type": "object"
    },
    "assumptions": {
     "items": {
      "type": "string"
     },
     "title": "Assumptions",
     "type": "array"
    }
   },
   "title": "ScalerTask",
   "type": "object"
  }
 },
 "properties": {
  "source": {
   "default": "scaler",
   "title": "Source",
   "type": "string"
  },
  "prompt": {
   "default": "",
   "title": "Prompt",
   "type": "string"
  },
  "task": {
   "anyOf": [
    {
     "$ref": "#/$defs/ScalerTask"
    },
    {
     "type": "null"
    }
   ],
   "default": null
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  }
 },
 "type": "object"
}
```

## `scaler_generate_motion`

Moving texture from the chords: moving choir or pad voices, arpeggio, ostinato. These are exact notes, not Scaler Motions.

```json
{
 "$defs": {
  "ModulationSpec": {
   "additionalProperties": false,
   "properties": {
    "root": {
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "title": "Mode",
     "type": "string"
    },
    "bars": {
     "default": 16,
     "description": "length of the transition itself",
     "maximum": 64,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "at_bar": {
     "anyOf": [
      {
       "minimum": 1,
       "type": "integer"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "1-based first bar of the transition; None = spread evenly",
     "title": "At Bar"
    },
    "variant": {
     "anyOf": [
      {
       "enum": [
        "seamless",
        "dark_cinematic",
        "abyssal"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Variant"
    }
   },
   "required": [
    "root",
    "mode"
   ],
   "title": "ModulationSpec",
   "type": "object"
  },
  "ScalerTask": {
   "additionalProperties": false,
   "description": "What to compose. Every field has a musically sensible default; explicit values override genre advice.",
   "properties": {
    "prompt": {
     "default": "",
     "title": "Prompt",
     "type": "string"
    },
    "root": {
     "default": "D",
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "default": "phrygian",
     "title": "Mode",
     "type": "string"
    },
    "styles": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Styles",
     "type": "object"
    },
    "bars": {
     "default": 16,
     "maximum": 512,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "bpm": {
     "default": 60.0,
     "maximum": 300,
     "minimum": 20,
     "title": "Bpm",
     "type": "number"
    },
    "meter": {
     "default": 4,
     "maximum": 12,
     "minimum": 2,
     "title": "Meter",
     "type": "integer"
    },
    "voices": {
     "default": 4,
     "maximum": 8,
     "minimum": 2,
     "title": "Voices",
     "type": "integer"
    },
    "voice_leading": {
     "anyOf": [
      {
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Voice Leading"
    },
    "tracks": {
     "items": {
      "type": "string"
     },
     "title": "Tracks",
     "type": "array"
    },
    "dials": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Dials",
     "type": "object"
    },
    "bars_per_chord": {
     "anyOf": [
      {
       "exclusiveMinimum": 0,
       "maximum": 16,
       "type": "number"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Bars Per Chord"
    },
    "modulations": {
     "items": {
      "$ref": "#/$defs/ModulationSpec"
     },
     "title": "Modulations",
     "type": "array"
    },
    "melody": {
     "anyOf": [
      {
       "items": {
        "additionalProperties": true,
        "type": "object"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "source melody: {pitch,start,duration,velocity} in beats",
     "title": "Melody"
    },
    "chords": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "existing progression as chord symbols, one per slot",
     "title": "Chords"
    },
    "form": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Form"
    },
    "counterpoint": {
     "anyOf": [
      {
       "enum": [
        "free",
        "imitation",
        "canon",
        "inversion",
        "augmentation",
        "diminution"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "None = what the style suggests",
     "title": "Counterpoint"
    },
    "variants": {
     "default": 3,
     "maximum": 6,
     "minimum": 1,
     "title": "Variants",
     "type": "integer"
    },
    "seed": {
     "default": 0,
     "title": "Seed",
     "type": "integer"
    },
    "timbres": {
     "additionalProperties": {
      "type": "string"
     },
     "description": "role -> instrument / timbre id",
     "title": "Timbres",
     "type": "object"
    },
    "assumptions": {
     "items": {
      "type": "string"
     },
     "title": "Assumptions",
     "type": "array"
    }
   },
   "title": "ScalerTask",
   "type": "object"
  }
 },
 "properties": {
  "source": {
   "default": "scaler",
   "title": "Source",
   "type": "string"
  },
  "kind": {
   "default": "pad_voices",
   "enum": [
    "pad_voices",
    "choir_upper",
    "choir_lower",
    "arpeggio",
    "ostinato"
   ],
   "title": "Kind",
   "type": "string"
  },
  "prompt": {
   "default": "",
   "title": "Prompt",
   "type": "string"
  },
  "task": {
   "anyOf": [
    {
     "$ref": "#/$defs/ScalerTask"
    },
    {
     "type": "null"
    }
   ],
   "default": null
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  }
 },
 "type": "object"
}
```

## `scaler_generate_sequence`

Berlin School sequence over existing harmony; second=true writes the complementary one in the gaps of the first.

```json
{
 "$defs": {
  "ModulationSpec": {
   "additionalProperties": false,
   "properties": {
    "root": {
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "title": "Mode",
     "type": "string"
    },
    "bars": {
     "default": 16,
     "description": "length of the transition itself",
     "maximum": 64,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "at_bar": {
     "anyOf": [
      {
       "minimum": 1,
       "type": "integer"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "1-based first bar of the transition; None = spread evenly",
     "title": "At Bar"
    },
    "variant": {
     "anyOf": [
      {
       "enum": [
        "seamless",
        "dark_cinematic",
        "abyssal"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Variant"
    }
   },
   "required": [
    "root",
    "mode"
   ],
   "title": "ModulationSpec",
   "type": "object"
  },
  "ScalerTask": {
   "additionalProperties": false,
   "description": "What to compose. Every field has a musically sensible default; explicit values override genre advice.",
   "properties": {
    "prompt": {
     "default": "",
     "title": "Prompt",
     "type": "string"
    },
    "root": {
     "default": "D",
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "default": "phrygian",
     "title": "Mode",
     "type": "string"
    },
    "styles": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Styles",
     "type": "object"
    },
    "bars": {
     "default": 16,
     "maximum": 512,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "bpm": {
     "default": 60.0,
     "maximum": 300,
     "minimum": 20,
     "title": "Bpm",
     "type": "number"
    },
    "meter": {
     "default": 4,
     "maximum": 12,
     "minimum": 2,
     "title": "Meter",
     "type": "integer"
    },
    "voices": {
     "default": 4,
     "maximum": 8,
     "minimum": 2,
     "title": "Voices",
     "type": "integer"
    },
    "voice_leading": {
     "anyOf": [
      {
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Voice Leading"
    },
    "tracks": {
     "items": {
      "type": "string"
     },
     "title": "Tracks",
     "type": "array"
    },
    "dials": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Dials",
     "type": "object"
    },
    "bars_per_chord": {
     "anyOf": [
      {
       "exclusiveMinimum": 0,
       "maximum": 16,
       "type": "number"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Bars Per Chord"
    },
    "modulations": {
     "items": {
      "$ref": "#/$defs/ModulationSpec"
     },
     "title": "Modulations",
     "type": "array"
    },
    "melody": {
     "anyOf": [
      {
       "items": {
        "additionalProperties": true,
        "type": "object"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "source melody: {pitch,start,duration,velocity} in beats",
     "title": "Melody"
    },
    "chords": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "existing progression as chord symbols, one per slot",
     "title": "Chords"
    },
    "form": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Form"
    },
    "counterpoint": {
     "anyOf": [
      {
       "enum": [
        "free",
        "imitation",
        "canon",
        "inversion",
        "augmentation",
        "diminution"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "None = what the style suggests",
     "title": "Counterpoint"
    },
    "variants": {
     "default": 3,
     "maximum": 6,
     "minimum": 1,
     "title": "Variants",
     "type": "integer"
    },
    "seed": {
     "default": 0,
     "title": "Seed",
     "type": "integer"
    },
    "timbres": {
     "additionalProperties": {
      "type": "string"
     },
     "description": "role -> instrument / timbre id",
     "title": "Timbres",
     "type": "object"
    },
    "assumptions": {
     "items": {
      "type": "string"
     },
     "title": "Assumptions",
     "type": "array"
    }
   },
   "title": "ScalerTask",
   "type": "object"
  }
 },
 "properties": {
  "source": {
   "default": "scaler",
   "title": "Source",
   "type": "string"
  },
  "second": {
   "default": false,
   "title": "Second",
   "type": "boolean"
  },
  "against": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Against"
  },
  "prompt": {
   "default": "",
   "title": "Prompt",
   "type": "string"
  },
  "task": {
   "anyOf": [
    {
     "$ref": "#/$defs/ScalerTask"
    },
    {
     "type": "null"
    }
   ],
   "default": null
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  }
 },
 "type": "object"
}
```

## `scaler_generate_variations`

Alternatives to existing harmony of the same length and scale: atmospheric, dark, experimental.

```json
{
 "$defs": {
  "ModulationSpec": {
   "additionalProperties": false,
   "properties": {
    "root": {
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "title": "Mode",
     "type": "string"
    },
    "bars": {
     "default": 16,
     "description": "length of the transition itself",
     "maximum": 64,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "at_bar": {
     "anyOf": [
      {
       "minimum": 1,
       "type": "integer"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "1-based first bar of the transition; None = spread evenly",
     "title": "At Bar"
    },
    "variant": {
     "anyOf": [
      {
       "enum": [
        "seamless",
        "dark_cinematic",
        "abyssal"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Variant"
    }
   },
   "required": [
    "root",
    "mode"
   ],
   "title": "ModulationSpec",
   "type": "object"
  },
  "ScalerTask": {
   "additionalProperties": false,
   "description": "What to compose. Every field has a musically sensible default; explicit values override genre advice.",
   "properties": {
    "prompt": {
     "default": "",
     "title": "Prompt",
     "type": "string"
    },
    "root": {
     "default": "D",
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "default": "phrygian",
     "title": "Mode",
     "type": "string"
    },
    "styles": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Styles",
     "type": "object"
    },
    "bars": {
     "default": 16,
     "maximum": 512,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "bpm": {
     "default": 60.0,
     "maximum": 300,
     "minimum": 20,
     "title": "Bpm",
     "type": "number"
    },
    "meter": {
     "default": 4,
     "maximum": 12,
     "minimum": 2,
     "title": "Meter",
     "type": "integer"
    },
    "voices": {
     "default": 4,
     "maximum": 8,
     "minimum": 2,
     "title": "Voices",
     "type": "integer"
    },
    "voice_leading": {
     "anyOf": [
      {
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Voice Leading"
    },
    "tracks": {
     "items": {
      "type": "string"
     },
     "title": "Tracks",
     "type": "array"
    },
    "dials": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Dials",
     "type": "object"
    },
    "bars_per_chord": {
     "anyOf": [
      {
       "exclusiveMinimum": 0,
       "maximum": 16,
       "type": "number"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Bars Per Chord"
    },
    "modulations": {
     "items": {
      "$ref": "#/$defs/ModulationSpec"
     },
     "title": "Modulations",
     "type": "array"
    },
    "melody": {
     "anyOf": [
      {
       "items": {
        "additionalProperties": true,
        "type": "object"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "source melody: {pitch,start,duration,velocity} in beats",
     "title": "Melody"
    },
    "chords": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "existing progression as chord symbols, one per slot",
     "title": "Chords"
    },
    "form": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Form"
    },
    "counterpoint": {
     "anyOf": [
      {
       "enum": [
        "free",
        "imitation",
        "canon",
        "inversion",
        "augmentation",
        "diminution"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "None = what the style suggests",
     "title": "Counterpoint"
    },
    "variants": {
     "default": 3,
     "maximum": 6,
     "minimum": 1,
     "title": "Variants",
     "type": "integer"
    },
    "seed": {
     "default": 0,
     "title": "Seed",
     "type": "integer"
    },
    "timbres": {
     "additionalProperties": {
      "type": "string"
     },
     "description": "role -> instrument / timbre id",
     "title": "Timbres",
     "type": "object"
    },
    "assumptions": {
     "items": {
      "type": "string"
     },
     "title": "Assumptions",
     "type": "array"
    }
   },
   "title": "ScalerTask",
   "type": "object"
  }
 },
 "properties": {
  "source": {
   "default": "scaler",
   "title": "Source",
   "type": "string"
  },
  "count": {
   "default": 3,
   "title": "Count",
   "type": "integer"
  },
  "prompt": {
   "default": "",
   "title": "Prompt",
   "type": "string"
  },
  "task": {
   "anyOf": [
    {
     "$ref": "#/$defs/ScalerTask"
    },
    {
     "type": "null"
    }
   ],
   "default": null
  }
 },
 "type": "object"
}
```

## `scaler_get_state`

Read Scaler now: chords of the Main Track and the notes of every track, through Scaler's own MIDI export. Stored as a version.

```json
{
 "properties": {
  "include_notes": {
   "default": false,
   "title": "Include Notes",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `scaler_harmonize_melody`

Harmonise a melody (notes, or a voice read from Scaler) in several variants; the mode is found from the melody unless given.

```json
{
 "$defs": {
  "ModulationSpec": {
   "additionalProperties": false,
   "properties": {
    "root": {
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "title": "Mode",
     "type": "string"
    },
    "bars": {
     "default": 16,
     "description": "length of the transition itself",
     "maximum": 64,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "at_bar": {
     "anyOf": [
      {
       "minimum": 1,
       "type": "integer"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "1-based first bar of the transition; None = spread evenly",
     "title": "At Bar"
    },
    "variant": {
     "anyOf": [
      {
       "enum": [
        "seamless",
        "dark_cinematic",
        "abyssal"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Variant"
    }
   },
   "required": [
    "root",
    "mode"
   ],
   "title": "ModulationSpec",
   "type": "object"
  },
  "ScalerTask": {
   "additionalProperties": false,
   "description": "What to compose. Every field has a musically sensible default; explicit values override genre advice.",
   "properties": {
    "prompt": {
     "default": "",
     "title": "Prompt",
     "type": "string"
    },
    "root": {
     "default": "D",
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "default": "phrygian",
     "title": "Mode",
     "type": "string"
    },
    "styles": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Styles",
     "type": "object"
    },
    "bars": {
     "default": 16,
     "maximum": 512,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "bpm": {
     "default": 60.0,
     "maximum": 300,
     "minimum": 20,
     "title": "Bpm",
     "type": "number"
    },
    "meter": {
     "default": 4,
     "maximum": 12,
     "minimum": 2,
     "title": "Meter",
     "type": "integer"
    },
    "voices": {
     "default": 4,
     "maximum": 8,
     "minimum": 2,
     "title": "Voices",
     "type": "integer"
    },
    "voice_leading": {
     "anyOf": [
      {
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Voice Leading"
    },
    "tracks": {
     "items": {
      "type": "string"
     },
     "title": "Tracks",
     "type": "array"
    },
    "dials": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Dials",
     "type": "object"
    },
    "bars_per_chord": {
     "anyOf": [
      {
       "exclusiveMinimum": 0,
       "maximum": 16,
       "type": "number"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Bars Per Chord"
    },
    "modulations": {
     "items": {
      "$ref": "#/$defs/ModulationSpec"
     },
     "title": "Modulations",
     "type": "array"
    },
    "melody": {
     "anyOf": [
      {
       "items": {
        "additionalProperties": true,
        "type": "object"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "source melody: {pitch,start,duration,velocity} in beats",
     "title": "Melody"
    },
    "chords": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "existing progression as chord symbols, one per slot",
     "title": "Chords"
    },
    "form": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Form"
    },
    "counterpoint": {
     "anyOf": [
      {
       "enum": [
        "free",
        "imitation",
        "canon",
        "inversion",
        "augmentation",
        "diminution"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "None = what the style suggests",
     "title": "Counterpoint"
    },
    "variants": {
     "default": 3,
     "maximum": 6,
     "minimum": 1,
     "title": "Variants",
     "type": "integer"
    },
    "seed": {
     "default": 0,
     "title": "Seed",
     "type": "integer"
    },
    "timbres": {
     "additionalProperties": {
      "type": "string"
     },
     "description": "role -> instrument / timbre id",
     "title": "Timbres",
     "type": "object"
    },
    "assumptions": {
     "items": {
      "type": "string"
     },
     "title": "Assumptions",
     "type": "array"
    }
   },
   "title": "ScalerTask",
   "type": "object"
  }
 },
 "properties": {
  "melody": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Melody"
  },
  "track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track"
  },
  "prompt": {
   "default": "",
   "title": "Prompt",
   "type": "string"
  },
  "task": {
   "anyOf": [
    {
     "$ref": "#/$defs/ScalerTask"
    },
    {
     "type": "null"
    }
   ],
   "default": null
  },
  "detect_mode": {
   "default": true,
   "title": "Detect Mode",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `scaler_import_harmony`

Prepare harmony for Scaler: per-section chord MIDI (and melody) exported as plain MIDI blocks.

```json
{
 "properties": {},
 "type": "object"
}
```

## `scaler_midi_channels`

MIDI output channels of Scaler's tracks: each Cubase instrument track listens to one. Without arguments only reads them. channels = {track: 1..16}; without confirm only the plan. Every channel is set through the menu of exactly that track and read again. The Main Track can feed an instrument directly, then every later change of its chords is heard at once.

```json
{
 "properties": {
  "channels": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "integer"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Channels"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `scaler_plan_modulation`

Plan a modulation in three readings: seamless, dark_cinematic, abyssal. Gives common and changed degrees, distance, motion of every voice, tension, strength of the new centre.

```json
{
 "properties": {
  "to_root": {
   "title": "To Root",
   "type": "string"
  },
  "to_mode": {
   "title": "To Mode",
   "type": "string"
  },
  "from_root": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "From Root"
  },
  "from_mode": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "From Mode"
  },
  "bars": {
   "default": 16,
   "title": "Bars",
   "type": "integer"
  },
  "voices": {
   "default": 4,
   "title": "Voices",
   "type": "integer"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "voice_leading": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Voice Leading"
  },
  "continue_from_scaler": {
   "default": false,
   "title": "Continue From Scaler",
   "type": "boolean"
  },
  "extra_kinds": {
   "anyOf": [
    {
     "items": {
      "enum": [
       "common_chord",
       "parallel_mode",
       "enharmonic",
       "neo_riemannian",
       "direct"
      ],
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Extra Kinds"
  }
 },
 "required": [
  "to_root",
  "to_mode"
 ],
 "type": "object"
}
```

## `scaler_preview_modulation`

One variant of a planned modulation in full: chords, voicings, MIDI file. Nothing is written to Scaler.

```json
{
 "properties": {
  "plan_id": {
   "title": "Plan Id",
   "type": "string"
  },
  "variant": {
   "default": "seamless",
   "title": "Variant",
   "type": "string"
  }
 },
 "required": [
  "plan_id"
 ],
 "type": "object"
}
```

## `scaler_readback`

Read Scaler again and compare with a version or a plan.

```json
{
 "properties": {
  "against_version": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Against Version"
  }
 },
 "type": "object"
}
```

## `scaler_reharmonize`

New harmony for a range of bars (or all); the other bars stay exactly as they are and the voices connect smoothly.

```json
{
 "$defs": {
  "ModulationSpec": {
   "additionalProperties": false,
   "properties": {
    "root": {
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "title": "Mode",
     "type": "string"
    },
    "bars": {
     "default": 16,
     "description": "length of the transition itself",
     "maximum": 64,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "at_bar": {
     "anyOf": [
      {
       "minimum": 1,
       "type": "integer"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "1-based first bar of the transition; None = spread evenly",
     "title": "At Bar"
    },
    "variant": {
     "anyOf": [
      {
       "enum": [
        "seamless",
        "dark_cinematic",
        "abyssal"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Variant"
    }
   },
   "required": [
    "root",
    "mode"
   ],
   "title": "ModulationSpec",
   "type": "object"
  },
  "ScalerTask": {
   "additionalProperties": false,
   "description": "What to compose. Every field has a musically sensible default; explicit values override genre advice.",
   "properties": {
    "prompt": {
     "default": "",
     "title": "Prompt",
     "type": "string"
    },
    "root": {
     "default": "D",
     "title": "Root",
     "type": "string"
    },
    "mode": {
     "default": "phrygian",
     "title": "Mode",
     "type": "string"
    },
    "styles": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Styles",
     "type": "object"
    },
    "bars": {
     "default": 16,
     "maximum": 512,
     "minimum": 1,
     "title": "Bars",
     "type": "integer"
    },
    "bpm": {
     "default": 60.0,
     "maximum": 300,
     "minimum": 20,
     "title": "Bpm",
     "type": "number"
    },
    "meter": {
     "default": 4,
     "maximum": 12,
     "minimum": 2,
     "title": "Meter",
     "type": "integer"
    },
    "voices": {
     "default": 4,
     "maximum": 8,
     "minimum": 2,
     "title": "Voices",
     "type": "integer"
    },
    "voice_leading": {
     "anyOf": [
      {
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Voice Leading"
    },
    "tracks": {
     "items": {
      "type": "string"
     },
     "title": "Tracks",
     "type": "array"
    },
    "dials": {
     "additionalProperties": {
      "type": "number"
     },
     "title": "Dials",
     "type": "object"
    },
    "bars_per_chord": {
     "anyOf": [
      {
       "exclusiveMinimum": 0,
       "maximum": 16,
       "type": "number"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Bars Per Chord"
    },
    "modulations": {
     "items": {
      "$ref": "#/$defs/ModulationSpec"
     },
     "title": "Modulations",
     "type": "array"
    },
    "melody": {
     "anyOf": [
      {
       "items": {
        "additionalProperties": true,
        "type": "object"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "source melody: {pitch,start,duration,velocity} in beats",
     "title": "Melody"
    },
    "chords": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "existing progression as chord symbols, one per slot",
     "title": "Chords"
    },
    "form": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "title": "Form"
    },
    "counterpoint": {
     "anyOf": [
      {
       "enum": [
        "free",
        "imitation",
        "canon",
        "inversion",
        "augmentation",
        "diminution"
       ],
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "None = what the style suggests",
     "title": "Counterpoint"
    },
    "variants": {
     "default": 3,
     "maximum": 6,
     "minimum": 1,
     "title": "Variants",
     "type": "integer"
    },
    "seed": {
     "default": 0,
     "title": "Seed",
     "type": "integer"
    },
    "timbres": {
     "additionalProperties": {
      "type": "string"
     },
     "description": "role -> instrument / timbre id",
     "title": "Timbres",
     "type": "object"
    },
    "assumptions": {
     "items": {
      "type": "string"
     },
     "title": "Assumptions",
     "type": "array"
    }
   },
   "title": "ScalerTask",
   "type": "object"
  }
 },
 "properties": {
  "from_bar": {
   "title": "From Bar",
   "type": "integer"
  },
  "to_bar": {
   "title": "To Bar",
   "type": "integer"
  },
  "source": {
   "default": "scaler",
   "title": "Source",
   "type": "string"
  },
  "technique": {
   "default": "chromatic_mediants",
   "enum": [
    "chromatic_mediants",
    "atmospheric_smooth",
    "dark_expressive",
    "experimental"
   ],
   "title": "Technique",
   "type": "string"
  },
  "prompt": {
   "default": "",
   "title": "Prompt",
   "type": "string"
  },
  "task": {
   "anyOf": [
    {
     "$ref": "#/$defs/ScalerTask"
    },
    {
     "type": "null"
    }
   ],
   "default": null
  }
 },
 "required": [
  "from_bar",
  "to_bar"
 ],
 "type": "object"
}
```

## `scaler_rollback`

Go back to an earlier version of Scaler's content and prove it by a new export. The current content is kept as a version too. session = an earlier session folder, after a restart of Nocturne.

```json
{
 "properties": {
  "version": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Version"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  },
  "session": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Session"
  }
 },
 "type": "object"
}
```

## `scaler_route_midi`

MIDI ports for writing exact voices into Scaler and what has to be set in Cubase or in the standalone. Changes nothing.

```json
{
 "properties": {
  "port": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Port"
  }
 },
 "type": "object"
}
```

## `scaler_set_sounds`

Sounds, volume and stereo position of Scaler's tracks. Without arguments: what is set now and which internal sounds exist. sounds = {track: internal sound}, volumes_db = {track: -96..12}, pans = {track: -100..100}. Without confirm only the plan. Notes are not touched; sounds are not part of a version, so 'before' in the answer is the way back.

```json
{
 "properties": {
  "sounds": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "string"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Sounds"
  },
  "volumes_db": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "number"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Volumes Db"
  },
  "pans": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "number"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Pans"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  },
  "check_sound": {
   "default": true,
   "title": "Check Sound",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `scaler_status`

Connection, open Scaler instances, known versions and plans.

```json
{
 "properties": {},
 "type": "object"
}
```

## `scaler_suggest_chords`

Suggest what may follow the given chords (or the current Main Track), with reasons.

```json
{
 "properties": {
  "chords": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Chords"
  },
  "root": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Root"
  },
  "mode": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Mode"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "count": {
   "default": 5,
   "title": "Count",
   "type": "integer"
  }
 },
 "type": "object"
}
```

## `scaler_verify`

Read Scaler and check it against a plan note by note; also quality scores of what is really there.

```json
{
 "properties": {
  "plan_id": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Plan Id"
  },
  "prompt": {
   "default": "",
   "title": "Prompt",
   "type": "string"
  }
 },
 "type": "object"
}
```

## `scaler_voice_leading`

Re-voice existing chords for 2-8 singing voices (classical, minimal_movement, dark_choir, open_cinematic, medieval, dungeon_synth, berlin_school, ambient_drone, gothic, extreme_metal_orchestration). compare_with_scaler=true also runs Scaler's own Auto Voice Leading on a verified backup, reads it and restores the original (in a DAW only when the chords can be written back exactly).

```json
{
 "properties": {
  "source": {
   "default": "scaler",
   "title": "Source",
   "type": "string"
  },
  "mode": {
   "default": "minimal_movement",
   "title": "Mode",
   "type": "string"
  },
  "voices": {
   "default": 4,
   "title": "Voices",
   "type": "integer"
  },
  "independence": {
   "default": 0.0,
   "title": "Independence",
   "type": "number"
  },
  "compare_with_scaler": {
   "default": false,
   "title": "Compare With Scaler",
   "type": "boolean"
  },
  "confirm": {
   "default": false,
   "title": "Confirm",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `sequence_fade_out`

Write an ending in which a sequence gets faster and quieter at constant tempo: steps from 1/4 over triplets to 1/32, falling velocities, the last bar with its lower tones only, and the points of the volume curve. chords = [{bar, bars, chord}] of the ending, whole bars of 4/4; slowest and fastest = steps per bar (4, 6, 8, 12, 16, 24, 32). The answer holds the notes and, as pattern_chords, the chords cut where the speed changes: pass both to cubase_pattern_plan. PLAN_ONLY.

```json
{
 "properties": {
  "chords": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Chords",
   "type": "array"
  },
  "low": {
   "default": 48,
   "title": "Low",
   "type": "integer"
  },
  "slowest": {
   "default": 4,
   "title": "Slowest",
   "type": "integer"
  },
  "fastest": {
   "default": 32,
   "title": "Fastest",
   "type": "integer"
  },
  "loud": {
   "default": 72,
   "title": "Loud",
   "type": "integer"
  },
  "soft": {
   "default": 44,
   "title": "Soft",
   "type": "integer"
  },
  "fade_db": {
   "default": 42,
   "title": "Fade Db",
   "type": "number"
  }
 },
 "required": [
  "chords"
 ],
 "type": "object"
}
```

## `sequence_generate`

Step sequencer (probability, ratchets, octave jumps, accents, direction, gradual mutation).

```json
{
 "properties": {
  "root": {
   "title": "Root",
   "type": "string"
  },
  "mode": {
   "title": "Mode",
   "type": "string"
  },
  "bars": {
   "default": 4,
   "title": "Bars",
   "type": "integer"
  },
  "steps": {
   "default": 16,
   "title": "Steps",
   "type": "integer"
  },
  "rate": {
   "default": 0.25,
   "title": "Rate",
   "type": "number"
  },
  "seed": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Seed"
  },
  "pattern": {
   "anyOf": [
    {
     "items": {
      "anyOf": [
       {
        "type": "integer"
       },
       {
        "type": "null"
       }
      ]
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Pattern"
  },
  "probability": {
   "default": 1.0,
   "title": "Probability",
   "type": "number"
  },
  "gate": {
   "default": 0.7,
   "title": "Gate",
   "type": "number"
  },
  "mutation": {
   "default": 0.0,
   "title": "Mutation",
   "type": "number"
  },
  "ratchet_prob": {
   "default": 0.0,
   "title": "Ratchet Prob",
   "type": "number"
  },
  "octave_jump_prob": {
   "default": 0.0,
   "title": "Octave Jump Prob",
   "type": "number"
  },
  "direction": {
   "default": "forward",
   "title": "Direction",
   "type": "string"
  },
  "accents": {
   "anyOf": [
    {
     "items": {
      "type": "integer"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Accents"
  },
  "octave_base": {
   "default": 48,
   "title": "Octave Base",
   "type": "integer"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  }
 },
 "required": [
  "root",
  "mode"
 ],
 "type": "object"
}
```

## `sequence_polymetric`

Polymetric sequence layers (different step counts phasing).

```json
{
 "properties": {
  "root": {
   "title": "Root",
   "type": "string"
  },
  "mode": {
   "title": "Mode",
   "type": "string"
  },
  "layers": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Layers",
   "type": "array"
  },
  "bars": {
   "default": 8,
   "title": "Bars",
   "type": "integer"
  },
  "seed": {
   "default": 0,
   "title": "Seed",
   "type": "integer"
  }
 },
 "required": [
  "root",
  "mode",
  "layers"
 ],
 "type": "object"
}
```

## `sound_check_attacks`

How hard are the notes struck? On the exported audio of ONE track: by how many dB the sound falls before each note, how fast it rises after it, whether the line is legato. Tells apart a short attack of the instrument from a voice that starts anew with every note. The notes: plan_id of mpe_melody, notes (beats, 0 = bar 1) or a track of the project. from_bar = the bar where the export begins. Reads files only.

```json
{
 "properties": {
  "audio_path": {
   "title": "Audio Path",
   "type": "string"
  },
  "plan_id": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Plan Id"
  },
  "notes": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Notes"
  },
  "track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track"
  },
  "from_bar": {
   "default": 1,
   "title": "From Bar",
   "type": "integer"
  },
  "bpm": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Bpm"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  }
 },
 "required": [
  "audio_path"
 ],
 "type": "object"
}
```

## `sound_check_entries`

Do the entries of a voice cut in or grow in? On the exported audio of ONE track: by how many dB every entry rises within 0.1 s and when it is heard. With other_audio_path (the voice it alternates with) also the hole where the voices change. Entries: plan_id of melody_dialogue with voice, or starts in beats (0 = bar 1). from_bar = the bar where the export begins; constant tempo. Reads files only.

```json
{
 "properties": {
  "audio_path": {
   "title": "Audio Path",
   "type": "string"
  },
  "plan_id": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Plan Id"
  },
  "voice": {
   "default": "answer",
   "enum": [
    "question",
    "answer"
   ],
   "title": "Voice",
   "type": "string"
  },
  "starts": {
   "anyOf": [
    {
     "items": {
      "type": "number"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Starts"
  },
  "other_audio_path": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Other Audio Path"
  },
  "from_bar": {
   "default": 1,
   "title": "From Bar",
   "type": "integer"
  },
  "bpm": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Bpm"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  }
 },
 "required": [
  "audio_path"
 ],
 "type": "object"
}
```

## `sound_check_phrase_ends`

Are the ends of phrases torn off? On the exported audio of ONE track: by how many dB the sound falls within 0.35 s after every last note before a rest. The notes: notes (beats, 0 = bar 1), midi_path (a MIDI export of Cubase, track = its name there) or a track of the project. rest = shortest rest in beats that counts; from_bar = the bar where the export begins; tempo = [{bar, bpm}] when it changes. Reads files only.

```json
{
 "properties": {
  "audio_path": {
   "title": "Audio Path",
   "type": "string"
  },
  "notes": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Notes"
  },
  "midi_path": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Midi Path"
  },
  "track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track"
  },
  "rest": {
   "default": 1.0,
   "title": "Rest",
   "type": "number"
  },
  "from_bar": {
   "default": 1,
   "title": "From Bar",
   "type": "integer"
  },
  "bpm": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Bpm"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "tempo": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tempo"
  }
 },
 "required": [
  "audio_path"
 ],
 "type": "object"
}
```

## `sound_check_resonance`

Does an instrument ring on a fixed frequency whatever note it plays? Compares the partials of many notes on the exported audio of ONE track, leaving out those that other sounding notes share. Finds filter resonance, comb filters and humps beside an EQ cut. The notes as in sound_check_attacks; at least four of .75 s and more, on different pitches. Reads files only.

```json
{
 "properties": {
  "audio_path": {
   "title": "Audio Path",
   "type": "string"
  },
  "plan_id": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Plan Id"
  },
  "notes": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Notes"
  },
  "track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track"
  },
  "from_bar": {
   "default": 1,
   "title": "From Bar",
   "type": "integer"
  },
  "bpm": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Bpm"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  }
 },
 "required": [
  "audio_path"
 ],
 "type": "object"
}
```

## `sound_design_create_plan`

Create a timbre plan (spec with measurable targets) for a role and timbre type.

```json
{
 "properties": {
  "role": {
   "title": "Role",
   "type": "string"
  },
  "kind": {
   "title": "Kind",
   "type": "string"
  },
  "description": {
   "default": "",
   "title": "Description",
   "type": "string"
  },
  "mode": {
   "default": "PRESET_FIRST",
   "enum": [
    "PRESET_FIRST",
    "CUSTOM_SYNTHESIS"
   ],
   "title": "Mode",
   "type": "string"
  },
  "overrides": {
   "anyOf": [
    {
     "additionalProperties": true,
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Overrides"
  }
 },
 "required": [
  "role",
  "kind"
 ],
 "type": "object"
}
```

## `sound_design_evaluate`

Compare measured sounds with the wanted kind of timbre and rank them. results = names returned by sound_test_measure or ezdrummer_probe (default: the chosen sound of the role). With track and slot of the plug-in in Cubase also the next small parameter changes for plugin_set_parameters; after them export and measure again and keep them only if the score rises.

```json
{
 "properties": {
  "kind": {
   "title": "Kind",
   "type": "string"
  },
  "role": {
   "default": "pad",
   "title": "Role",
   "type": "string"
  },
  "results": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Results"
  },
  "track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track"
  },
  "slot": {
   "default": 0,
   "title": "Slot",
   "type": "integer"
  }
 },
 "required": [
  "kind"
 ],
 "type": "object"
}
```

## `sound_profile_add_piece`

Measure a finished piece and keep it in a sound profile. mix_path = the final WAV; stems_folder + roles = {role: [track names]} (pad, drone, bass, sequence, lead, drums, choir, brass...) add what every role does, its level against all roles together: so name every track that is heard, a group or its inner tracks but not both. facts = {tempo: number or [numbers], keys: [..], form, style_blend: {style: weight}, notes}. The same title again needs replace=true. Stores numbers only, no audio. 1-2 minutes with stems.

```json
{
 "properties": {
  "profile": {
   "title": "Profile",
   "type": "string"
  },
  "subprofile": {
   "title": "Subprofile",
   "type": "string"
  },
  "title": {
   "title": "Title",
   "type": "string"
  },
  "mix_path": {
   "title": "Mix Path",
   "type": "string"
  },
  "stems_folder": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Stems Folder"
  },
  "roles": {
   "anyOf": [
    {
     "additionalProperties": {
      "items": {
       "type": "string"
      },
      "type": "array"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Roles"
  },
  "facts": {
   "anyOf": [
    {
     "additionalProperties": true,
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Facts"
  },
  "replace": {
   "default": false,
   "title": "Replace",
   "type": "boolean"
  }
 },
 "required": [
  "profile",
  "subprofile",
  "title",
  "mix_path"
 ],
 "type": "object"
}
```

## `sound_profile_compare`

Does a mix sound like the album? Compares a WAV with a sound profile: loudness, dynamics, tone in seven regions, width; what lies outside the range of the finished pieces and the smallest step back. stems_folder + roles as in sound_profile_add_piece also compare the level of the roles. Nothing is stored.

```json
{
 "properties": {
  "profile": {
   "title": "Profile",
   "type": "string"
  },
  "mix_path": {
   "title": "Mix Path",
   "type": "string"
  },
  "subprofile": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Subprofile"
  },
  "stems_folder": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Stems Folder"
  },
  "roles": {
   "anyOf": [
    {
     "additionalProperties": {
      "items": {
       "type": "string"
      },
      "type": "array"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Roles"
  }
 },
 "required": [
  "profile",
  "mix_path"
 ],
 "type": "object"
}
```

## `sound_profile_get`

START A NEW PIECE OR ALBUM IN A KNOWN SOUND. What the finished pieces of a sound profile have in common: loudness, dynamics, tone, width, course, level and colour of every role, tempo, keys used so far, style blend for the composing operations, and the rules of the user (wanted, avoid, harmony, form, instruments, mix). Without subprofile over all albums of the profile. full=true adds every single piece.

```json
{
 "properties": {
  "profile": {
   "title": "Profile",
   "type": "string"
  },
  "subprofile": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Subprofile"
  },
  "full": {
   "default": false,
   "title": "Full",
   "type": "boolean"
  }
 },
 "required": [
  "profile"
 ],
 "type": "object"
}
```

## `sound_profile_guide`

Write down the rules of a sound profile in the words of the user: guide = {wanted | avoid | harmony | form | instruments | mix: [sentences]}, about = one line. Adds to what is there; replace=true exchanges the named lists.

```json
{
 "properties": {
  "profile": {
   "title": "Profile",
   "type": "string"
  },
  "subprofile": {
   "title": "Subprofile",
   "type": "string"
  },
  "guide": {
   "anyOf": [
    {
     "additionalProperties": {
      "items": {
       "type": "string"
      },
      "type": "array"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Guide"
  },
  "about": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "About"
  },
  "replace": {
   "default": false,
   "title": "Replace",
   "type": "boolean"
  }
 },
 "required": [
  "profile",
  "subprofile"
 ],
 "type": "object"
}
```

## `sound_profile_list`

The stored sound profiles: profile (artist, series), sub-profiles (albums), the pieces in each. A profile keeps how the finished pieces of the user sound, for the next ones.

```json
{
 "properties": {},
 "type": "object"
}
```

## `sound_test_measure`

Measure the exported audio of a sound_test_midi test: attack, release, brightness, register, response to velocity, rules for composing. choose=true makes it the sound of the role in the current project (palette); choose=false keeps it as a candidate for sound_design_evaluate. cubase_track (and slot): also remember the plug-in settings, so that palette_status can notice changes. plugin and preset (their exact names), or the id from preset_search: keep the measurement in the preset catalogue for all projects.

```json
{
 "properties": {
  "plan_id": {
   "title": "Plan Id",
   "type": "string"
  },
  "audio_path": {
   "title": "Audio Path",
   "type": "string"
  },
  "choose": {
   "default": true,
   "title": "Choose",
   "type": "boolean"
  },
  "cubase_track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Cubase Track"
  },
  "slot": {
   "default": 0,
   "title": "Slot",
   "type": "integer"
  },
  "plugin": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Plugin"
  },
  "preset": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Preset"
  },
  "preset_id": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Preset Id"
  }
 },
 "required": [
  "plan_id",
  "audio_path"
 ],
 "type": "object"
}
```

## `sound_test_midi`

Make a MIDI test for an instrument in Cubase (single notes in three registers and three strengths, short and repeated notes, chord, phrase). The user puts it on the track and exports the audio; sound_test_measure then measures it. bpm = tempo of the open Cubase project (default: current project). For drums: ezdrummer_midi.

```json
{
 "properties": {
  "role": {
   "title": "Role",
   "type": "string"
  },
  "low": {
   "default": 36,
   "title": "Low",
   "type": "integer"
  },
  "high": {
   "default": 84,
   "title": "High",
   "type": "integer"
  },
  "gap_s": {
   "default": 6,
   "title": "Gap S",
   "type": "number"
  },
  "bpm": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Bpm"
  }
 },
 "required": [
  "role"
 ],
 "type": "object"
}
```

## `tempo_in_steps`

Plan a tempo that rises in STEPS that follow the arrangement: faster, about hold_s seconds on that tempo, faster again. bars = [bar] where sections, phrases or instruments begin and the tempo may change, the last one = the bar behind the end; the first rise is reached at the first of them. Takes those bars whose distance fits hold_s best, equal ratios between the steps; every rise happens in the ramp_bars before its bar (0 = at once). after_bpm = tempo behind the end. Returns stages with seconds and the points for cubase_tempo_track. PLAN_ONLY.

```json
{
 "properties": {
  "bars": {
   "items": {
    "type": "integer"
   },
   "title": "Bars",
   "type": "array"
  },
  "start_bpm": {
   "title": "Start Bpm",
   "type": "number"
  },
  "end_bpm": {
   "title": "End Bpm",
   "type": "number"
  },
  "hold_s": {
   "default": 30,
   "title": "Hold S",
   "type": "number"
  },
  "ramp_bars": {
   "default": 1,
   "title": "Ramp Bars",
   "type": "integer"
  },
  "after_bpm": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "After Bpm"
  }
 },
 "required": [
  "bars",
  "start_bpm",
  "end_bpm"
 ],
 "type": "object"
}
```

## `transition_analyze`

Analyse two adjacent sections (keys, common tones, density, entering/leaving instruments).

```json
{
 "properties": {
  "from_block": {
   "title": "From Block",
   "type": "string"
  },
  "to_block": {
   "title": "To Block",
   "type": "string"
  }
 },
 "required": [
  "from_block",
  "to_block"
 ],
 "type": "object"
}
```

## `transition_generate`

Realise a transition option in the IR (clips/automation). Bring it into Cubase with cubase_live_apply or cubase_export_changes to hear it.

```json
{
 "properties": {
  "from_block": {
   "title": "From Block",
   "type": "string"
  },
  "to_block": {
   "title": "To Block",
   "type": "string"
  },
  "kind": {
   "title": "Kind",
   "type": "string"
  },
  "bars": {
   "default": 2,
   "title": "Bars",
   "type": "integer"
  }
 },
 "required": [
  "from_block",
  "to_block",
  "kind"
 ],
 "type": "object"
}
```

## `transition_generate_automation`

Transition automation only (filter sweep / reverb tail / volume cross-fade).

```json
{
 "properties": {
  "from_block": {
   "title": "From Block",
   "type": "string"
  },
  "to_block": {
   "title": "To Block",
   "type": "string"
  },
  "kind": {
   "default": "filter_sweep",
   "enum": [
    "filter_sweep",
    "reverb_tail",
    "timbral_morph"
   ],
   "title": "Kind",
   "type": "string"
  },
  "bars": {
   "default": 2,
   "title": "Bars",
   "type": "integer"
  }
 },
 "required": [
  "from_block",
  "to_block"
 ],
 "type": "object"
}
```

## `transition_generate_modulation`

Transition by modulation between the sections' scales (pivot / common tone / modal / chromatic / mediant).

```json
{
 "properties": {
  "from_block": {
   "title": "From Block",
   "type": "string"
  },
  "to_block": {
   "title": "To Block",
   "type": "string"
  },
  "strategy": {
   "default": "pivot_chord",
   "title": "Strategy",
   "type": "string"
  },
  "bars": {
   "default": 2,
   "title": "Bars",
   "type": "integer"
  }
 },
 "required": [
  "from_block",
  "to_block"
 ],
 "type": "object"
}
```

## `transition_suggest`

Several transition options with logic, duration, contrast, harmony changes, parts, automation and emotional effect.

```json
{
 "properties": {
  "from_block": {
   "title": "From Block",
   "type": "string"
  },
  "to_block": {
   "title": "To Block",
   "type": "string"
  }
 },
 "required": [
  "from_block",
  "to_block"
 ],
 "type": "object"
}
```

## `verify_audio`

Verify an audio file: exists, readable, not silent, duration, peak/true peak, clipping.

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  },
  "min_duration_s": {
   "default": 0.5,
   "title": "Min Duration S",
   "type": "number"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `verify_export`

Verify an export folder (alias of cubase_verify_export).

```json
{
 "properties": {
  "export_root": {
   "title": "Export Root",
   "type": "string"
  }
 },
 "required": [
  "export_root"
 ],
 "type": "object"
}
```

## `verify_midi`

Compare all notes of the current project with the project OPEN in Cubase (Cubase writes its own MIDI file, nothing is changed). Muted tracks are not readable.

```json
{
 "properties": {
  "project_path": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Project Path"
  }
 },
 "type": "object"
}
```

## `verify_tracks_audible`

Which tracks are silent in an export from Cubase, and which tracks of the project are missing in it. folder = one export with 'Multiple'.

```json
{
 "properties": {
  "folder": {
   "title": "Folder",
   "type": "string"
  }
 },
 "required": [
  "folder"
 ],
 "type": "object"
}
```

## `workflow_compose_from_harmony`

Chord progression -> melody -> counterpoint -> arrangement.

```json
{
 "properties": {
  "chords": {
   "items": {
    "type": "string"
   },
   "title": "Chords",
   "type": "array"
  },
  "root": {
   "title": "Root",
   "type": "string"
  },
  "mode": {
   "title": "Mode",
   "type": "string"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "beats_per_chord": {
   "default": 4,
   "title": "Beats Per Chord",
   "type": "number"
  },
  "title": {
   "default": "From harmony",
   "title": "Title",
   "type": "string"
  },
  "seed": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Seed"
  }
 },
 "required": [
  "chords",
  "root",
  "mode"
 ],
 "type": "object"
}
```

## `workflow_compose_from_melody`

Melody -> modes -> harmonisations -> counterpoint -> bass -> arrangement.

```json
{
 "properties": {
  "notes": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Notes",
   "type": "array"
  },
  "title": {
   "default": "From melody",
   "title": "Title",
   "type": "string"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "bars_per_section": {
   "default": 8,
   "title": "Bars Per Section",
   "type": "integer"
  },
  "seed": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Seed"
  }
 },
 "required": [
  "notes"
 ],
 "type": "object"
}
```

## `workflow_compose_from_reference`

Reference (local file) -> style profile -> composition plan -> composition.

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  },
  "title": {
   "default": "From reference",
   "title": "Title",
   "type": "string"
  },
  "bars": {
   "default": 64,
   "title": "Bars",
   "type": "integer"
  },
  "seed": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Seed"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `workflow_create_complete_composition`

Composition written for measured sounds: refuses until every role of the style has one (sound_test_*, ezdrummer_*) and pairs that fill the same range were listened to (reviewed_pairs). For a sketch without measurements use composition_generate.

```json
{
 "properties": {
  "title": {
   "title": "Title",
   "type": "string"
  },
  "style": {
   "title": "Style",
   "type": "string"
  },
  "root": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Root"
  },
  "mode": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Mode"
  },
  "bars": {
   "default": 64,
   "title": "Bars",
   "type": "integer"
  },
  "tempo": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tempo"
  },
  "sections": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Sections"
  },
  "seed": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Seed"
  },
  "roles": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Roles"
  },
  "reviewed_pairs": {
   "anyOf": [
    {
     "items": {
      "items": {
       "type": "string"
      },
      "type": "array"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Reviewed Pairs"
  }
 },
 "required": [
  "title",
  "style"
 ],
 "type": "object"
}
```

## `workflow_create_full_arrangement`

Full arrangement from a style and a section plan, then its analysis.

```json
{
 "properties": {
  "style": {
   "title": "Style",
   "type": "string"
  },
  "root": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Root"
  },
  "mode": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Mode"
  },
  "bars": {
   "default": 64,
   "title": "Bars",
   "type": "integer"
  },
  "title": {
   "default": "Arrangement",
   "title": "Title",
   "type": "string"
  },
  "seed": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Seed"
  }
 },
 "required": [
  "style"
 ],
 "type": "object"
}
```

## `workflow_create_transition`

Create a transition between two blocks: analyse -> options -> realise chosen option.

```json
{
 "properties": {
  "from_block": {
   "title": "From Block",
   "type": "string"
  },
  "to_block": {
   "title": "To Block",
   "type": "string"
  },
  "option_index": {
   "default": 0,
   "title": "Option Index",
   "type": "integer"
  }
 },
 "required": [
  "from_block",
  "to_block"
 ],
 "type": "object"
}
```

## `workflow_export_to_cubase`

Package for a new Cubase project: export, verification, import assistant.

```json
{
 "properties": {
  "mode": {
   "default": "EDITABLE_PRODUCTION",
   "title": "Mode",
   "type": "string"
  }
 },
 "type": "object"
}
```

## `workflow_generate_timbre_aware_counterpoint`

Timbre-aware counterpoint for a block using measured profiles.

```json
{
 "properties": {
  "block": {
   "title": "Block",
   "type": "string"
  },
  "role": {
   "default": "atmospheric_slow",
   "title": "Role",
   "type": "string"
  }
 },
 "required": [
  "block"
 ],
 "type": "object"
}
```

## `workflow_mix_project`

MIX THE PIECE. Call it when the user says «микшируем», «сводим», «сведи», «сведение», 'mix it' or 'mixdown'. The whole pass on an export of all tracks from Cubase, in five steps: phase conflicts, frequency conflicts, resonances, analogue saturation, dynamics. Returns the findings, a treatment for every track in the order of its chain, and `process`: the steps to follow in Cubase. Without folder only the process. before = the export from before the treatment: proves what changed and warns of lost level, flattened peaks, new clipping. inside = tracks that already sound inside an exported group. roles = {track: lead | counter | pad | drone | bass | rhythm...} gives fader moves too. sound_profile = 'profile/sub-profile' also compares the mix with the finished pieces of an album. Reads files only, 1-3 minutes per export of a long song.

```json
{
 "properties": {
  "folder": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Folder"
  },
  "before": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Before"
  },
  "from_bar": {
   "default": 1,
   "title": "From Bar",
   "type": "integer"
  },
  "sections": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Sections"
  },
  "bpm": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Bpm"
  },
  "meter": {
   "default": 4,
   "title": "Meter",
   "type": "integer"
  },
  "tempo": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Tempo"
  },
  "inside": {
   "anyOf": [
    {
     "items": {
      "type": "string"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Inside"
  },
  "roles": {
   "anyOf": [
    {
     "additionalProperties": {
      "type": "string"
     },
     "type": "object"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Roles"
  },
  "style": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Style"
  },
  "sound_profile": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Sound Profile"
  }
 },
 "type": "object"
}
```

## `workflow_record_and_harmonize`

Quantize a melody, map it to a mode if wanted, analyse and harmonise it. track = a track of the current project, for example one the user played into Cubase and cubase_live_open read; or notes.

```json
{
 "properties": {
  "notes": {
   "anyOf": [
    {
     "items": {
      "additionalProperties": true,
      "type": "object"
     },
     "type": "array"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Notes"
  },
  "track": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track"
  },
  "grid": {
   "default": "1/8",
   "title": "Grid",
   "type": "string"
  },
  "strength": {
   "default": 0.8,
   "title": "Strength",
   "type": "number"
  },
  "map_mode": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Map Mode"
  },
  "root": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Root"
  },
  "mode": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Mode"
  },
  "style": {
   "default": "dungeon_synth",
   "title": "Style",
   "type": "string"
  }
 },
 "type": "object"
}
```

## `workflow_refine_composition`

Refinement pass: validate, suggest improvements, regenerate weakest block with a new seed (user parts kept).

```json
{
 "properties": {
  "seed": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Seed"
  }
 },
 "type": "object"
}
```
