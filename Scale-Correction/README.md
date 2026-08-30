# ComfyUI-Scale-Correction

一个用于修正 AI 循环视频轻微横向尺度漂移的 ComfyUI 节点。

## 适用场景

当循环视频的首帧和倒数第二帧几乎一致，但结尾帧略微变宽时，就容易出现“边缘像素在循环时忽大忽小”的现象。

例如：

```text
首帧：       100%
倒数第二帧： 101%
```

这个节点会根据结尾帧的放大程度，按时间线逐步修正前面的帧，让循环更稳定自然。

## 安装方式

将本目录复制到：

```text
ComfyUI/custom_nodes/Scale-Correction
```

然后重启 ComfyUI。

## 推荐流程

```text
Load Video
    ↓
Scale Correction
    ↓
RIFE Seamless Loop
    ↓
Save Video
```

## 主要参数

- end_frame_offset：从末尾往前数的对比终点，默认 2 表示倒数第二帧
- mode：auto 或 manual，自动估计缩放值或手动设置
- scale_x：手动放大比例
- correction_strength：修正强度，0 表示不修正，1 表示完全修正
- anchor：横向修正的锚点，可选 center / left / right
- interpolation：修正强度的变化方式，可选 linear 或 smoothstep

## 说明

这个节点主要用于修正“轻微但明显”的横向尺度漂移，适合循环视频后期微调。它不会裁剪或额外放大画面尺寸，而是在保持原始分辨率的前提下进行补偿。
