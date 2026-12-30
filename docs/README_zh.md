<p align="center">
  <img width="18%" align="center" src="https://raw.githubusercontent.com/zhiyiYo/PyQt-Fluent-Widgets/master/docs/source/_static/logo.png" alt="logo">
</p>
  <h1 align="center">
  PySide6-Fluent-Kit
</h1>
<p align="center">
  基于 PySide6 的 Fluent Design 风格组件库（独立发行名 `PySide6-Fluent-Kit`，导入名 `fluentkit`）
</p>


<div align="center">

[![Version](https://img.shields.io/pypi/v/PySide6-Fluent-Kit?color=%2334D058&label=Version)](https://pypi.org/project/PySide6-Fluent-Kit/)
[![GPLv3](https://img.shields.io/badge/License-GPLv3-blue?color=#4ec820)](../LICENSE)
[![Platform Win32 | Linux | macOS](https://img.shields.io/badge/Platform-Win32%20|%20Linux%20|%20macOS-blue?color=#4ec820)]()

</div>

<p align="center">
<a href="../README.en.md">English</a> | 简体中文 | <a href="https://liberalchang.github.io/PySide6-Fluent-Kit/">在线文档</a>
</p>

![Interface](https://raw.githubusercontent.com/zhiyiYo/PyQt-Fluent-Widgets/master/docs/source/_static/Interface.jpg)


## 安装📥
### 方式一：PyPI 安装
安装轻量版 (亚克力组件不可用)：
```shell
pip install PySide6-Fluent-Kit==2.0.2 -i https://pypi.org/simple/
```
安装完整版：
```shell
pip install "PySide6-Fluent-Kit[full]==2.0.2" -i https://pypi.org/simple/
```

### 方式二：本地源码安装
```shell
git clone -b PySide6 https://github.com/liberalchang/PySide6-Frameless-Kit.git
git clone -b PySide6 https://github.com/liberalchang/PySide6-Fluent-Kit.git
cd PySide6-Fluent-Kit
python -m venv .venv
.venv\Scripts\activate
pip install -U pip
pip install -e ../PySide6-Frameless-Kit
pip install -r requirements.txt
pip install -e .
# 完整版：
# pip install -e ".[full]"
```

> [!TIP]
> 自干净修订版 `PySide6-Fluent-Kit==2.0.1` 与 `PySide6-Frameless-Kit==1.0.1` 起，导入包名分别为 `fluentkit` 与 `framelesskit`，无旧包名兼容垫片，可与上游 `PySide6-Fluent-Widgets`（导入名 `qfluentwidgets`）安全共存。
> 若此前误装了首版 `2.0.0` / `1.0.0`，请先执行 `pip uninstall -y PySide6-Fluent-Kit PySide6-Frameless-Kit` 再安装 `2.0.2` + `1.0.2`；若同环境安装了上游 `PySide6-Fluent-Widgets`，请再执行 `pip install --force-reinstall PySide6-Fluent-Widgets` 核对恢复上游文件。


## 运行示例▶️
```shell
python -B examples/liber_gallery/main.py
```

## 在线文档📕
请查阅 [PySide6-Fluent-Kit 在线文档](https://liberalchang.github.io/PySide6-Fluent-Kit/) 👈

## 许可证📄
PySide6-Fluent-Kit 非商业用途遵循 [GPLv3](../LICENSE) 许可证。
Originally derived from zhiyiYo/PyQt-Fluent-Widgets (GPLv3).

## 问题反馈💡
如果在使用过程中遇到问题，请先查阅官网文档与本仓库 README。若确认问题为**本二次开发分支**的 bug，请将操作系统信息、组件库版本、最小复现代码和复现步骤发送至 [changxianglong@outlook.com](mailto:changxianglong@outlook.com)，或到 GitHub 提 Issue：https://github.com/liberalchang/PySide6-Fluent-Kit/issues 。

> 本说明文档聚焦 `PySide6-Fluent-Kit`；上游原始项目信息请见 [README.md](../README.md) 底部归属致谢。

## 参考
* [**Windows design**: Design guidelines and toolkits for creating native app experiences](https://learn.microsoft.com/zh-cn/windows/apps/design/)
* [**Microsoft/WinUI-Gallery**: An app demonstrates the controls available in WinUI and the Fluent Design System](https://github.com/microsoft/WinUI-Gallery)

