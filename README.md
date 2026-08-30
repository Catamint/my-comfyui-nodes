# my-comfyui-nodes

自用 ComfyUI 的自定义节点集合，没什么泛化性：

目前，这些节点旨在帮助提升 AI 视频循环的自然度，适合做动态壁纸等无缝循环视频的后处理优化。

- ComfyUI-RIFE-Loop：用于把视频首尾连接成更自然的无缝循环，自动插入 RIFE 过渡帧
- Scale-Correction：用于修正 AI 循环视频中常见的轻微横向尺度漂移

## 适用场景

这两个节点都适合处理循环视频的后期优化：

- 首尾相接时出现明显卡顿
- 结尾帧略微放大/变宽
- 需要把生成视频自然拼成循环播放

## 安装方式

把本仓库中的对应目录复制到 ComfyUI 的 custom_nodes 目录下：

```text
ComfyUI/custom_nodes/
├── ComfyUI-RIFE-Loop
├── Scale-Correction
```

然后重启 ComfyUI 即可在节点列表中使用。

## TODO

Scale-Correction 目前还有较大问题

