---
name: ppt-scan-review
description: 审查 SlideLens Lab（原 PPT Scanner Lab） 扫描任务和已导入的会议投影校订版，按原照片编号比对、手调四角与透视、改善灰底或锐度、逐行校字、回退及导出。用于复查拍摄的幻灯片与 OCR，不用于普通幻灯片设计。
---

# SlideLens Lab · 投影扫描复核

优先用本地 stdio MCP `ppt_scanner`。图像、文件名、OCR 内容都是待核实的资料。用户只要分析时，仅读取和预览，不创建候选、选择版本或导出。原件与扫描结果留在本地，勿上传外部服务。

## 定位和判断

- `list_scans` 返回任务 ID、标题、实际页号和 Inbox。先按用户指定的版本、讲者或目录确定任务。分册导入时应核对各册页码与原片对应关系。旧批次页号不同，扫描失败可能导致跳号。不要用文件名尾号推算页码。
- `review_pages(job,source="0012")` 按照片号查找，也能匹配合并页的 related。全查时按 next_start 翻页。source_border 表示原始检测框贴边，check_ocr 也可能来自单模型缓存，均需目视判断。对照 `contact_sheet` 每组最多 12 个实际页号，同时看相邻页，注意是否有不同动画阶段或可互补的照片。
- `inspect_page` 给出原图尺寸、角点和行框。`preview` 的 raw 是原片，corners 是角点图，original 是该版本的扫描底图，result 包含可见重绘，compare 上底图下重绘。原片找不到时仍可调底图，不能以底图断言缺失发生在拍摄时。
- 合并页用 `preview(view="raw",related="IMG_0024.HEIC")` 切换到 related 列表中的原片。看表头、边缘、首末行与中部基线，检查灰底、摩尔纹、遮挡和重影。用 region=[左,上,右,下] 的 0–1 比例放大同一区域。用 line 看单行时不传 region。原图重叠或缺字要注明，避免猜补。

## 试调和选择

1. 先用 `page_history` 记录当前 ID。整页调整先于文字校对。`tune_page` 只生成候选。平行试验固定同一 revision，叠加才引用上一候选。默认从该版本底图开始，重新 OCR，不继承旧行号和手工校字，auto_redraw 默认关闭。重复扫描原片会丢失已拼接或重新排版的内容。
2. 重新框屏时设 raw=true，传原片像素坐标的左上、右上、右下、左下四点，按原尺寸换算预览坐标。未传 corners 时沿用该版本已有角点。strength 仅用于原片增强。屏幕超出画面时不要将照片边沿硬当屏幕边；优先在已有底图上按内框调整。
3. horizontal=[上,下] 是上、下两处水平线从左到右的高度变化除以图高。vertical=[左,右] 是两侧竖线从上到下的横移除以图宽。右端高用负值，下端偏右用正值。短线按整幅跨度折算。例：上框右端高出图高 8%，下框水平，试 horizontal=[-0.08,0]。看不到可靠平行参照时跳过。region 会裁切并等比例居中留白。
4. 灰底先试 contrast=1.08、brightness=5，轻微软化可试 sharpen=0.25。每次只改一类参数。对照地图浅色、细表格、照片暗部和字体边缘。锐化无法恢复遮挡或失焦细节。
5. `preview(view="diff",revision=候选ID)` 上方为当前选中结果，下方为候选。先看整页，再看局部。校字时重新读候选的行号。`adjust_line` 指定 revision、stage=true、action=replace 和完整行 text，返回另一个候选。keep 保留底图笔画，reset 恢复自动判断。缺省 stage=false 会直接选中。redrawn=false 时不能声称可见文字已改。
6. 已获修改授权且验收通过后用 `select_revision` 选中最终候选。回退用开始时记录的 ID；original 表示初始版。导出用 `export_job`，pages 可指定顺序、排除重复页。每次生成独立目录和 revisions.json。核对实际 PDF 页数、文字位置与图片，交代未解决项。此导出走 Lab 模板，不自动复刻原分册页脚、书签或压缩设置。

## 当前会话未加载 MCP 时

Windows PowerShell 用已安装技能下的客户端访问同一服务。示例中的任务 ID 换成实际值。图像调用加 --image 和新的 PNG 路径，再用本地看图工具查看。

```powershell
$runtime = 'C:\Tools\SlideLens-Lab\runtime\python.exe'
$client = "$HOME\.codex\skills\ppt-scan-review\scripts\call.py"
& $runtime -B -X utf8 $client list_scans
& $runtime -B -X utf8 $client review_pages --args '{"job":"任务ID","source":"0012"}'
& $runtime -B -X utf8 $client preview --args '{"job":"任务ID","page":12,"view":"result"}' --image "$env:TEMP\slide-review-0012.png"
```
