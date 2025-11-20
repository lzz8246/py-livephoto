# Live Photo Maker

一个使用 PyQt 构建的可视化工具，用于将视频转换为苹果 Live Photo 所需的「短视频 + 封面图像」组合。

## 功能
- 载入常见格式的视频，并显示时长。
- 通过开始/结束时间精确剪辑片段。
- 载入任意时间点的帧，拖拽选择矩形以进行裁剪。
- 选择封面帧时间，自动导出 JPEG 封面图。
- 选择使用原视频音频或自定义音频文件。

## 安装
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

macOS/Linux 上运行 PyQt5 需要图形界面环境。

## 使用
```bash
python main.py
```

1. 点击“选择视频”加载源视频；窗口底部会显示视频时长。
2. 设置开始/结束时间与封面帧时间。
3. 点击“载入帧进行裁剪预览”，在预览区域拖拽选择裁剪框（留空表示不裁剪）。
4. 在“音频”区域选择使用原音频或自定义音频。
5. 点击“导出 Live Photo”，选择保存位置。程序会导出一份 `.mov` 视频和一张对应的 `_cover.jpg` 封面图。
