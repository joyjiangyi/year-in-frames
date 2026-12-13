# 年映 · 运行与分享

将整个文件夹交给可运行本地命令的助手，或在 ChatCut 加载此 Skill。说「用年映做我的年度回顾，先问我想讲什么」。仅聊天、没有本地文件执行权限的环境无法启动选片台。当前按 macOS 设计。

## 运行前

- 使用 Python 3.10+、Node.js 22+、FFmpeg 和 ffprobe。确保 FFmpeg 有 libx264 和 prores_ks。建议使用独立虚拟环境。大批量素材会生成缩略图，首次打开视频会在本机创建预览文件，预留磁盘空间。
- 需已安装、可连接且可创建工程和导出的 ChatCut Desktop。优先使用可执行的 chatcut，也可以将 CHATCUT_BIN 指向该 CLI 的完整路径。未指定时，系统找不到 chatcut 则用 npx 获取 @chatcut/cli@0.1.3，需要 npm 网络或缓存。首次使用按 ChatCut 提示连接。不得绕过登录及安装授权。用同一路径运行 tools list --json 检查能调用 create_project、manage_timelines、push_asset、edit_item、export 和 track_progress。
- 在项目专属目录准备配置文件，填写本地音乐绝对路径和音乐起点 offset 秒。保留至少 23.94 秒。音乐及歌词不随包分发，使用者需自备有权使用的版本。节拍按原剪辑点固定，不会为另一首歌自动重新踩点。可选 captions 是最多 9 条短句的数组，每句最多 13 字，空串跳过，font 指向本地可用中文字体。留空只显示波形。
- keywords 按相对路径及素材根目录名匹配，类别按 mix 顺序优先。skip 为不扫描的相对路径关键词。人物和必留事项由人核对。原片目录只读，工作目录独立于原片。同一份素材复用工作目录可续选；换人、换项目时用新目录。

在包根目录执行下列命令，替换示意路径。助手应代为完成，使用者只需要回答问题并选片。

```sh
python3 -m venv "$WORK/venv"
"$WORK/venv/bin/python" -m pip install numpy 'opencv-python-headless>=4.9,<5' Pillow
"$WORK/venv/bin/python" scripts/start.py "$MEDIA" "$WORK/brief.json" "$WORK/session"
```

WORK、MEDIA 由宿主设置为项目工作目录、原片目录的绝对路径。不要将虚拟环境放入分享包。打印的链接仅限本机当前会话，不转发。保持进程运行。关闭时先等导出结束，再停止此进程。

## 画面偏好

- brief.json 中 beauty 取 off（默认关闭）、close（自动单人近景）或 manual（仅指定）。tone 取 original（默认原色）、clear（自然通透）、warm（暖阳）或 cool（清冷）。续选以选片台保存的设置为准。
- 自动模式先在本机用 OpenCV 筛查裁切后的快闪，再用 ChatCut inspect_item 复核人数。无法确认单人时跳过。检测不判断身份。卡片 retouch 为 auto、yes 或 no，关闭全局美颜时所有镜头都不美颜。
- 出片后看 look.json 核对应用范围。美颜和调色可以在 ChatCut 工程中调整。自动模式需要可用的人像分析模型，首次使用可能需下载。

## 核对与恢复

- errors.json 记录无法解码的文件。部分 HEIC、HDR 或特殊编码需先在副本上转成兼容格式并检查颜色。首次分析视频抽帧，长视频可自行定位重点。选段起点包含，终点取所选末帧的下一帧边界。照片云保留原比例，快闪按位置裁切。图片需检查方向及构图。
- 本地 state.json 保存选择，每次导出生成独立 cut- 目录。job.json 为定稿与区间，files.json 为合成清单，run.log 记录进度、工程及任务号，Year.mp4 是最终交付。工作目录含私人信息，禁止拿来分发。
- 仅预览失败时检查编解码及文件读取。发现已创建工程或已提交任务时，先用日志中的工程号和任务号查 ChatCut 当前状态，不盲目重复创建。未提交且依赖已修复时可重开选片台继续。更换原片后重启扫描并重新核对。出片后保留工程使用的本地媒体。
- 共享使用 SKILL.md、scripts、references 和 examples 的纯文本文件即可。切勿打包个人配置、缓存、成片或音乐。

## 从同一张照片裁两张封面

助手先查看方向正确的本地静帧，按原图像素确定两个框。手机原片有旋转标记时先按显示方向转正为 PNG。下例适用于 1920 × 1440 的原图，实际按人物位置调整。每组参数依次为宽、高、左边距、上边距，单位为像素。使用新的输出目录。

```sh
sh scripts/covers.sh "$WORK/still.png" "$WORK/covers" 1080:1440:420:0 1920:1080:0:180
```

检查 cover-3x4.png 和 cover-16x9.png。脚本仅裁切，不调用图像生成服务。用户已有定稿竖图时原样沿用，横图单独核对。若原有文字被裁掉，向用户说明。
