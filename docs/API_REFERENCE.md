# API_REFERENCE — JSON Schemas of all RMIM operations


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
   "default": "RMIM Arrangement",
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
   "default": 1,
   "title": "Seed",
   "type": "integer"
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
   "default": 3,
   "title": "Seed",
   "type": "integer"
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

## `arranger_edit_reaper`

Edit parts with all their content in REAPER: edit=duplicate|move|delete|reorder; part='C' or 'C Theme'; to=part or 'end'; order=['A','C','B','D'] for reorder. Constant tempo only; items re-coloured by part afterwards.

```json
{
 "properties": {
  "edit": {
   "title": "Edit",
   "type": "string"
  },
  "part": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Part"
  },
  "to": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "To"
  },
  "order": {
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
   "title": "Order"
  },
  "recolor": {
   "default": true,
   "title": "Recolor",
   "type": "boolean"
  }
 },
 "required": [
  "edit"
 ],
 "type": "object"
}
```

## `arranger_list_reaper`

List the arranger parts (regions) and the chain in the current REAPER project.

```json
{
 "properties": {},
 "type": "object"
}
```

## `arranger_set_chain_reaper`

Set Arranger Chain 1 (play order with repeats): chain=[{part:1,count:1},{id:<region>,count:2}]; rewrites the SWS Region Playlist when the project is saved.

```json
{
 "properties": {
  "chain": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Chain",
   "type": "array"
  },
  "write_sws": {
   "default": true,
   "title": "Write Sws",
   "type": "boolean"
  }
 },
 "required": [
  "chain"
 ],
 "type": "object"
}
```

## `arranger_setup_in_reaper`

Create the REAPER Arranger analog: coloured part regions (A Intro, B ...), Arranger Chain 1 as an SWS Region Playlist (verified by save/reload), and colours for tracks, items (by part) and mixer strips.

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
  "chain": {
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
   "title": "Chain"
  },
  "colorize": {
   "default": true,
   "title": "Colorize",
   "type": "boolean"
  },
  "sws_playlist": {
   "default": true,
   "title": "Sws Playlist",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `arranger_write_sws_playlist`

Write Arranger Chain 1 into the SWS Region Playlist of the saved RMIM project and verify it by save/reload.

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

## `audio_render`

Render tracks (stems of selected tracks, or master) to WAV 32-bit float; render settings and selection are restored.

```json
{
 "properties": {
  "track_guids": {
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
   "title": "Track Guids"
  },
  "start_beat": {
   "default": 0.0,
   "title": "Start Beat",
   "type": "number"
  },
  "end_beat": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "End Beat"
  },
  "tail_s": {
   "default": 2.0,
   "title": "Tail S",
   "type": "number"
  },
  "master": {
   "default": false,
   "title": "Master",
   "type": "boolean"
  },
  "label": {
   "default": "render",
   "title": "Label",
   "type": "string"
  },
  "sample_rate": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Sample Rate"
  }
 },
 "type": "object"
}
```

## `automation_analyze`

Read real envelopes of a REAPER track.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  }
 },
 "required": [
  "track_guid"
 ],
 "type": "object"
}
```

## `automation_apply`

Write a lane to REAPER (volume/pan/bound plugin param) and verify the real envelope points.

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
  }
 },
 "required": [
  "track",
  "lane_id"
 ],
 "type": "object"
}
```

## `automation_bind`

Bind a semantic lane (e.g. filter_cutoff) to a real plugin parameter found by scan (never invented).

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
  "fx_guid": {
   "title": "Fx Guid",
   "type": "string"
  }
 },
 "required": [
  "track",
  "lane_id",
  "fx_guid"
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

## `automation_verify`

Verify IR lanes against REAPER envelopes for a track.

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
   "default": 2,
   "title": "Seed",
   "type": "integer"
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
  }
 },
 "required": [
  "block"
 ],
 "type": "object"
}
```

## `composition_generate`

Compose a complete multi-section piece (harmony, melody, counterpoint, bass, rhythm, transitions, modulations, automation) into the IR.

```json
{
 "properties": {
  "title": {
   "default": "RMIM Piece",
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
   "default": 1,
   "title": "Seed",
   "type": "integer"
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
   "default": 10,
   "title": "Seed",
   "type": "integer"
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

## `cubase_compare_projects`

Compare a MIDI file exported back from Cubase with the RMIM project (note-exact per track name).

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

Hand the refined project back to Cubase: a MIDI file with only the changed and new tracks (named 'Lead (RMIM 1)', no tempo or markers), to be imported into the open project next to the originals, plus step-by-step instructions. Nothing in Cubase is overwritten.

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

Export the project for Cubase 16 Pro (default EDITABLE_PRODUCTION) and verify the package (EXPORT_VERIFIED).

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

Render and export stems (dry/wet/group/FX) — pass rendered files, or let RMIM render per track first.

```json
{
 "properties": {
  "render": {
   "default": true,
   "title": "Render",
   "type": "boolean"
  },
  "kinds": {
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
   "title": "Kinds"
  }
 },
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

Work on the project that is OPEN in Cubase, no manual export: reads its notes, controllers, tempo and markers. project_path is the .cpr file (tells the folder; the file itself is not touched). The first call makes an RMIM project, later calls take over what was edited in Cubase. Then edit with midi_read_track / midi_write_track or generators and write back with cubase_live_apply. Muted tracks are not readable.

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
    "rmim"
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

Open a Cubase project for refinement: reads a MIDI file or DAWproject exported from Cubase (.cpr cannot be read), makes an RMIM project of it (tracks, tempo, sections from markers, detected scales and chords) and remembers the original. Sections can be given: [{name, bar, bars}]. Then edit with midi_read_track / midi_write_track or any generator, and return the result with cubase_export_changes.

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

What the Cubase export can and cannot transfer (formats, verified status).

```json
{
 "properties": {},
 "type": "object"
}
```

## `cubase_update_project`

Take over edits made in Cubase: reads a new export (.mid or .dawproject) of the current project and merges it track by track. A track changed on both sides is a conflict: on_conflict=report keeps RMIM's version and lists it, cubase takes Cubase's, rmim keeps RMIM's.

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
    "rmim"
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

Create an editable SMF test or groove. Default GM numbers are unverified audition candidates. No DAW changes.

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
  }
 },
 "type": "object"
}
```

## `ezdrummer_probe`

Profile a confirmed EZdrummer 3 kit via isolated hits on an empty REAPER track. Bind rhythm to the measured palette.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "fx_guid": {
   "title": "Fx Guid",
   "type": "string"
  },
  "kit": {
   "title": "Kit",
   "type": "string"
  },
  "notes": {
   "additionalProperties": true,
   "title": "Notes",
   "type": "object"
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
 "required": [
  "track_guid",
  "fx_guid",
  "kit",
  "notes",
  "source"
 ],
 "type": "object"
}
```

## `ezdrummer_scan`

Find EZdrummer VST3 instruments via live REAPER inventory. Never auto-load or assume a kit.

```json
{
 "properties": {},
 "type": "object"
}
```

## `gie_analyze_wav`

Measure PCM WAV within workspace/gie.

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

Integrated GIE capabilities and mapping templates. No hardware detection.

```json
{
 "properties": {},
 "type": "object"
}
```

## `gie_generate`

Generate GIE MIDI, articulation CSV and Cubase expression guides. Paths under workspace/gie. Preview by default.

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

## `gie_studio_maps`

Return observed Hydra and Odin II Swift and B keyswitch diagnostic maps. Audio validation is pending.

```json
{
 "properties": {},
 "type": "object"
}
```

## `gie_verify_package`

Verify GIE output hashes, not DAW playback.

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

Generate chord progressions (several variants) for a mode/style/length.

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
   "default": 0,
   "title": "Seed",
   "type": "integer"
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
   "default": 0,
   "title": "Seed",
   "type": "integer"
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
  }
 },
 "required": [
  "notes"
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

## `mastering_create_preview`

Disabled by DMPS. Mastering belongs in Cubase.

```json
{
 "properties": {
  "path": {
   "title": "Path",
   "type": "string"
  },
  "style": {
   "default": "dark_ambient",
   "title": "Style",
   "type": "string"
  },
  "target_lufs": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Target Lufs"
  },
  "ceiling_dbtp": {
   "anyOf": [
    {
     "type": "number"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Ceiling Dbtp"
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

## `midi_enable_input_quantization`

Live input quantization: blocked (it needs a JSFX). Record, then use midi_quantize.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "grid": {
   "default": "1/16",
   "title": "Grid",
   "type": "string"
  },
  "device_index": {
   "default": 62,
   "title": "Device Index",
   "type": "integer"
  }
 },
 "required": [
  "track_guid"
 ],
 "type": "object"
}
```

## `midi_enable_scale_lock`

Live scale lock: blocked (it needs a JSFX). Record chromatic, then use midi_map_to_mode.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "root": {
   "title": "Root",
   "type": "string"
  },
  "mode": {
   "title": "Mode",
   "type": "string"
  },
  "strategy": {
   "default": "lock_nearest",
   "enum": [
    "lock_nearest",
    "lock_down",
    "lock_up",
    "lock_block"
   ],
   "title": "Strategy",
   "type": "string"
  },
  "device_index": {
   "default": 62,
   "title": "Device Index",
   "type": "integer"
  }
 },
 "required": [
  "track_guid",
  "root",
  "mode"
 ],
 "type": "object"
}
```

## `midi_enable_white_keys_mode`

Live White Keys Mode: blocked (it needs a JSFX). Record chromatic, then use midi_map_to_mode(map_mode='white_keys').

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "root": {
   "title": "Root",
   "type": "string"
  },
  "mode": {
   "title": "Mode",
   "type": "string"
  },
  "device_index": {
   "default": 62,
   "title": "Device Index",
   "type": "integer"
  }
 },
 "required": [
  "track_guid",
  "root",
  "mode"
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

## `midi_list_devices`

List MIDI input/output devices as REAPER sees them.

```json
{
 "properties": {},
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

## `midi_prepare_input`

Prepare MIDI recording on a track: input device, arm, monitoring, chromatic only, no JSFX.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "device_index": {
   "default": 62,
   "title": "Device Index",
   "type": "integer"
  },
  "channel": {
   "default": 0,
   "title": "Channel",
   "type": "integer"
  },
  "map_mode": {
   "default": "chromatic",
   "enum": [
    "chromatic",
    "lock_nearest",
    "lock_down",
    "lock_up",
    "lock_block",
    "white_keys"
   ],
   "title": "Map Mode",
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
  "input_quantize": {
   "default": "off",
   "title": "Input Quantize",
   "type": "string"
  }
 },
 "required": [
  "track_guid"
 ],
 "type": "object"
}
```

## `midi_quantize`

Quantize notes (grid incl. triplets/dotted, strength, swing, window, groove, duration quantize); on a REAPER track if track_guid is given.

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
  "track_guid": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track Guid"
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

## `midi_record`

Start recording (transport record). Stop with midi_stop_recording.

```json
{
 "properties": {},
 "type": "object"
}
```

## `midi_stop_recording`

Stop recording and read back what was recorded on the track.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  }
 },
 "required": [
  "track_guid"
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

Apply gain moves of a mix plan to REAPER tracks (track volume) and verify by reading back.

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
  "track_map": {
   "additionalProperties": {
    "type": "string"
   },
   "title": "Track Map",
   "type": "object"
  }
 },
 "required": [
  "moves",
  "track_map"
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

## `palette_probe`

Measure one role on a dedicated empty instrument track and save its state. No existing MIDI items allowed.

```json
{
 "properties": {
  "role": {
   "title": "Role",
   "type": "string"
  },
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "fx_guid": {
   "title": "Fx Guid",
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
   "default": 10,
   "title": "Gap S",
   "type": "number"
  }
 },
 "required": [
  "role",
  "track_guid",
  "fx_guid"
 ],
 "type": "object"
}
```

## `palette_status`

Compare measured role spectra and current live patches. Overlap is a review indicator, not a listening test.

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
  }
 },
 "required": [
  "roles"
 ],
 "type": "object"
}
```

## `palette_write`

Write the measured composition to the same empty REAPER palette tracks after snapshot. Requires a saved dedicated RPP, matching tempo and no previous items.

```json
{
 "properties": {
  "expected_rpp": {
   "title": "Expected Rpp",
   "type": "string"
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
  "expected_rpp"
 ],
 "type": "object"
}
```

## `plugin_get_parameters`

Real parameter scan (names, normalized + display values, steps/toggles, VST3 param idents) of a loaded plugin.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "fx_guid": {
   "title": "Fx Guid",
   "type": "string"
  },
  "first": {
   "default": 0,
   "title": "First",
   "type": "integer"
  },
  "limit": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Limit"
  }
 },
 "required": [
  "track_guid",
  "fx_guid"
 ],
 "type": "object"
}
```

## `plugin_list_presets`

List presets: REAPER-enumerable programs and .vstpreset files found on disk.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "fx_guid": {
   "title": "Fx Guid",
   "type": "string"
  },
  "plugin_name": {
   "title": "Plugin Name",
   "type": "string"
  },
  "enumerate_programs": {
   "default": false,
   "title": "Enumerate Programs",
   "type": "boolean"
  }
 },
 "required": [
  "track_guid",
  "fx_guid",
  "plugin_name"
 ],
 "type": "object"
}
```

## `plugin_load`

Load a plugin on a track (by name as in REAPER's FX browser) and return its GUID.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "name": {
   "title": "Name",
   "type": "string"
  },
  "input_fx": {
   "default": false,
   "title": "Input Fx",
   "type": "boolean"
  }
 },
 "required": [
  "track_guid",
  "name"
 ],
 "type": "object"
}
```

## `plugin_load_preset`

Load a preset by REAPER name/index or by .vstpreset file path; reads back the active preset name.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "fx_guid": {
   "title": "Fx Guid",
   "type": "string"
  },
  "name_or_path": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Name Or Path"
  },
  "index": {
   "anyOf": [
    {
     "type": "integer"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Index"
  }
 },
 "required": [
  "track_guid",
  "fx_guid"
 ],
 "type": "object"
}
```

## `plugin_restore_state`

Restore a saved parameter snapshot and verify every value.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "fx_guid": {
   "title": "Fx Guid",
   "type": "string"
  },
  "label": {
   "title": "Label",
   "type": "string"
  }
 },
 "required": [
  "track_guid",
  "fx_guid",
  "label"
 ],
 "type": "object"
}
```

## `plugin_save_state`

Save the plugin state (REAPER FX chunk, clearly labelled as NOT a VST3 preset) + parameter snapshot into project memory.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "fx_guid": {
   "title": "Fx Guid",
   "type": "string"
  },
  "label": {
   "title": "Label",
   "type": "string"
  }
 },
 "required": [
  "track_guid",
  "fx_guid",
  "label"
 ],
 "type": "object"
}
```

## `plugin_scan`

Inventory of installed plugins as REAPER reports them (format, vendor, ident, adapter).

```json
{
 "properties": {
  "instruments_only": {
   "default": false,
   "title": "Instruments Only",
   "type": "boolean"
  },
  "query": {
   "default": "",
   "title": "Query",
   "type": "string"
  }
 },
 "type": "object"
}
```

## `plugin_scan_capabilities`

Capability profile from real scans: semantic parameter map, presets (REAPER programs + .vstpreset files), adapter limits.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "fx_guid": {
   "title": "Fx Guid",
   "type": "string"
  },
  "plugin_name": {
   "default": "",
   "title": "Plugin Name",
   "type": "string"
  }
 },
 "required": [
  "track_guid",
  "fx_guid"
 ],
 "type": "object"
}
```

## `plugin_set_parameters`

Set parameters (normalized) and verify by reading them back (STATE_VERIFIED).

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "fx_guid": {
   "title": "Fx Guid",
   "type": "string"
  },
  "values": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Values",
   "type": "array"
  }
 },
 "required": [
  "track_guid",
  "fx_guid",
  "values"
 ],
 "type": "object"
}
```

## `production_capture`

Read live FX order, parameters, bypass, raw envelopes and levels for bound project tracks, for editable transfer.

```json
{
 "properties": {
  "expected_rpp": {
   "title": "Expected Rpp",
   "type": "string"
  }
 },
 "required": [
  "expected_rpp"
 ],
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

Create a new RMIM project (IR + memory). Optionally opens a fresh REAPER tab and writes tempo/meter.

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
  },
  "open_in_reaper": {
   "default": false,
   "title": "Open In Reaper",
   "type": "boolean"
  }
 },
 "required": [
  "title"
 ],
 "type": "object"
}
```

## `project_get_capabilities`

What this installation can really do right now (verified vs. not).

```json
{
 "properties": {},
 "type": "object"
}
```

## `project_get_state`

Current project state: IR summary and (if connected) the REAPER project's real state.

```json
{
 "properties": {
  "include_reaper": {
   "default": true,
   "title": "Include Reaper",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `project_list`

List stored RMIM projects.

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

## `project_push_to_reaper`

Push the IR (tracks, clips, tempo, regions, volume automation) into REAPER and verify by reading notes back. new_tab=False updates the tracks of the previous push in the active tab (no copies; other tracks, FX, names and colours stay). Stops with USER_EDITED if RMIM clips were changed in REAPER, unless overwrite_edited=true. expected_rpp guards against the wrong tab. See `audibility` for silent tracks.

```json
{
 "properties": {
  "new_tab": {
   "default": true,
   "title": "New Tab",
   "type": "boolean"
  },
  "instruments": {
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
   "title": "Instruments"
  },
  "verify": {
   "default": true,
   "title": "Verify",
   "type": "boolean"
  },
  "overwrite_edited": {
   "default": false,
   "title": "Overwrite Edited",
   "type": "boolean"
  },
  "expected_rpp": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Expected Rpp"
  }
 },
 "type": "object"
}
```

## `project_restore`

Restore the IR from a stored snapshot/variant id (REAPER .rpp snapshots are restored by opening the backup file).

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

Persist the IR project + memory; optionally save the REAPER project (gated by reaper-daemon allow_project_save).

```json
{
 "properties": {
  "save_reaper": {
   "default": false,
   "title": "Save Reaper",
   "type": "boolean"
  }
 },
 "type": "object"
}
```

## `project_snapshot`

Snapshot: write a copy of the REAPER project (.rpp) + IR version into backups.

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

## `reaper_colorize`

Colour REAPER tracks (also mixer strips) by role and items by arranger part.

```json
{
 "properties": {
  "items": {
   "default": true,
   "title": "Items",
   "type": "boolean"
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

Import a local reference file (audio/MIDI/RPP) into the workspace (links/streams: only with permitted local copies).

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

## `rhythm_analyze_drum_mapping`

Discover the real note map of a loaded drum instrument (reaper-daemon discover_drum_map) and store it.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "role": {
   "default": "rhythm",
   "title": "Role",
   "type": "string"
  }
 },
 "required": [
  "track_guid"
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

## `rmim_version`

Read running RMIM code and installed distribution versions without contacting REAPER.

```json
{
 "properties": {},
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

## `scaler_capture_midi`

Capture MIDI produced by Scaler: read the recorded/rendered MIDI on the target track and store it as an editable IR clip.

```json
{
 "properties": {
  "target_track_guid": {
   "title": "Target Track Guid",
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
  }
 },
 "required": [
  "target_track_guid"
 ],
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

Compose from a Russian or English prompt, or from a structured task: tonal map, harmony in 3 variants, modulations, independent voices, quality scores. Returns a plan; with confirm=true it is also written into the connected Scaler and verified by readback. timbre_profiles = measured TimbreProfiles by role; those of the open RMIM project are used by themselves.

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

## `scaler_configure_routing`

Create a Scaler track with MIDI routing: source track -> Scaler (MIDI send) and Scaler MIDI out -> target instrument track.

```json
{
 "properties": {
  "source_track_guid": {
   "title": "Source Track Guid",
   "type": "string"
  },
  "target_track_guid": {
   "title": "Target Track Guid",
   "type": "string"
  }
 },
 "required": [
  "source_track_guid",
  "target_track_guid"
 ],
 "type": "object"
}
```

## `scaler_connect`

Connect to an ALREADY OPEN Scaler 3 (plug-in window in Cubase 16, or standalone). Reads only. SCALER_FIRST works inside Scaler, SCALER_ASSISTED prepares and checks while the user acts, RMIM_FIRST only plans. Allowed while Cubase is open; the CUBASE_LOCK of REAPER workflows is not affected.

```json
{
 "properties": {
  "mode": {
   "default": "SCALER_FIRST",
   "enum": [
    "SCALER_FIRST",
    "SCALER_ASSISTED",
    "RMIM_FIRST"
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

Go back to an earlier version of Scaler's content and prove it by a new export. The current content is kept as a version too. session = an earlier session folder, after a restart of RMIM.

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

## `scaler_save_state`

Save Scaler's state (REAPER FX chunk + params) to project memory.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "fx_guid": {
   "title": "Fx Guid",
   "type": "string"
  },
  "label": {
   "default": "scaler_state",
   "title": "Label",
   "type": "string"
  }
 },
 "required": [
  "track_guid",
  "fx_guid"
 ],
 "type": "object"
}
```

## `scaler_scan_capabilities`

What RMIM can verifiably do with Scaler on this machine.

```json
{
 "properties": {},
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
   "default": 0,
   "title": "Seed",
   "type": "integer"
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

## `sound_design_analyze_timbre`

Render a timbre test on a track (instrument already loaded) and build a TimbreProfile from the real audio.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "role": {
   "title": "Role",
   "type": "string"
  },
  "label": {
   "title": "Label",
   "type": "string"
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
  "gap_s": {
   "default": 4.0,
   "title": "Gap S",
   "type": "number"
  }
 },
 "required": [
  "track_guid",
  "role",
  "label"
 ],
 "type": "object"
}
```

## `sound_design_audition_presets`

PRESET_FIRST audition: load each candidate preset, render, profile, score against the spec, pick the best.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "fx_guid": {
   "title": "Fx Guid",
   "type": "string"
  },
  "kind": {
   "title": "Kind",
   "type": "string"
  },
  "candidates": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Candidates",
   "type": "array"
  },
  "role": {
   "default": "pad",
   "title": "Role",
   "type": "string"
  },
  "max_candidates": {
   "default": 4,
   "title": "Max Candidates",
   "type": "integer"
  }
 },
 "required": [
  "track_guid",
  "fx_guid",
  "kind",
  "candidates"
 ],
 "type": "object"
}
```

## `sound_design_create_patch`

Create a patch (PRESET_FIRST or CUSTOM_SYNTHESIS) — dispatches to audition/refine.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "fx_guid": {
   "title": "Fx Guid",
   "type": "string"
  },
  "kind": {
   "title": "Kind",
   "type": "string"
  },
  "role": {
   "default": "pad",
   "title": "Role",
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
  "candidates": {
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
   "title": "Candidates"
  }
 },
 "required": [
  "track_guid",
  "fx_guid",
  "kind"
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

## `sound_design_find_presets`

Find candidate presets by keywords from the timbre spec among .vstpreset files / REAPER programs.

```json
{
 "properties": {
  "plugin_name": {
   "title": "Plugin Name",
   "type": "string"
  },
  "kind": {
   "title": "Kind",
   "type": "string"
  },
  "limit": {
   "default": 10,
   "title": "Limit",
   "type": "integer"
  }
 },
 "required": [
  "plugin_name",
  "kind"
 ],
 "type": "object"
}
```

## `sound_design_refine_patch`

CUSTOM_SYNTHESIS: iterative parameter refinement in small groups with render/analyze/keep-or-revert.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "fx_guid": {
   "title": "Fx Guid",
   "type": "string"
  },
  "kind": {
   "title": "Kind",
   "type": "string"
  },
  "role": {
   "default": "pad",
   "title": "Role",
   "type": "string"
  },
  "max_iterations": {
   "default": 4,
   "title": "Max Iterations",
   "type": "integer"
  }
 },
 "required": [
  "track_guid",
  "fx_guid",
  "kind"
 ],
 "type": "object"
}
```

## `sound_design_save_patch`

Save the current patch state (parameter snapshot + REAPER chunk) and verify that it reloads.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "fx_guid": {
   "title": "Fx Guid",
   "type": "string"
  },
  "label": {
   "title": "Label",
   "type": "string"
  }
 },
 "required": [
  "track_guid",
  "fx_guid",
  "label"
 ],
 "type": "object"
}
```

## `sws_info`

SWS info: version and the exact names of Region Playlist actions found in this REAPER (nothing guessed).

```json
{
 "properties": {
  "patterns": {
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
   "title": "Patterns"
  }
 },
 "type": "object"
}
```

## `sws_region_playlist_action`

Run one SWS Region Playlist action by its exact name from sws_info (e.g. open the Region Playlist window).

```json
{
 "properties": {
  "name": {
   "title": "Name",
   "type": "string"
  }
 },
 "required": [
  "name"
 ],
 "type": "object"
}
```

## `transaction_list`

List RMIM transactions.

```json
{
 "properties": {},
 "type": "object"
}
```

## `transaction_undo`

Undo the last committed RMIM transaction by compensating actions (reports anything irreversible).

```json
{
 "properties": {},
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

Realise a transition option in the IR (clips/automation). Audition it in REAPER with project_push_to_reaper before keeping.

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

## `verify_automation`

Verify automation lanes of a track against REAPER.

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

## `verify_change`

Generic verify_change on a plugin parameter: read before -> set -> read after -> compare.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "fx_guid": {
   "title": "Fx Guid",
   "type": "string"
  },
  "values": {
   "items": {
    "additionalProperties": true,
    "type": "object"
   },
   "title": "Values",
   "type": "array"
  }
 },
 "required": [
  "track_guid",
  "fx_guid",
  "values"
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

Verify every IR MIDI track against REAPER's real notes (MIDI_VERIFIED).

```json
{
 "properties": {},
 "type": "object"
}
```

## `verify_plugin_state`

Verify a plugin's parameters against a saved snapshot.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "fx_guid": {
   "title": "Fx Guid",
   "type": "string"
  },
  "label": {
   "title": "Label",
   "type": "string"
  },
  "tol": {
   "default": 0.001,
   "title": "Tol",
   "type": "number"
  }
 },
 "required": [
  "track_guid",
  "fx_guid",
  "label"
 ],
 "type": "object"
}
```

## `verify_project`

Project-level verification: MIDI vs REAPER + musical validation.

```json
{
 "properties": {},
 "type": "object"
}
```

## `verify_tracks_audible`

Find tracks that cannot be heard in REAPER and say why (no notes, muted, no/bypassed/offline instrument, volume, routing, MIDI channel). render=true also renders each remaining track and measures its level.

```json
{
 "properties": {
  "render": {
   "default": false,
   "title": "Render",
   "type": "boolean"
  },
  "seconds": {
   "default": 8.0,
   "title": "Seconds",
   "type": "number"
  }
 },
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
   "default": 1,
   "title": "Seed",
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

## `workflow_compose_from_melody`

Melody -> modes -> harmonisations -> counterpoint -> bass -> arrangement -> (optional) REAPER push + verify.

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
  "push_to_reaper": {
   "default": false,
   "title": "Push To Reaper",
   "type": "boolean"
  },
  "seed": {
   "default": 1,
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
   "default": 1,
   "title": "Seed",
   "type": "integer"
  }
 },
 "required": [
  "path"
 ],
 "type": "object"
}
```

## `workflow_create_complete_composition`

Production composition gated by measured palette. Write only on explicit request. Export separately after review.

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
   "default": "D",
   "title": "Root",
   "type": "string"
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
   "default": 1,
   "title": "Seed",
   "type": "integer"
  },
  "push_to_reaper": {
   "default": false,
   "title": "Push To Reaper",
   "type": "boolean"
  },
  "instruments": {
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
   "title": "Instruments"
  },
  "export": {
   "default": false,
   "title": "Export",
   "type": "boolean"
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
  },
  "expected_rpp": {
   "default": "",
   "title": "Expected Rpp",
   "type": "string"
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

Full arrangement from a style and a section plan, then validation and (optionally) REAPER push.

```json
{
 "properties": {
  "style": {
   "title": "Style",
   "type": "string"
  },
  "root": {
   "default": "D",
   "title": "Root",
   "type": "string"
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
   "default": 1,
   "title": "Seed",
   "type": "integer"
  },
  "push_to_reaper": {
   "default": false,
   "title": "Push To Reaper",
   "type": "boolean"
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

## `workflow_design_instrument`

Design an instrument for a role: load plugin -> capability scan -> timbre test -> (preset audition | refinement) -> save -> profile.

```json
{
 "properties": {
  "track_guid": {
   "title": "Track Guid",
   "type": "string"
  },
  "plugin_name": {
   "title": "Plugin Name",
   "type": "string"
  },
  "role": {
   "title": "Role",
   "type": "string"
  },
  "kind": {
   "title": "Kind",
   "type": "string"
  },
  "mode": {
   "default": "ANALYZE_ONLY",
   "enum": [
    "PRESET_FIRST",
    "CUSTOM_SYNTHESIS",
    "ANALYZE_ONLY"
   ],
   "title": "Mode",
   "type": "string"
  }
 },
 "required": [
  "track_guid",
  "plugin_name",
  "role",
  "kind"
 ],
 "type": "object"
}
```

## `workflow_export_to_cubase`

Export to Cubase (EDITABLE_PRODUCTION): optional stem render, package, verification, import assistant.

```json
{
 "properties": {
  "render_stems": {
   "default": false,
   "title": "Render Stems",
   "type": "boolean"
  },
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

Mix workflow: render stems -> analyse -> plan -> (optional) apply gains -> render again -> compare.

```json
{
 "properties": {
  "apply": {
   "default": false,
   "title": "Apply",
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
 "type": "object"
}
```

## `workflow_record_and_harmonize`

Record a melody (or pass a synthetic stream), quantize, map to mode, analyse and harmonise.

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
  "track_guid": {
   "anyOf": [
    {
     "type": "string"
    },
    {
     "type": "null"
    }
   ],
   "default": null,
   "title": "Track Guid"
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
   "default": 5,
   "title": "Seed",
   "type": "integer"
  }
 },
 "type": "object"
}
```
