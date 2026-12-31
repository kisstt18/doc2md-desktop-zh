# 第三方组件与许可

本仓库提供 Doc2MD 的界面和本地转换适配代码。构建过程在使用者的电脑上获取下面的组件。仓库不包含 Python 运行时、第三方 wheel、Office 文档或打包后的应用。

| 组件 | 使用方式 | 许可与来源 |
| --- | --- | --- |
| Microsoft MarkItDown 0.1.10 | 使用 Python API 转换本地文件 | [上游许可证](https://github.com/microsoft/markitdown/blob/main/LICENSE) · [MIT 原文副本](licenses/markitdown-MIT.txt) · [包信息](https://pypi.org/project/markitdown/0.1.10/) |
| undoc 0.40.0 | 读取 Office、WPS 兼容的二进制和 Open XML 文档 | [MIT 及组件声明](https://pypi.org/project/undoc/0.40.0/)，见包内 licenses 目录 |
| python-calamine 0.12.0 | 读取 XLSB 和 OpenDocument 工作簿 | [MIT](https://pypi.org/project/python-calamine/0.12.0/) |
| striprtf 0.0.35 | 提取 RTF 正文 | [BSD-3-Clause](https://pypi.org/project/striprtf/0.0.35/) |
| dbfread 2.0.7 | 读取 DBF 表格 | [包信息](https://pypi.org/project/dbfread/2.0.7/) · [MIT 原文副本](licenses/dbfread-MIT.txt) |
| CPython 3.13.17 | Windows x64 嵌入式运行环境 | [Python 官网](https://www.python.org/downloads/release/python-31317/) · [Python 许可](https://docs.python.org/3.13/license.html) |
| pip 26.3 | 构建时安装经过校验的 wheel | [PyPI](https://pypi.org/project/pip/26.3/) · [pip 许可](https://github.com/pypa/pip/blob/main/LICENSE.txt) |
| 文档解析等依赖 | 按需安装到应用的本地目录 | [运行依赖](requirements.txt) · [测试依赖](requirements-test.txt) |

Microsoft MarkItDown 和 dbfread 的原始许可证随构建复制到 `app/engine`。Python 自身的声明位于 `app/engine/LICENSE.txt`。各依赖的元数据和随包提供的许可通常在相应的 `.dist-info` 目录中。

本项目的 MIT 授权仅适用于本项目有权授权的内容。若另行分发构建产物，请核查随包软件及其依赖各自的授权、版权声明和分发条件。Microsoft 和其他产品名仅用于说明兼容性与组件来源，相关权利归各自的权利人所有。
