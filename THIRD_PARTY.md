# 外部工具与素材

项目只提供自有实现、安装描述和公开样片。依赖须分别取得，原许可证不变；安装依赖不使其归入本仓库的非商业许可，本仓库的限制也不会因工具允许商用而解除。

- [Remotion](https://www.remotion.dev/docs/license) 与 @remotion/cli 4.0.530 使用专有分级许可，个人可按免费条款使用，组织先核对资格与用途。预览与渲染按需下载 [Chrome Headless Shell](https://www.remotion.dev/docs/chromium-flags)，浏览器按其自身许可使用。本仓库不附其程序或源码。
- [React 与 React DOM](https://github.com/facebook/react/blob/main/LICENSE)（MIT）、[@types/react](https://www.npmjs.com/package/@types/react)（MIT）、[TypeScript](https://github.com/microsoft/TypeScript/blob/main/LICENSE.txt)（Apache-2.0）；间接依赖以 package-lock.json 与安装包许可为准。
- [Python](https://www.python.org/downloads/)（PSF）、[NumPy](https://numpy.org/doc/stable/license.html)（BSD 等）、[Pillow](https://pillow.readthedocs.io/en/stable/about.html#license)（HPND）、选装 [faster-whisper](https://github.com/SYSTRAN/faster-whisper)（MIT）。模型权重另行取得并核对使用条款，仓库不提供模型。
- [FFmpeg / ffprobe](https://ffmpeg.org/legal.html) 许可取决于编译选项，含 libx264 的构建涉及 GPL。需要 libass、drawtext、loudnorm、libx264、AAC 和 PNG 等功能。自行安装，不打包二进制。
- 示例用本机中文字体渲染字形；不分发字体文件。缺字可自行安装 [思源黑体](https://github.com/adobe-fonts/source-han-sans)（OFL-1.1），并在 src/kit/base.ts 与 tools/cut.py 换字体族名。独立校验夹具会在自己的临时工作目录使用系统 Arial 或 DejaVu Sans，不分发该目录。
- 样片使用本项目自绘 SVG 和数学生成的音符、效果音。未打包历史成片、平台资料、第三方截图、音乐、商业字体、真人音轨、形象或角色模型；请换成自有或另获许可的素材。公开链接和署名不能代替许可。
