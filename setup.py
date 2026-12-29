import ast
from pathlib import Path

import setuptools


def _read_version() -> str:
    """Read package version statically without importing qfluentwidgets or Qt."""
    version_file = Path(__file__).resolve().parent / 'qfluentwidgets' / '_version.py'
    tree = ast.parse(version_file.read_text(encoding='utf-8'), filename=str(version_file))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == '__version__':
                    value = ast.literal_eval(node.value)
                    if isinstance(value, str) and value.strip():
                        return value.strip()
    raise RuntimeError(f"Cannot read __version__ statically from {version_file}")


with open('README.md', encoding='utf-8') as f:
    long_description = f.read()

setuptools.setup(
    name="PySide6-Fluent-Widgets-Liber",
    version=_read_version(),
    keywords="pyside6 fluent widgets",
    author="liber",
    author_email="changxianglong@outlook.com",
    description="A fluent design widgets library based on PySide6 (liber fork)",
    long_description=long_description,
    long_description_content_type='text/markdown',
    license="GPLv3",
    python_requires=">=3.9",
    url="https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6",
    packages=setuptools.find_packages(),
    package_data={
        "qfluentwidgets": [
            "py.typed",
        ],
        "qfluentwidgets.components.chat_web": [
            "web/*.html",
            "web/*.css",
            "web/*.js",
            "web/vendor/*.js",
            "web/vendor/*.css",
            "web/vendor/katex/*.js",
            "web/vendor/katex/*.css",
            "web/vendor/katex/fonts/*",
        ],
    },
    include_package_data=True,
    install_requires=[
        "PySide6>=6.5.0",
        "PySide6-Frameless-Window-Liber>=0.8.2.post1,<0.9.0",
        "darkdetect",
    ],
    extras_require = {
        'full': ['scipy', 'pillow', 'colorthief', 'PySide6-Addons', 'vispy>=0.9.0', 'numpy>=1.20.0', 'PyOpenGL>=3.1.0']
    },
    classifiers=[
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.9',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
        'Programming Language :: Python :: 3.12',
        'License :: OSI Approved :: GNU General Public License v3 (GPLv3)',
        'Operating System :: OS Independent'
    ],
    project_urls={
        'Documentation': 'https://qfluentwidgets.com/',
        'Source Code': 'https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6',
        'Bug Tracker': 'https://github.com/liberalchang/PyQt-Fluent-Widgets/issues',
    }
)
