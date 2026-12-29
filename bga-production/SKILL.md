---
name: bga-production
description: Produce and verify a story-driven 3D BGA or rhythm-game PV from a user's local audio. Use for 音游曲 PV、剧情向 BGA、音乐卡点、Blender 动态分镜, cue sheets, benchmarked CPU rendering or sync checks. Skip music sourcing and composition.
---

# BGA / Rhythm Game PV Production

按用户要求完成实际交付。只要分镜时停在分镜，需要成片时主动完成试片、渲染、复核与打包。保留已有工程，在新目录工作。只读本次用户提供的本地音频，不联网获取音乐，不重建旋律、谱面或缺失段落。缺音频时可以做无声视觉测试，说明完整卡点还需要原文件。不要擅自发布。

## 1 · 先定视觉命题

优先看用户提供的材料、创作者发布页和官方静帧。允许查询时找两种有用的视觉参考，记录链接和实际看到的构图、色彩、材质或镜头设计。页面打不开就说明证据边界，继续用已知要求。只借鉴方法。为动画设计原创角色和空间，若使用者上传了相关视觉源素材，按其要求改编。

写一句人物目标、一句阻碍和一个不可逆的结局。确定一个能在高潮改变意义的物件，限定材质、主光方向和色彩变化的理由。按曲长和情绪划段。给每段指定景别、视线方向、动作、重音和转场。详见 [设计与预算](references/direction.md)。

## 2 · 从实际音频建时间轴

把下列命令中的 SKILL 设为本技能解压目录的绝对路径。使用 Python 3.10+、NumPy、SciPy、Pillow、带 libx264 的 FFmpeg / ffprobe，三维流程用 Blender 4.3。先检查环境和剩余磁盘。脚本在项目目录外也能工作。

```bash
python3 "$SKILL/scripts/analyze.py" "$AUDIO" timing --fps 30
```

先读 timing.json 和 energy.csv，再按需查看 hits.csv、beats.csv。检查半速、倍速和变速。节拍网格仅为候选。静音、弱周期和自由速度段保留无网格状态，依据段落和实测起音剪辑。编辑 timing/cues.csv，删除无叙事作用的候选，补入停顿、预备动作与回收。第一个切点为零，时间为秒，每帧最多一个镜头。Blender 帧号为 1 + round(秒 × fps)。检查开头、中段、高潮和结尾是否逐渐偏移。

## 3 · 构建真正的三维镜头

按故事在 Blender 新建或改编场景。使用有体积的几何、近中远景遮挡、光影与真实视差。让角色、物件或环境也动起来。让重音触发结构变化，轻拍带动局部动作。避免整屏闪白、通篇脉冲变焦、无关插画轮播和随机粒子。保证轮廓在手机缩略图上可辨。需要角色表演时绑定骨骼或设计有明确意图的剪影动作。

复制 [job.json](assets/job.json) 到项目根目录并填入场景、音频和时间轴路径。用现有动画相机，或按 [moves.csv](assets/moves.csv) 另建镜头路径。将 cues.csv 的 camera 改为实际相机名。配置、缓存和编码细节见 [运行手册](references/pipeline.md)。示例仅用于测试，正式制作必须针对新曲设计场景。

## 4 · 先内部验收，再跑全片

```bash
python3 "$SKILL/scripts/produce.py" job.json contact
python3 "$SKILL/scripts/produce.py" job.json bench
```

实际查看联系表。至少覆盖开篇、人物动作、空间转折、最复杂高潮和结尾。把短连续测试放到普通段、重负载段和一个切点两侧。检查穿模、遮挡、亮度突变、文字可读性和时间精度。记录测得的速度、固定启动时间、预计磁盘与 ETA。达不到预算时先减反弹、简化昂贵材质、缓存静态光影，再实测可接受的分辨率。保留音乐时长和目标节奏。除非要求先看样片，内部合格后直接继续。

```bash
python3 "$SKILL/scripts/produce.py" job.json bake
python3 "$SKILL/scripts/produce.py" job.json render
```

脚本支持已有场景的 CPU Cycles 渲染。重型长片如果超出预算，可复用同一套相机、网格和事件表，换用已实测的快速光栅化或分层合成。不要用一秒测试场景推算正式片耗时。

## 5 · 验收与交付

核对生成的 .qa.json。另从最终 MP4 实际解码切点前后画面，复核视觉动作与瞬态。相机日志只能证明选中的机位，不能证明动作设计正确。逐段检查成片和尾音，复用未变的缓存。交付视频、成片关键帧、可编辑项目与说明，或用户指定的子集。注明真实分辨率、帧数、音轨处理、时长、渲染耗时及限制。打包前确认素材路径可移植，排除临时图片序列、无关文件和未授权素材。

独立无音乐测试用 `python3 "$SKILL/scripts/selftest.py" 新的空目录名`。运行时生成一秒全零样本和极简三维布景，测试零起音、相机切换、测速帧复用、视频解码和静音 AAC 包一致性。
