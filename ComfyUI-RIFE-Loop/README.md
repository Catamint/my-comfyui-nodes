# ComfyUI-RIFE-Loop

一个轻量的 ComfyUI 自定义节点，用来把视频首尾连接成无缝循环。

它复用 Fannovel16/ComfyUI-Frame-Interpolation 中的 RIFE 实现，自动在选定的结尾帧和第一帧之间插入过渡帧，减少循环边界上的卡顿和重复画面。

## 功能概览

- 选择“循环终点”帧，而不是固定使用最后一帧
- 自动生成过渡帧，形成更自然的循环闭合
- 默认会跳过重复的最后一帧，避免首尾帧重复显示
- 保留原视频的音频、fps 和 VIDEO 类型

## 安装方式

要求：

- ComfyUI
- Fannovel16/ComfyUI-Frame-Interpolation

将本目录复制到：

```text
ComfyUI/custom_nodes/ComfyUI-RIFE-Loop
```

然后重启 ComfyUI。

## 推荐流程

```text
Load Video
    ↓
RIFE Seamless Loop
    ↓
Save Video
```

## 关键参数

- end_frame_offset：从末尾往前计数的结束帧，默认 2 表示倒数第二帧
- transition_frames：插入的 RIFE 过渡帧数量
- ckpt_name：RIFE 模型文件名
- fast_mode / ensemble：控制插帧质量和速度的开关

## 使用说明

适合处理这类循环视频：

- 首帧和末帧相似，但循环时有明显停顿
- 末尾多出一帧重复/停留帧
- 需要把视频自然地拼成循环播放

## 说明

本节点不重复实现一份 RIFE，而是直接调用 ComfyUI-Frame-Interpolation 提供的 RIFE_VFI，因此共享它的模型缓存和检查点管理。
