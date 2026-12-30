# coding:utf-8
import json
from copy import deepcopy
from enum import Enum
from pathlib import Path
from typing import Any, Iterable, List, Optional, Type, Union

import darkdetect
from PySide6.QtCore import QObject, Qt, Signal, qVersion
from PySide6.QtGui import QColor

from .exception_handler import exceptionHandler


# ALERT = ""
ALERT = ""


class Theme(Enum):
    """ Theme enumeration """

    LIGHT = "Light"
    DARK = "Dark"
    AUTO = "Auto"


class WindowEffect(Enum):
    """ Window effect enumeration """
    MICA = "Mica"
    ACRYLIC = "Acrylic"
    DISABLE = "Disable"


_WINDOW_MATERIAL_OPTIONS = (
    "auto",
    "solid",
    "mica",
    "mica_alt",
    "acrylic",
    "high_contrast",
)


def _windowEffectToMaterialName(effect: WindowEffect) -> str:
    """Map legacy WindowEffect enum to canonical material mode string."""
    if effect == WindowEffect.MICA:
        return "mica"
    if effect == WindowEffect.ACRYLIC:
        return "acrylic"
    return "solid"


def _materialNameToWindowEffect(name: str) -> WindowEffect:
    """Mirror canonical material mode string to legacy WindowEffect enum."""
    low = str(name or "").strip().lower()
    if low == "acrylic":
        return WindowEffect.ACRYLIC
    if low in ("solid", "high_contrast", "disable", "none"):
        return WindowEffect.DISABLE
    # auto / mica / mica_alt mirror to legacy Mica
    return WindowEffect.MICA


class ConfigValidator:
    """ Config validator """

    def validate(self, value):
        """ Verify whether the value is legal """
        return True

    def correct(self, value):
        """ correct illegal value """
        return value


class RangeValidator(ConfigValidator):
    """ Range validator """

    def __init__(self, min: Any, max: Any) -> None:
        self.min = min
        self.max = max
        self.range = (min, max)

    def validate(self, value):
        return self.min <= value <= self.max

    def correct(self, value):
        return min(max(self.min, value), self.max)


class OptionsValidator(ConfigValidator):
    """ Options validator """

    def __init__(self, options: Union[Iterable[Any], Enum]) -> None:
        if not options:
            raise ValueError("The `options` can't be empty.")

        if isinstance(options, Enum):
            options = options._member_map_.values()

        self.options = list(options)

    def validate(self, value):
        return value in self.options

    def correct(self, value):
        return value if self.validate(value) else self.options[0]


class BoolValidator(OptionsValidator):
    """ Boolean validator """

    def __init__(self) -> None:
        super().__init__([True, False])


class FolderValidator(ConfigValidator):
    """ Folder validator """

    def validate(self, value):
        return Path(value).exists()

    def correct(self, value):
        path = Path(value)
        path.mkdir(exist_ok=True, parents=True)
        return str(path.absolute()).replace("\\", "/")


class FolderListValidator(ConfigValidator):
    """ Folder list validator """

    def validate(self, value):
        return all(Path(i).exists() for i in value)

    def correct(self, value: List[str]):
        folders = []
        for folder in value:
            path = Path(folder)
            if path.exists():
                folders.append(str(path.absolute()).replace("\\", "/"))

        return folders


class ColorValidator(ConfigValidator):
    """ RGB color validator """

    def __init__(self, default: Union[QColor, Qt.GlobalColor, str]) -> None:
        self.default = QColor(default)

    def validate(self, color):
        try:
            return QColor(color).isValid()
        except:  # noqa: E722
            return False

    def correct(self, value):
        return QColor(value) if self.validate(value) else self.default


class ConfigSerializer:
    """ Config serializer """

    def serialize(self, value):
        """ serialize config value """
        return value

    def deserialize(self, value):
        """ deserialize config from config file's value """
        return value


class EnumSerializer(ConfigSerializer):
    """ enumeration class serializer """

    def __init__(self, enumClass: Type[Enum]) -> None:
        self.enumClass = enumClass

    def serialize(self, value):
        return value.value

    def deserialize(self, value):
        return self.enumClass(value)


class ColorSerializer(ConfigSerializer):
    """ QColor serializer """

    def serialize(self, value: QColor):
        return value.name(QColor.HexArgb)

    def deserialize(self, value):
        if isinstance(value, list):
            return QColor(*value)

        return QColor(value)


class _MaterialModeSerializer(ConfigSerializer):
    """Serializer accepting canonical material strings or MaterialMode enums."""

    def serialize(self, value):
        if isinstance(value, Enum):
            return str(value.value).lower()
        return str(value).lower()

    def deserialize(self, value):
        if isinstance(value, Enum):
            return str(value.value).lower()
        return str(value).strip().lower()


class ConfigItem(QObject):
    """ Config item """

    valueChanged = Signal(object)

    def __init__(
        self,
        group: str,
        name: str,
        default: Any,
        validator: Optional[ConfigValidator] = None,
        serializer: Optional[ConfigSerializer] = None,
        restart: bool = False,
    ) -> None:
        """
        Parameters
        ----------
        group: str
            config group name

        name: str
            config item name, can be empty

        default:
            default value

        options: list
            options value

        serializer: ConfigSerializer
            config serializer

        restart: bool
            whether to restart the application after updating value
        """
        super().__init__()
        self.group = group
        self.name = name
        self.validator = validator or ConfigValidator()
        self.serializer = serializer or ConfigSerializer()
        self.__value = default
        self.value = default
        self.restart = restart
        self.defaultValue = self.validator.correct(default)

    @property
    def value(self):
        """ get the value of config item """
        return self.__value

    @value.setter
    def value(self, v):
        v = self.validator.correct(v)
        ov = self.__value
        self.__value = v
        if ov != v:
            self.valueChanged.emit(v)

    @property
    def key(self):
        """ get the config key separated by `.` """
        return self.group+"."+self.name if self.name else self.group

    def __str__(self):
        return f'{self.__class__.__name__}[value={self.value}]'

    def serialize(self):
        return self.serializer.serialize(self.value)

    def deserializeFrom(self, value):
        self.value = self.serializer.deserialize(value)


class RangeConfigItem(ConfigItem):
    """ Config item of range """

    @property
    def range(self):
        """ get the available range of config """
        return self.validator.range

    def __str__(self):
        return f'{self.__class__.__name__}[range={self.range}, value={self.value}]'


class OptionsConfigItem(ConfigItem):
    """ Config item with options """

    @property
    def options(self):
        return self.validator.options

    def __str__(self):
        return f'{self.__class__.__name__}[options={self.options}, value={self.value}]'


class ColorConfigItem(ConfigItem):
    """ Color config item """

    def __init__(
        self,
        group: str,
        name: str,
        default: Union[QColor, Qt.GlobalColor, str],
        restart: bool = False,
    ) -> None:
        super().__init__(group, name, QColor(default), ColorValidator(default),
                         ColorSerializer(), restart)

    def __str__(self):
        return f'{self.__class__.__name__}[value={self.value.name()}]'


class QConfig(QObject):
    """ Config of app """

    LEGACY_GROUP = "QFluentWidgets"
    CURRENT_GROUP = "FluentKit"

    appRestartSig = Signal()
    themeChanged = Signal(Theme)
    themeChangedFinished = Signal()
    themeColorChanged = Signal(QColor)
    windowEffectChanged = Signal(object)
    windowMaterialChanged = Signal(str)

    themeMode = OptionsConfigItem(
        "FluentKit", "ThemeMode", Theme.LIGHT, OptionsValidator(Theme), EnumSerializer(Theme))
    themeColor = ColorConfigItem("FluentKit", "ThemeColor", '#009faa')
    fontFamilies = ConfigItem("FluentKit", "FontFamilies", ['Segoe UI', 'Microsoft YaHei', 'PingFang SC'])
    windowEffect = OptionsConfigItem(
        "FluentKit", "WindowEffect", WindowEffect.MICA, OptionsValidator(WindowEffect), EnumSerializer(WindowEffect), restart=True)
    windowMaterial = OptionsConfigItem(
        "FluentKit", "WindowMaterial", "auto", OptionsValidator(_WINDOW_MATERIAL_OPTIONS), _MaterialModeSerializer(), restart=False)

    def __init__(self) -> None:
        super().__init__()
        self.file = Path("config/config.json")
        self._theme = Theme.LIGHT
        self._cfg = self
        self._forwardedThemeColorCfg = None
        self._windowMaterialExplicit = False
        self._pendingLegacyBackup = False
        self._migratedLegacyKeys = ()

    def hasExplicitWindowMaterial(self) -> bool:
        """Return True if WindowMaterial was explicitly loaded from config or set."""
        return bool(getattr(self._cfg, "_windowMaterialExplicit", False))

    def hasPendingLegacyMigration(self) -> bool:
        """Return True if legacy QFluentWidgets keys were loaded and await save/backup."""
        return bool(getattr(self._cfg, "_pendingLegacyBackup", False))

    def backupLegacyConfig(self) -> Optional[Path]:
        """Create a one-time backup of the current config file before overwriting legacy settings."""
        cfg_file = Path(self._cfg.file)
        if not cfg_file.is_file():
            return None
        backup_path = cfg_file.with_name(f"{cfg_file.name}.legacy-backup")
        if backup_path.exists():
            if backup_path.is_dir():
                raise IsADirectoryError(
                    f"Legacy config backup path is occupied by a directory: {backup_path}"
                )
            if not backup_path.is_file():
                raise OSError(
                    f"Legacy config backup path exists and is not a regular file: {backup_path}"
                )
            return backup_path
        import shutil
        shutil.copy2(cfg_file, backup_path)
        return backup_path

    def save(self):
        """ save config """
        self._cfg.file.parent.mkdir(parents=True, exist_ok=True)
        if getattr(self._cfg, "_pendingLegacyBackup", False) and self._cfg.file.is_file():
            self.backupLegacyConfig()
        with open(self._cfg.file, "w", encoding="utf-8") as f:
            json.dump(self._cfg.toDict(), f, ensure_ascii=False, indent=4)
        self._cfg._pendingLegacyBackup = False

    def get(self, item):
        """ get the value of config item """
        return item.value

    def set(self, item, value, save=True, copy=True):
        """ set the value of config item

        Parameters
        ----------
        item: ConfigItem
            config item

        value:
            the new value of config item

        save: bool
            whether to save the change to config file

        copy: bool
            whether to deep copy the new value
        """
        is_material_item = item is self._cfg.windowMaterial
        is_effect_item = item is self._cfg.windowEffect
        if is_material_item and isinstance(value, Enum):
            value = str(value.value).lower()
        elif is_material_item and isinstance(value, str):
            value = value.strip().lower()

        if item.value == value and not (is_material_item and not self._cfg._windowMaterialExplicit):
            return

        # deepcopy new value
        try:
            item.value = deepcopy(value) if copy else value
        except:  # noqa: E722
            item.value = value

        if is_material_item:
            self._cfg._windowMaterialExplicit = True
            mirrored = _materialNameToWindowEffect(item.value)
            if self._cfg.windowEffect.value != mirrored:
                self._cfg.windowEffect.value = mirrored
        elif is_effect_item:
            self._cfg._windowMaterialExplicit = False
            mirrored_mat = _windowEffectToMaterialName(item.value)
            if self._cfg.windowMaterial.value != mirrored_mat:
                self._cfg.windowMaterial.value = mirrored_mat

        if save:
            self.save()

        if item.restart:
            self._cfg.appRestartSig.emit()

        if item is self._cfg.themeMode:
            self.theme = value
            self._cfg.themeChanged.emit(value)

        if item is self._cfg.themeColor:
            self._cfg.themeColorChanged.emit(value)

        if is_material_item:
            self._cfg.windowMaterialChanged.emit(str(item.value))
            if self._cfg is not self:
                self.windowMaterialChanged.emit(str(item.value))
        elif is_effect_item:
            self._cfg.windowEffectChanged.emit(item.value)
            self._cfg.windowMaterialChanged.emit(str(self._cfg.windowMaterial.value))
            if self._cfg is not self:
                self.windowEffectChanged.emit(item.value)
                self.windowMaterialChanged.emit(str(self._cfg.windowMaterial.value))

    def toDict(self, serialize=True):
        """ convert config items to `dict` """
        items = {}
        for name in dir(self._cfg.__class__):
            item = getattr(self._cfg.__class__, name)
            if not isinstance(item, ConfigItem):
                continue

            value = item.serialize() if serialize else item.value
            if not items.get(item.group):
                if not item.name:
                    items[item.group] = value
                else:
                    items[item.group] = {}

            if item.name:
                items[item.group][item.name] = value

        return items

    @exceptionHandler()
    def load(self, file=None, config=None):
        """ load config

        Parameters
        ----------
        file: str or Path
            the path of json config file

        config: Config
            config object to be initialized
        """
        if isinstance(config, QConfig):
            prev_cfg = self._cfg
            if prev_cfg is not config:
                if prev_cfg is not self and prev_cfg is self._forwardedThemeColorCfg:
                    try:
                        prev_cfg.themeChanged.disconnect(self.themeChanged)
                    except (RuntimeError, TypeError):
                        pass
                    try:
                        prev_cfg.themeColorChanged.disconnect(self.themeColorChanged)
                    except (RuntimeError, TypeError):
                        pass
                self._cfg = config
                if config is not self:
                    self._cfg.themeChanged.connect(self.themeChanged)
                    self._cfg.themeColorChanged.connect(self.themeColorChanged)
                    self._forwardedThemeColorCfg = self._cfg
                else:
                    self._forwardedThemeColorCfg = None
            elif config is not self and self._forwardedThemeColorCfg is not config:
                self._cfg.themeColorChanged.connect(self.themeColorChanged)
                self._forwardedThemeColorCfg = self._cfg

        if isinstance(file, (str, Path)):
            self._cfg.file = Path(file)

        try:
            with open(self._cfg.file, encoding="utf-8") as f:
                cfg = json.load(f)
        except:  # noqa: E722
            cfg = {}

        # map config items'key to item
        items = {}
        for name in dir(self._cfg.__class__):
            item = getattr(self._cfg.__class__, name)
            if isinstance(item, ConfigItem):
                items[item.key] = item

        # Reset legacy migration tracking on every load
        self._cfg._pendingLegacyBackup = False
        self._cfg._migratedLegacyKeys = ()

        # update the value of config item (current group always takes priority over legacy group)
        loaded_keys = set()
        for k, v in cfg.items():
            if not isinstance(v, dict) and items.get(k) is not None:
                items[k].deserializeFrom(v)
                loaded_keys.add(k)
            elif isinstance(v, dict):
                for key, value in v.items():
                    full_key = k + "." + key
                    if items.get(full_key) is not None:
                        items[full_key].deserializeFrom(value)
                        loaded_keys.add(full_key)

        migrated_keys = []
        legacy_section = cfg.get(self.LEGACY_GROUP)
        wm_key = self._cfg.windowMaterial.key
        we_key = self._cfg.windowEffect.key
        current_has_wm = wm_key in loaded_keys
        current_has_we = we_key in loaded_keys
        if isinstance(legacy_section, dict) and self.LEGACY_GROUP != self.CURRENT_GROUP:
            self._cfg._pendingLegacyBackup = True
            for key, value in legacy_section.items():
                target_key = f"{self.CURRENT_GROUP}.{key}"
                if target_key in loaded_keys:
                    continue
                if target_key == we_key and current_has_wm:
                    continue
                if target_key == wm_key and current_has_we:
                    continue
                if items.get(target_key) is not None:
                    items[target_key].deserializeFrom(value)
                    loaded_keys.add(target_key)
                    migrated_keys.append(target_key)
        self._cfg._migratedLegacyKeys = tuple(migrated_keys)

        if wm_key in loaded_keys:
            self._cfg._windowMaterialExplicit = True
            if we_key not in loaded_keys:
                self._cfg.windowEffect.value = _materialNameToWindowEffect(self._cfg.windowMaterial.value)
        elif we_key in loaded_keys:
            # Migrate legacy WindowEffect (Mica/Acrylic/Disable) to canonical windowMaterial
            # without writing back to disk until an explicit save occurs.
            self._cfg._windowMaterialExplicit = False
            self._cfg.windowMaterial.value = _windowEffectToMaterialName(self._cfg.windowEffect.value)
        else:
            self._cfg._windowMaterialExplicit = False

        self.theme = self.get(self._cfg.themeMode)

    @property
    def theme(self):
        """ get theme mode, can be `Theme.Light` or `Theme.Dark` """
        return self._cfg._theme

    @theme.setter
    def theme(self, t):
        """ chaneg the theme without modifying the config file """
        if t == Theme.AUTO:
            t = darkdetect.theme()
            t = Theme(t) if t else Theme.LIGHT

        self._cfg._theme = t


QT_VERSION = tuple([int(v) for v in qVersion().split('.')])

qconfig = QConfig()
# try:
#     print(ALERT)
# except UnicodeEncodeError:
#     print(ALERT.replace("📢", ""))


def isDarkTheme() -> bool:
    """ whether the theme is dark mode """
    return qconfig.theme == Theme.DARK

def theme() -> Theme:
    """ get theme mode """
    return qconfig.theme

def isDarkThemeMode(theme: Theme = Theme.AUTO) -> bool:
    """ whether the theme is dark mode """
    return theme == Theme.DARK if theme != Theme.AUTO else isDarkTheme()