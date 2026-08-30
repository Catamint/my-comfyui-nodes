# ComfyUI-RIFE-Loop

A small ComfyUI custom node that reuses the RIFE implementation from
[Fannovel16/ComfyUI-Frame-Interpolation](https://github.com/Fannovel16/ComfyUI-Frame-Interpolation).

## What it does

Given a video:

```text
F0 F1 F2 ... F(n-2) F(n-1)
```

the default setting uses `F(n-2)` as the loop endpoint, discards the final
frame `F(n-1)`, and asks RIFE to generate transition frames:

```text
F(n-2) -> G1 -> G2 -> ... -> Gk -> F0
```

The final output is:

```text
F0 F1 ... F(n-2) G1 G2 ... Gk
```

`F0` is not appended again. This avoids a duplicate first frame at the
loop boundary.

## Installation

This node requires:

- ComfyUI with the native `VIDEO` type
- Fannovel16/ComfyUI-Frame-Interpolation

Copy this directory to:

```text
ComfyUI/custom_nodes/ComfyUI-RIFE-Loop
```

Restart ComfyUI.

## Recommended workflow

For recent ComfyUI:

```text
Load Video
    |
    v
RIFE Seamless Loop
    |
    v
Save Video
```

The native `VIDEO` object preserves the video's audio and frame rate.

## Parameters

### end_frame_offset

Counts backwards from the end:

- `1` = actual last frame
- `2` = second-to-last frame (default)
- `3` = third-to-last frame
- etc.

Frames after the selected endpoint are removed from the output.

This is intentional: many loop sources have a final duplicate/hold frame that
creates a visible pause.

### transition_frames

Exact number of RIFE-generated frames inserted between the selected endpoint
and the first frame.

For example, `8` produces:

```text
End -> G1 -> G2 -> G3 -> G4 -> G5 -> G6 -> G7 -> G8 -> First
```

The first frame is used internally by RIFE but is not duplicated into the
output.

## Notes

This node does not contain a second RIFE implementation. It directly calls
`vfi_models.rife.RIFE_VFI` from ComfyUI-Frame-Interpolation, so its RIFE
checkpoint handling and model cache are shared with that extension.

If you update ComfyUI-Frame-Interpolation and its internal `RIFE_VFI`
signature changes, this small wrapper may need a corresponding update.
