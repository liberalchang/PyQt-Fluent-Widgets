# pip 打包与本地安装

统一在项目根目录、`.venv` 环境中操作。产物在 `dist/`（已由 `.gitignore` 忽略）。

## 1. 准备环境

```shell
python -m venv .venv
.venv\Scripts\activate
pip install -U pip setuptools wheel build twine
pip install -r requirements.txt
```

## 2. 确认版本号

打包前检查并按需修改：

| 文件 | 字段 |
| --- | --- |
| `setup.py` | `name=`（固定为 `PySide6-Fluent-Widgets-Liber`） |
| `qfluentwidgets/_version.py` | `__version__`（单一版本源，`setup.py` 与包入口共用） |

当前约定示例：`1.11.3.post4`（符合 PEP 440 且可发布至 PyPI；表示基于官方 `1.11.3` 的二次开发修订）。本包依赖配套窗口包 `PySide6-Frameless-Window-Liber==0.8.2.post1`，发布或离线安装时请一并准备两个发行包。

> 注意：PyPI 不接受 `1.11.3-liber.1`（非标准）或 `1.11.3+liber.1`（local version）。

## 3. 构建分发包

推荐使用 `build`（PEP 517）：

```shell
# 在项目根目录（Windows 下建议带 --sdist --wheel，避免 build-via-sdist 触发 KaTeX 字体路径过长）
python -m build --sdist --wheel
```

等价的旧写法（仍可用）：

```shell
python setup.py sdist bdist_wheel
```

成功后 `dist/` 下会有：

- `pyside6_fluent_widgets_liber-<version>.tar.gz`（源码包 sdist）
- `pyside6_fluent_widgets_liber-<version>-py3-none-any.whl`（wheel）

## 4. 本地安装验证

从刚打好的包安装（不要用已安装的 editable 混测时，可先卸载）：

```shell
pip uninstall -y PySide6-Fluent-Widgets PySide6-Fluent-Widgets-Liber
pip install dist\pyside6_fluent_widgets_liber-*-py3-none-any.whl
```

完整版 extras：

```shell
pip install "dist\pyside6_fluent_widgets_liber-*-py3-none-any.whl[full]"
```

开发期也可直接可编辑安装，无需每次打包：

```shell
pip install -e .
# 或
pip install -e ".[full]"
```

验证：

```shell
python -c "import qfluentwidgets as q; print(q.__version__)"
cd examples\gallery
python demo.py
```

## 5. 发布到 PyPI（可选）

先做检查，再上传。测试通道建议先走 TestPyPI：

```shell
twine check dist\*
twine upload --repository testpypi dist\*
# 确认无误后再：
# twine upload dist\*
```

上传正式 PyPI 前请确认包名、版本未被占用，且许可证/元数据正确。

## 6. 常用清理

```shell
rmdir /s /q build dist
rmdir /s /q PySide6_Fluent_Widgets_Liber.egg-info
```

PowerShell：

```powershell
Remove-Item -Recurse -Force build, dist, *.egg-info -ErrorAction SilentlyContinue
```
