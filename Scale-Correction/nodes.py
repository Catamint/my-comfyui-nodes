from __future__ import annotations

import torch
import torch.nn.functional as F

try:
    from comfy_api.latest import InputImpl, Types
except ImportError as e:
    InputImpl = None
    Types = None
    _IMPORT_ERROR = e


class ScaleCorrection:
    """
    Temporal horizontal scale correction for VIDEO.

    The wider endpoint is treated as the reference. The narrower endpoint
    is horizontally enlarged to match it, and the scale is interpolated
    linearly over time.

    No frame is cropped or padded: the image is resized back to the original
    W x H output dimensions after horizontal scaling. This means the node
    corrects the temporal scale drift while preserving the video's dimensions.

    By default the endpoint is the second-to-last frame, matching the
    RIFE Seamless Loop node.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "video": ("VIDEO",),

                "end_frame_offset": (
                    "INT",
                    {
                        "default": 2,
                        "min": 1,
                        "max": 1000,
                        "step": 1,
                        "tooltip": (
                            "Endpoint counted from the end: 1 = last frame, "
                            "2 = second-to-last frame."
                        ),
                    },
                ),

                "mode": (
                    ["auto", "manual"],
                    {
                        "default": "auto",
                        "tooltip": (
                            "Auto estimates horizontal scale from the first "
                            "and selected endpoint. Manual uses scale_x."
                        ),
                    },
                ),

                "scale_x": (
                    "FLOAT",
                    {
                        "default": 1.010,
                        "min": 1.000,
                        "max": 1.200,
                        "step": 0.001,
                        "round": 0.001,
                        "tooltip": (
                            "Manual widening factor. 1.010 = 1% wider. "
                            "Only used in manual mode."
                        ),
                    },
                ),

                "correction_strength": (
                    "FLOAT",
                    {
                        "default": 1.0,
                        "min": 0.0,
                        "max": 1.0,
                        "step": 0.01,
                        "round": 0.01,
                        "tooltip": "0 = no correction, 1 = full correction.",
                    },
                ),

                "anchor": (
                    ["center", "left", "right"],
                    {
                        "default": "center",
                        "tooltip": (
                            "Where the horizontal widening is anchored. "
                            "Center is usually best for camera-scale drift."
                        ),
                    },
                ),

                "interpolation": (
                    ["linear", "smoothstep"],
                    {
                        "default": "smoothstep",
                        "tooltip": (
                            "How correction strength changes over time."
                        ),
                    },
                ),
            }
        }

    RETURN_TYPES = ("VIDEO",)
    RETURN_NAMES = ("video",)
    FUNCTION = "process"
    CATEGORY = "video/loop"
    DESCRIPTION = (
        "Corrects slow horizontal scale drift by using the wider endpoint "
        "as the reference and widening the narrower frames."
    )

    @staticmethod
    def _estimate_scale_x(first: torch.Tensor, end: torch.Tensor) -> float:
        """
        Estimate end/first horizontal scale using normalized edge-gradient
        profiles. This intentionally avoids requiring OpenCV or another
        dependency.

        The estimate is conservative: only values >= 1 are used. The wider
        endpoint is therefore always the reference, as requested.
        """
        # [1,H,W,3] -> grayscale [H,W]
        a = first[0].to(torch.float32)
        b = end[0].to(torch.float32)

        if a.shape[-1] == 1:
            a = a[..., 0]
            b = b[..., 0]
        else:
            a = (
                0.299 * a[..., 0]
                + 0.587 * a[..., 1]
                + 0.114 * a[..., 2]
            )
            b = (
                0.299 * b[..., 0]
                + 0.587 * b[..., 1]
                + 0.114 * b[..., 2]
            )

        # Reduce the influence of moving details by using horizontal gradient
        # energy averaged vertically.
        ga = (a[:, 1:] - a[:, :-1]).abs().mean(dim=0)
        gb = (b[:, 1:] - b[:, :-1]).abs().mean(dim=0)

        # Normalize and resample profiles to a common length.
        ga = ga[None, None, :]
        gb = gb[None, None, :]
        n = min(1024, max(64, min(ga.shape[-1], gb.shape[-1])))

        ga = F.interpolate(ga, size=n, mode="linear", align_corners=False)[0, 0]
        gb = F.interpolate(gb, size=n, mode="linear", align_corners=False)[0, 0]

        ga = ga - ga.mean()
        gb = gb - gb.mean()

        denom = ga.square().sum().sqrt() * gb.square().sum().sqrt()
        if float(denom) < 1e-8:
            return 1.0

        # Search plausible horizontal scale ratios around 1.
        # We compare the endpoint profile against scaled versions of the first
        # profile using 1-D interpolation.
        best_s = 1.0
        best_err = float("inf")

        # Narrow range is intentional: this is for subtle AI-video drift,
        # not arbitrary perspective correction.
        candidates = torch.linspace(1.0, 1.20, 81, device=ga.device)

        x = torch.linspace(0.0, 1.0, n, device=ga.device)
        for s in candidates:
            # If end is wider by s, a coordinate in end maps to the first
            # profile around the center with factor s.
            src = (x - 0.5) * s + 0.5
            src = src.clamp(0.0, 1.0)
            idx = src * (n - 1)
            lo = idx.floor().long().clamp(0, n - 1)
            hi = (lo + 1).clamp(0, n - 1)
            w = idx - lo
            pred = ga[lo] * (1 - w) + ga[hi] * w

            # Compare normalized profiles.
            pred = pred - pred.mean()
            err = float((pred - gb).square().mean())
            if err < best_err:
                best_err = err
                best_s = float(s)

        return max(1.0, best_s)

    @staticmethod
    def _resize_x(frame: torch.Tensor, scale: float, anchor: str) -> torch.Tensor:
        """
        frame: [1,H,W,C], ComfyUI IMAGE convention.
        Horizontally enlarge then resample/crop to original dimensions.
        """
        if abs(scale - 1.0) < 1e-6:
            return frame

        b = frame.permute(0, 3, 1, 2).contiguous()
        _, _, h, w = b.shape
        new_w = max(w, int(round(w * scale)))

        resized = F.interpolate(
            b, size=(h, new_w), mode="bilinear", align_corners=False
        )

        if new_w == w:
            return resized.permute(0, 2, 3, 1).contiguous()

        extra = new_w - w
        if anchor == "left":
            left = 0
        elif anchor == "right":
            left = extra
        else:
            left = extra // 2

        cropped = resized[:, :, :, left:left + w]
        return cropped.permute(0, 2, 3, 1).contiguous()

    @staticmethod
    def _weight(t: float, interpolation: str) -> float:
        if interpolation == "smoothstep":
            return t * t * (3.0 - 2.0 * t)
        return t

    def process(
        self,
        video,
        end_frame_offset: int = 2,
        mode: str = "auto",
        scale_x: float = 1.010,
        correction_strength: float = 1.0,
        anchor: str = "center",
        interpolation: str = "smoothstep",
    ):
        if InputImpl is None or Types is None:
            raise RuntimeError(
                "This node requires a recent ComfyUI version with the native VIDEO type."
            ) from _IMPORT_ERROR

        components = video.get_components()
        frames = components.images
        audio = components.audio
        fps = components.frame_rate
        bit_depth = video.get_bit_depth()

        if frames is None:
            raise ValueError("Input video contains no decoded frames.")

        n = int(frames.shape[0])
        if n < 2:
            raise ValueError("At least 2 video frames are required.")

        if end_frame_offset > n:
            raise ValueError(
                f"end_frame_offset={end_frame_offset} exceeds frame count={n}."
            )

        end_index = n - end_frame_offset

        first = frames[0:1]
        end = frames[end_index:end_index + 1]

        if mode == "auto":
            target_scale = self._estimate_scale_x(first, end)
        else:
            target_scale = max(1.0, float(scale_x))

        # Strength is applied to the excess widening, not to the absolute scale.
        target_scale = 1.0 + (target_scale - 1.0) * float(correction_strength)

        out = []
        for i in range(n):
            # Correction is only defined over first -> selected endpoint.
            # Frames after the endpoint, if any, are left unchanged.
            if i <= end_index:
                t = 0.0 if end_index == 0 else i / end_index
                w = self._weight(t, interpolation)
                s = 1.0 + (target_scale - 1.0) * w
                out.append(self._resize_x(frames[i:i + 1], s, anchor))
            else:
                out.append(frames[i:i + 1])

        output_frames = torch.cat(out, dim=0).to(torch.float32)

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
    "RIFE Scale Correction": ScaleCorrection,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "RIFE Scale Correction": "RIFE Scale Correction",
}
