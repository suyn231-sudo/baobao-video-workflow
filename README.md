# 宝宝的视频工作流

你说想讲什么，AI 跟你核事实、改稿、排镜头；录音和素材到位后，本机工具负责对齐、剪辑、合成和检查。

**先看 [8 秒有声样片](sample/preview.mp4)** · [它是怎样剪出来的](sample/制作单.txt) · [直接换自己的素材](docs/工坊.md)

## 给 AI 一句话

把这个文件夹交给能读本地文件的 AI，再告诉它：

> 先读 AGENTS.md。我想让［谁］看完后［记住什么］。手头有［原稿、录音或素材］。保留［不想动的部分］，这次做到［交付物］。没有授权就不付费、不发布。

只用文字工具也可以从 [选题、改稿与分镜提示](docs/提示与分线.md) 开始。**你定观点、剪点与验收；AI 负责查证、提案和执行授权修改。** 录音、素材权利与真实观看仍要有人把关。

## 从零跑一次

Windows 下安装 [Git](https://git-scm.com/downloads)、[Python 3.11](https://www.python.org/downloads/)、[Node.js 24 LTS](https://nodejs.org/) 和带 ffprobe、libass、libx264 的 [FFmpeg 完整版](https://ffmpeg.org/download.html)。用支持硬链接的本地目录和中文字体。PowerShell 依次执行（已下载并打开项目目录可跳过前两行）：

~~~powershell
git clone https://github.com/suyn231-sudo/baobao-video-workflow.git
cd baobao-video-workflow
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci
npm.cmd run browser
.\.venv\Scripts\python.exe -X utf8 tools/demo.py
~~~

首次安装需要联网下载依赖和渲染浏览器。样片无需账号、API 或语音模型，从自绘动画和程序音效生成，**没有使用真人配音**。重跑请给新目录，例如在最后一行末尾加 `out/second`。

- 到 `out/demo/delivery` 看原画、批注预览、章节、接缝图和检测结果。上一级有三种封面、字幕、剪辑表和缓存记录。
- 打开 `npm.cmd run studio` 改动画层；或[只改第二句](docs/工坊.md#1-先试一处局改)。[实跑记录](sample/evidence.json)：480 帧里仅第 150–293 帧变化，另两段复用，结果与冷缓存全渲一致。
- [真人口播、透明角色、混音和局改](docs/工坊.md) · [制作 AI](.agents/skills/video-production/SKILL.md) · [审片 AI](.agents/skills/video-review/SKILL.md) · [项目表单](templates)

原创内容采用 [CC BY-NC-SA 4.0](LICENSE)，署名 [suyn231-sudo](https://github.com/suyn231-sudo/baobao-video-workflow)，仅限非商业使用，改编分享须注明修改并相同方式共享。[外部工具和素材各有许可](THIRD_PARTY.md)。
