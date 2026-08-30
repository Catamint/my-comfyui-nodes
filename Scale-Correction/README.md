# ComfyUI-Scale-Correction

A native ComfyUI VIDEO node for correcting subtle horizontal scale drift in
AI-generated loop videos.

## Intended use

For a video where the first frame and the second-to-last frame depict nearly
the same scene, but the endpoint is slightly wider:

```text
first:       100%
second-last: 101%

```
