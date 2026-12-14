## 本地文字模式

在现有依赖上安装 rapidocr-onnxruntime==1.4.4，使用 Windows 微软雅黑。首次安装后模型随包保存在本地。运行 `python src/slidelens.py photo.jpg --text-mode v3 -o scan-v3`，切换 V4 时将两处 v3 改为 v4。两个模式沿用 16:9，输出目录分开。同名结果再次运行会覆盖。

- V3 使用 --text-mode v3，仅在 OCR 框内提高笔画对比度。
- V4 使用 --text-mode v4，在 V3 上挑选浅底文字重绘。含阿拉伯数字、百分号、低置信度、复读不一致或版面不适合的行保留 V3。复读使用同一模型，仍可能误识别。
- 同名 JSON 记录文字、坐标、置信度、操作及跳过原因。enhanced 表示增强，redrawn 表示自动重绘，verified 表示按校对文本重绘。校对文件包含报告的 sha256 及 lines 对象，键用逗号连接 box 的四个整数，值为核对后的整行文字。用 --verified 指定校对文件时仅处理单张 V4，仍检查版面。校对文件只适用于相同扫描结果和框坐标。
