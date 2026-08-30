from __future__ import annotations

from fractions import Fraction
from typing import Any

import torch

# Reuse the RIFE implementation and model loader from
# Fannovel16/ComfyUI-Frame-Interpolation.
try:
    from vfi_models.rife import RIFE_VFI
except ImportError as e:
    RIFE_VFI = None
    _RIFE_IMPORT_ERROR = e

try:
    from comfy_api.latest import InputImpl, Types
except ImportError:
    InputImpl = None
    Types = None


class RIFE_LOOP_NODE:
    """
    Extend a video with RIFE-generated transition frames from a selected
    end frame back to the first frame, intended for seamless looping.

    By default the selected end frame is the second-to-last frame.
    Frames after the selected end frame are discarded. This is useful when
    the final frame is a duplicate/hold frame that causes a pause at the loop.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "video": ("VIDEO",),

                # 2 = second-to-last frame; 1 = actual last frame.
                "end_frame_offset": (
                    "INT",
                    {
                        "default": 2,
                        "min": 1,
                        "max": 1000,
                        "step": 1,
                        "tooltip": (
                            "Frame used as the end point, counted from the end. "
                            "1 = last frame, 2 = second-to-last frame."
                        ),
                    },
                ),

                "transition_frames": (
                    "INT",
                    {
                        "default": 8,
                        "min": 1,
                        "max": 64,
                        "step": 1,
                        "tooltip": "Number of RIFE-generated frames between the selected end frame and the first frame.",
                    },
                ),

                "ckpt_name": (
                    [
                        "rife47.pth",
                        "rife49.pth",
                        "rife417.pth",
                        "rife426.pth",
                        "sudo_rife4_269.662_testV1_scale1.pth",
                    ],
                    {"default": "rife49.pth"},
                ),

                "fast_mode": ("BOOLEAN", {"default": True}),
                "ensemble": ("BOOLEAN", {"default": True}),
                "scale_factor": (
                    [0.25, 0.5, 1.0, 2.0, 4.0],
                    {"default": 1.0},
                ),
                "dtype": (
                    ["float32", "float16", "bfloat16"],
                    {"default": "float32"},
                ),
                "torch_compile": (
                    "BOOLEAN",
                    {
                        "default": False,
                        "tooltip": "Requires PyTorch 2.0+. First execution is slower.",
                    },
                ),
                "batch_size": (
                    "INT",
                    {
                        "default": 1,
                        "min": 1,
                        "max": 64,
                        "step": 1,
                    },
                ),
            }
        }

    RETURN_TYPES = ("VIDEO",)
    RETURN_NAMES = ("video",)
    FUNCTION = "process"
    CATEGORY = "video/loop"
    DESCRIPTION = (
        "Creates RIFE transition frames from the selected end frame to the "
        "first frame for seamless looping. Default end frame is the "
        "second-to-last frame."
    )

    def process(
        self,
        video,
        end_frame_offset: int = 2,
        transition_frames: int = 8,
        ckpt_name: str = "rife49.pth",
        fast_mode: bool = True,
        ensemble: bool = True,
        scale_factor: float = 1.0,
        dtype: str = "float32",
        torch_compile: bool = False,
        batch_size: int = 1,
    ):
        if RIFE_VFI is None:
            raise RuntimeError(
                "ComfyUI-Frame-Interpolation is required. "
                "Install/update Fannovel16/ComfyUI-Frame-Interpolation "
                "and make sure its vfi_models package is available."
            ) from _RIFE_IMPORT_ERROR

        if InputImpl is None or Types is None:
            raise RuntimeError(
                "This node requires a recent ComfyUI version with the native VIDEO type."
            )

        components = video.get_components()
        frames = components.images
        audio = components.audio
        fps = components.frame_rate
        bit_depth = video.get_bit_depth()

        if frames is None:
            raise ValueError("Input video contains no decoded frames.")

        frame_count = int(frames.shape[0])
        if frame_count < 3:
            raise ValueError("At least 3 input frames are required.")

        if end_frame_offset > frame_count:
            raise ValueError(
                f"end_frame_offset={end_frame_offset} is larger than the "
                f"video frame count ({frame_count})."
            )

        # Example:
        #   frame_count = 300
        #   offset = 2
        #   selected_end_index = 298
        #   => frames 0..298 are retained; frame 299 is discarded.
        selected_end_index = frame_count - end_frame_offset
        if selected_end_index < 1:
            raise ValueError(
                "The selected end frame must not be the first frame."
            )

        first_frame = frames[0:1]
        end_frame = frames[selected_end_index:selected_end_index + 1]

        # RIFE_VFI's multiplier semantics:
        # multiplier=M -> M-1 intermediate frames.
        # Therefore M = transition_frames + 1 gives exactly the requested
        # number of transition frames.
        rife = RIFE_VFI()

        rife_output = rife.vfi(
            ckpt_name=ckpt_name,
            frames=torch.cat([end_frame, first_frame], dim=0),
            clear_cache_after_n_frames=1,
            multiplier=transition_frames + 1,
            fast_mode=fast_mode,
            ensemble=ensemble,
            scale_factor=scale_factor,
            dtype=dtype,
            torch_compile=torch_compile,
            batch_size=batch_size,
            optional_interpolation_states=None,
        )[0]

        # RIFE returns:
        #   end_frame + transition_1 ... transition_N + first_frame
        # We need only the generated transition frames. The original first
        # frame must NOT be appended, otherwise a loop player displays it
        # twice at the boundary.
        transition = rife_output[1:-1]

        # Retain the source up to the selected endpoint. Any frames after
        # that endpoint (normally the duplicated final frame) are discarded.
        base = frames[:selected_end_index + 1]

        output_frames = torch.cat([base, transition], dim=0).to(torch.float32)

        # Preserve source FPS and audio. Duration naturally becomes longer
        # by transition_frames / fps, which is the intended behavior.
        output_video = InputImpl.VideoFromComponents(
            Types.VideoComponents(
                images=output_frames,
                audio=audio,
                frame_rate=fps,
            ),
            bit_depth=bit_depth,
        )

        return (output_video,)


NODE_CLASS_MAPPINGS = {
    "RIFE Loop": RIFE_LOOP_NODE,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "RIFE Loop": "RIFE Seamless Loop",
}
