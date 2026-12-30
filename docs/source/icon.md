## Icon
Many widgets need icons, if you want PySide6-Fluent-Kit change your icons automatically when the theme changes, then you can inherit `FluentIconBase` and overide `path()` method. Here is an example:

```python
from enum import Enum

from fluentkit import getIconColor, Theme, FluentIconBase


class MyFluentIcon(FluentIconBase, Enum):
    """ Custom icons """

    ADD = "Add"
    CUT = "Cut"
    COPY = "Copy"

    def path(self, theme=Theme.AUTO):
        return f':/icons/{self.value}_{getIconColor(theme)}.svg'
```