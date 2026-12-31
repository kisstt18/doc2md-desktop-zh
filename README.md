# Doc2MD Desktop 中文版

把 WPS 文字、表格、演示，Word、Excel、PowerPoint 或 PDF 文件拖进同一个窗口，批量生成 UTF-8 Markdown。旧版 `.doc`、`.xls`、`.ppt` 可直接拖入。转换完成后，可以查看源文、复制内容或在资源管理器中定位文件。

这是一个独立开发的 Windows 中文桌面应用，使用 [Microsoft MarkItDown](https://github.com/microsoft/markitdown)、[undoc](https://github.com/iyulab/undoc) 等本地解析组件。转换时无需安装或启动 Office、WPS 或 LibreOffice。

![Doc2MD 文件拖放区、保存位置与开始转换按钮](docs/main.png)

## 第一次运行

在 Windows 10 或 11 的 x64 电脑上使用 .NET Framework 4.8 和 PowerShell。已在 PowerShell 7 的 STA 会话中测试。首次构建需要联网，无需预装 Python、Visual Studio 或配置 API 密钥。

下载并解压 [源码 ZIP](https://github.com/kisstt18/doc2md-desktop-zh/archive/refs/heads/main.zip)，在能看到 `build.ps1` 的文件夹中打开 PowerShell，然后运行

```powershell
.\build.ps1
.\app\Doc2MD.exe
```

也可以用 Git 获取源码。

```powershell
git clone https://github.com/kisstt18/doc2md-desktop-zh.git
cd doc2md-desktop-zh
.\build.ps1
```

首次构建会从 Python 官网和 PyPI 获取独立运行环境及所需依赖，核对 SHA-256 后保存在项目目录中。脚本使用 Windows 自带的 .NET Framework 编译器。构建完成后，双击 `app\Doc2MD.exe` 即可再次启动。请保留旁边的 `engine` 文件夹。

## 转换一批文件

1. 将文件拖入窗口，或按 **Ctrl + O** 多选。重复路径只加入一次。若有文件被跳过，左下角会标出重复项、不支持的后缀或无法读取的项目，可悬停查看完整提示。
2. 默认随每份原文件保存。点 **更改位置** 可将结果集中到同一个文件夹。
3. 点 **开始转换**。例如处理 `报告.pdf` 和 `报告.docx`，结果会依次保存为 `报告.md`、`报告 (1).md`。已有的文件不会被覆盖。
4. 点 **预览** 查看 Markdown 源文。文件较长时，预览和复制限于前 12 万个字符，磁盘上的结果保持完整。

单个文件出错不会中断整批任务。点 **原因** 查看提示，解决问题后可只重试失败项。清空列表仅移除记录，不会删除磁盘文件。

## CPU 与内存

- **CPU 上限** 在窗口右下角。转换前可以选择 10%、20%（默认）、30%、50% 或“不限制”。更低的上限可能延长转换时间。更改档位会关闭待机引擎，新设置从下一批开始生效。程序在 `%LOCALAPPDATA%\Doc2MD\cpu-limit.txt` 记住选择。
- **空闲 60 秒自动释放**。从整批转换结束时开始计时。期间再次转换会重新计时，正在转换的文件不会因计时被中断。引擎退出后，右上角显示“内存已释放”，仍可预览和复制结果。下一次转换会自动启动引擎，可能多等几秒。

CPU 百分比针对当前窗口的转换引擎。多个窗口各自限额，界面和其他应用的占用另计。程序将可用的逻辑处理器数量按比例向下取整，例如 20 个逻辑处理器的电脑在 20% 档最多使用 4 个。额度不足一个逻辑处理器，或无法使用处理器亲和性时，改用 Windows 作业对象限制 CPU 时间。短时采样值可能有波动。若 Windows 拒绝应用上限，程序会提示原因并停止该项转换。

## 格式和限制

| 类型 | 可选文件 |
| --- | --- |
| Word 与 WPS 文字 | DOC、DOCX、DOCM、DOT、DOTX、DOTM、WPS、WPT、WPSX、RTF、ODT、OTT、FODT、UOT、UOF |
| Excel 与 WPS 表格 | XLS、XLSX、XLSM、XLSB、XLT、XLTX、XLTM、XLA、XLAM、XLW、XLM、ET、ETT、ETX、ODS、OTS、FODS、UOS |
| 表格数据 | CSV、TSV、PRN、DIF、SLK、SYLK、DBF |
| PowerPoint 与 WPS 演示 | PPT、PPTX、PPTM、POT、POTX、POTM、PPS、PPSX、PPSM、PPA、PPAM、DPS、DPT、DPSX、WPP、ODP、OTP、FODP、UOP、THMX |
| 版式文档 | PDF、XPS、OXPS、OFD |
| 网页、邮件与文本 | HTML、HTM、MHT、MHTML、TXT、JSON、XML、EPUB、MSG、OFT、EML、IPYNB |
| 导出图片（引用原图） | PNG、JPG、JPEG、GIF、TIF、TIFF、BMP、DIB、EMF、WMF、SVG、WEBP |
| 导出视频（链接原文件） | MP4、WMV、MOV、M4V、AVI |

- 支持的后缀不区分大小写。程序按文档实际内容解析兼容的二进制或 Open XML 文件，也可读取用 DOC、XLS 后缀保存的富文本、网页和 Office XML。修改后缀不能修复损坏的文件。
- TXT 保留缩进和空行。用制表符分列的数据请保存为 TSV。EML 提取主邮件正文，跳过附件中的转发邮件。普通 XML 保留原文，已识别的 Office XML 会提取正文和表格。
- 解析 XML 表格时，程序会按重复次数展开单元格和非空行。单个表格最多支持 16,384 列、1,048,576 行、补齐后 400 万个单元格和 3,200 万个文本字符。超出限制时该文件会报错，请先拆分表格。
- 模板和加载项仅提取可读的文档内容，不执行宏。THMX 提取主题配色和字体。加密文档需先解锁。没有可提取文字的文档会提示失败，后续文件继续转换。
- 图片和视频生成指向原文件的 Markdown 引用，SVG 还会提取文字。请保留原文件的位置。图片和扫描件中的文字需先做 OCR。复杂表格、公式和分栏顺序建议人工复核。
- 界面调用本地文件转换接口，关闭第三方插件，未接入云端 OCR 或大模型。请处理来源可信的文档。选择网络盘或同步目录时，文件仍会按该位置的设置读写或同步。

## 开发与测试

```powershell
.\build.ps1 -Test
```

测试在本机生成 Word 97 二进制文档、XLSB 工作簿、模板、放映文件和其他格式的样例，检查中文内容、重名保护、错误提示和失败后继续转换。窗口测试还会检查单独拖入 DOC、混合拖放、预览、取消、恢复、移除、重试、CPU 档位保存和引擎自动释放。窗口测试使用独立的设置文件，并将空闲等待缩短到 2 秒。测试产物留在 `tests` 中，Git 会忽略它们。

| 位置 | 用途 |
| --- | --- |
| [src](src) | C# 与 WPF 窗口、文件队列、预览和子进程通信 |
| [CpuBudget.cs](src/CpuBudget.cs) 与 [Resources.cs](src/Resources.cs) | 转换进程的 CPU 限制、档位设置和空闲计时 |
| [engine/formats.json](engine/formats.json) | 拖放、文件选择器、帮助和引擎共用的格式与解析方式 |
| [engine](engine) | 逐行接收任务，解析办公文档、表格、网页和版式文档并写入结果 |
| [build.ps1](build.ps1) | 下载并校验运行环境、安装依赖和编译窗口 |
| [requirements.txt](requirements.txt) | 适用于 CPython 3.13 和 Windows x64 的依赖及校验值 |
| [tests](tests) | 样例生成器、转换测试和窗口测试 |

## 许可

本仓库的原创代码和界面采用 [MIT 许可证](LICENSE)。MarkItDown 的版权归 Microsoft Corporation 所有，原始版权与许可声明见 [MarkItDown MIT](licenses/markitdown-MIT.txt)。其他依赖各有许可，详见 [第三方说明](THIRD_PARTY_NOTICES.md)。
