![SlideLens 映页，听众举起手机拍摄老师正在讲解的投影](docs/slidelens-banner.jpg)

# SlideLens 映页

[![Tests](https://github.com/QinnShou/SlideLens/actions/workflows/tests.yml/badge.svg)](https://github.com/QinnShou/SlideLens/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**SlideLens 把手机拍下的投影照片整理成清晰的图片和可搜索的讲义。**

坐在教室侧面，拍下来的幻灯片常常歪成梯形，白底也泛着蓝光。把整组照片拖进 SlideLens，它会逐张找出屏幕、拉正画面，自动调整亮度和色彩，减轻条纹和摩尔纹。

想把一整场讲座存下来？**SlideLens Lab** 会用两个模型交叉核对识别出的文字。你可以对照原图逐页校改，再导出 PDF 或 PowerPoint。下次想找老师讲过的某个词，直接在 PDF 里搜就行。

## 处理流程

![SlideLens 从投影照片到 Scan 校正图片和 Lab 可搜索讲义的处理流程](docs/pipeline.svg)

## 实拍效果

左图的绿线标出检测到的屏幕边界，右图是校正结果。为保护隐私，部分样图裁去了下方的观众。

![数字表格校正前后，表格横平竖直，另做了宽高比微调](docs/examples/table.jpg)

![折线图校正前后，坐标轴、数据点和细网格线清晰可辨](docs/examples/chart.jpg)

![远处拍摄的目录页，校正后背景变浅，文字更清楚](docs/examples/agenda.jpg)

## 下载 Windows 便携版

| 你想做什么 | 选哪个 | 把照片拖到 |
| --- | --- | --- |
| 把投影照片变成清晰的图片 | [下载 Scan](https://github.com/QinnShou/SlideLens/releases/download/v2.0.0/SlideLens-Scan-Windows-x64.zip) | `Scan.cmd` |
| 还想搜索讲义、校对文字或导出 PowerPoint | [下载 Lab](https://github.com/QinnShou/SlideLens/releases/download/v2.0.0/SlideLens-Lab-Windows-x64.zip) | `Lab.cmd` |

**只需下载一个。** Lab 已包含 Scan。两个版本都适用于 Windows x64，解压整个文件夹就能用。处理 iPhone 的 HEIC 照片前，请先联网双击一次 `Enable-HEIC.cmd`。

可以一次拖入多张照片或整个文件夹。Scan 把图片放在 `Results`，Lab 把 PDF 和 PPTX 放在 `Jobs` 最新任务的 `export-…` 文件夹里。照片在本机处理，原件保持不变。

**用 Agent 校对**　让 Agent 阅读 [复核 Skill](skills/ppt-scan-review/SKILL.md)，按[配置示例](docs/mcp.example.toml)连接 Lab 的 MCP。然后就可以直接说：“找出歪斜或模糊的页面，调好后给我看前后对比。”

**小提示**　拍照时尽量把屏幕四角都拍进去。被挡住的字无法还原，引用姓名和数字前请核对原片。导出的 PowerPoint 中，只有成功重绘的文字可以直接编辑。

## 映页是怎么来的？

一位老师开完会带回来的 **141 张投影照片** 。打开codex，调用公开仓库处理，然后逐张检查扫描结果，哪张还歪着，哪行字看不清，就拿那张照片去拷打GPT-6.3 Astra。这么一轮轮改下来，差不多用掉了 3 轮 ChatGPT Plus 的 5 小时额度, 有了现在的SlideLens。

[使用 Lab 校对](docs/Lab.md) · [从源码运行](docs/development.md) · [更新记录](CHANGELOG.md) · [反馈问题](https://github.com/QinnShou/SlideLens/issues)
