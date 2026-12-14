# 从源码运行 SlideLens

## 工作原理

基础模式分两步处理照片。扫描模式还可依据文字和表格线复核透视、抑制屏幕纹理，并对文字做局部增强。详见[文字模式](text-modes.md)。

1. 从缩小后的图像中分割高亮、偏冷或中性的投影区域，结合凸包和长直线寻找四边形边界，再通过单应性变换拉正。
2. 拉正后先沿水平方向平滑掉文字等局部结构，然后从竖直方向提取周期性 RGB 偏移并反向补偿。与整图模糊相比，这种方式更有利于保留文字和图表细节。

## 环境要求

- Python 3.10 或更高版本
- NumPy
- OpenCV
- HEIC/HEIF 还需要以下任意一种：
  - `pillow-heif`
  - ImageMagick（macOS 可执行 `brew install imagemagick`）

安装基础依赖：

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

如需通过 Python 直接读取 HEIC：

```bash
python3 -m pip install pillow-heif
```

## 快速开始

本仓库提供源码。`packaging/windows/` 中的 `Scan.cmd` 和 `Lab.cmd` 是便携版启动器，依赖打包后的 `runtime` 和 `app` 目录。从源码启动请使用下列 Python 命令。

### Windows 扫描与复核

在仓库根目录使用 Python 3.12。批量扫描会在仓库的上一级目录生成 `Results`，Lab 在同一级生成 `Jobs`。请选用独立工作目录，避免将不同项目的照片混在一起。

```powershell
python -m pip install -r requirements.txt rapidocr-onnxruntime==1.4.4
python src/batch_scan.py "C:\Photos\Slides"
```

Lab 使用第二个识别模型复核文字。下面的命令只从旧版 wheel 提取模型，保留已安装的识别引擎。

```powershell
python -m pip install reportlab python-pptx mcp pywin32
python -m pip download --no-deps --only-binary=:all: rapidocr-onnxruntime==1.2.3 -d .models
python -c "from pathlib import Path; from zipfile import ZipFile; z=ZipFile(next(Path('.models').glob('rapidocr_onnxruntime-1.2.3-*.whl'))); Path('src/rec3.onnx').write_bytes(z.read('rapidocr_onnxruntime/models/ch_PP-OCRv3_rec_infer.onnx'))"
python src/lab_run.py "C:\Photos\Slides"
```

接入 MCP 时将 [示例配置](mcp.example.toml) 中的解释器和服务脚本分别替换为环境中的 Python 和本仓库的 `src/lab_mcp.py` 绝对路径。详见 [Lab 使用说明](Lab.md)。便携版打包脚本 `packaging/build_portable.py` 依赖预先准备好的 Windows 运行环境、依赖目录和模型缓存。

### 图形界面

安装依赖后启动：

```bash
python3 src/slidelens_gui.py
```

可以直接把一张或多张图片拖入窗口，也可以点击“选择图片”。点击“开始处理”后，程序会在第一张图片所在目录自动新建 `corrected/` 文件夹，并把这一批结果写入其中。界面提供：

- 16:9、4:3 和自动比例
- `0` 到 `1.5` 的去频闪强度
- 可选的角点检查图
- 进度和单张失败提示
- 完成后直接打开输出文件夹

拖拽由 TkinterDnD 提供，支持 Windows 与 macOS；即使拖拽组件加载失败，文件选择按钮仍可使用。

### 命令行

处理当前文件夹中的全部支持图片：

```bash
python3 src/slidelens.py
```

处理指定图片：

```bash
python3 src/slidelens.py IMG_4287.HEIC
```

输出默认写入当前目录的 `corrected/`。

第一次处理某种拍摄构图时，建议保存角点检测图：

```bash
python3 src/slidelens.py IMG_4287.HEIC --debug
```

检查 `corrected/IMG_4287_corners.jpg` 中的绿色四边形是否贴合 PPT 边界。

## 常用参数

增强或减弱频闪抑制：

```bash
python3 src/slidelens.py photo.jpg --flicker-strength 1.2
python3 src/slidelens.py photo.jpg --flicker-strength 0.7
```

关闭频闪抑制，只做透视矫正：

```bash
python3 src/slidelens.py photo.jpg --flicker-strength 0
```

处理 4:3 PPT，或不强制宽高比：

```bash
python3 src/slidelens.py photo.jpg --aspect 4:3
python3 src/slidelens.py photo.jpg --aspect auto
```

自动检测失败时，按左上、右上、右下、左下的顺序指定原图像素坐标：

```bash
python3 src/slidelens.py photo.jpg \
  --corners "420,600;5100,850;5250,3500;360,3650"
```

查看全部参数：

```bash
python3 src/slidelens.py --help
```

更完整的中文说明见 [`docs/使用说明.md`](%E4%BD%BF%E7%94%A8%E8%AF%B4%E6%98%8E.md)。

## 局限性

- PPT 四边严重遮挡、过曝或超出照片时，自动检测可能失败，可使用 `--corners`。
- 算法主要针对水平滚动快门条纹；局部摩尔纹、严重失焦和已经丢失的高光细节无法完全恢复。
- 不同投影设备的条纹周期不同，可通过 `--band-sigma` 在通常的 `8` 到 `25` 范围内调节。

## 隐私与示例图片

仓库默认忽略常见图片格式、`corrected/` 和角点调试图，避免误提交会议内容或参会人员照片。若需要发布示例，请先确认图片不含敏感信息，再使用 `git add -f` 明确添加。

## 开发与测试

从仓库根目录运行。PowerShell 下先执行 `$env:PYTHONPATH = "src"`，再运行 `python -m unittest discover -s tests -v`。下面是 Bash 命令。

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
python3 -m compileall -q src packaging
```
