# coding: utf-8
from PySide6.QtCore import QDir, QFile, QLocale, QTranslator

_LANGUAGE_FALLBACKS = {
    "ar": "ar_AR",
    "en": "en_US",
    "es": "es_ES",
    "pl": "pl_PL",
    "ru": "ru_RU",
    "zh": "zh_CN",
}


class FluentTranslator(QTranslator):
    """ Translator of fluent widgets """

    def __init__(self, locale: QLocale = None, parent=None):
        super().__init__(parent=parent)
        self.load(locale or QLocale())

    @staticmethod
    def _candidate_resources(locale: QLocale) -> list[str]:
        """Build ordered Qt resource candidates with exact-match and language-level fallback."""
        candidates: list[str] = []

        def _add(tag: str) -> None:
            path = f":/qm/i18n/fluentkit.{tag}.qm"
            if path not in candidates:
                candidates.append(path)

        name = locale.name()
        if name:
            _add(name)

        for ui_lang in locale.uiLanguages():
            normalized = ui_lang.replace("-", "_")
            if normalized:
                _add(normalized)

        lang_code = name.split("_", 1)[0].lower() if name else ""
        if lang_code in _LANGUAGE_FALLBACKS:
            _add(_LANGUAGE_FALLBACKS[lang_code])

        if lang_code:
            qm_dir = QDir(":/qm/i18n")
            if qm_dir.exists():
                for fname in sorted(qm_dir.entryList([f"fluentkit.{lang_code}_*.qm"])):
                    path = f":/qm/i18n/{fname}"
                    if path not in candidates:
                        candidates.append(path)

        return candidates

    def load(self, locale: QLocale):
        """ load translation file with language-level fallback (e.g. ar_EG/ar_SA -> ar_AR) """
        for path in self._candidate_resources(locale):
            if QFile.exists(path) and super().load(path):
                return True
        # Clear any previously loaded translation so failed reloads leave translator empty.
        super().load("")
        return False