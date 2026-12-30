"""Pure Python metadata for the extended Fluent controls, also used by preview dispatch."""

import re

from .catalog import adaptive_nav_window_code

# Class, caption, gallery family, functional type, source module, constructor, methods, signals.
_CONTROLS = (
    ("Chip", "纸片组件", "enhanced-inputs", "input", "inputs_selection", "parent=None", "setText, setIcon, setIconSize, setUserData", "clicked, toggled, closed"),
    ("FontComboBox", "字体下拉框", "enhanced-inputs", "input", "inputs_combos", "parent=None, *, populate=True", "setPreviewInButton, setCurrentFont", "currentFontChanged"),
    ("MultiSelectionComboBox", "多选下拉框", "enhanced-inputs", "input", "inputs_combos", "parent=None", "addItem, addItems, insertItem, removeItem", "selectedItemsChanged, selectionChanged, itemSelectionChanged"),
    ("RangeSlider", "带两个滑块的范围滑动条", "enhanced-inputs", "input", "inputs_selection", "parent=None", "setOrientation, setMinimum, setMaximum, setRange", "valueChanged, lowValueChanged, highValueChanged"),
    ("TransparentComboBox", "透明下拉框", "enhanced-inputs", "input", "inputs_combos", "parent=None", "setEnabled, setVisible", "objectNameChanged"),
    ("FilledPushButton", "填充按钮", "enhanced-inputs", "input", "inputs_buttons", "parent=None", "setVariant, setBorderRadius, setFillColor", "clicked"),
    ("FilledToolButton", "填充工具按钮", "enhanced-inputs", "input", "inputs_buttons", "parent=None", "setVariant, setBorderRadius, setFillColor", "clicked"),
    ("HyperlinkToolButton", "超链接工具按钮", "enhanced-inputs", "input", "inputs_buttons", "parent=None", "setUrl", "clicked"),
    ("MultiSelectionTreeComboBox", "多选树状下拉框", "enhanced-inputs", "input", "inputs_combos", "parent=None", "setCascadeCheck, setLeafOnlyResult, addTopLevelItem, addChildItem", "checkedItemsChanged, selectionChanged"),
    ("OutlinedPushButton", "描边按钮", "enhanced-inputs", "input", "inputs_buttons", "parent=None", "setVariant, setBorderRadius, setOutlineColor", "clicked"),
    ("OutlinedToolButton", "描边工具按钮", "enhanced-inputs", "input", "inputs_buttons", "parent=None", "setVariant, setBorderRadius, setOutlineColor", "clicked"),
    ("RoundPushButton", "圆角按钮", "enhanced-inputs", "input", "inputs_buttons", "parent=None", "setBorderRadius, setAccent", "clicked"),
    ("SubtitleRadioButton", "子标题单选按钮", "enhanced-inputs", "input", "inputs_selection", "parent=None", "setSubtitle, setIndicatorColor, setSubtitleFont", "clicked"),
    ("TextPushButton", "文本按钮", "enhanced-inputs", "input", "inputs_buttons", "parent=None", "setVariant, setBorderRadius", "clicked"),
    ("TextToolButton", "文本工具按钮", "enhanced-inputs", "input", "inputs_buttons", "parent=None", "setVariant", "clicked"),
    ("TreeComboBox", "树状下拉框", "enhanced-inputs", "input", "inputs_combos", "parent=None", "setShowFullPath, showFullPath, setLeafOnly, setCurrentItem", "currentItemChanged, currentTextChanged, currentPathChanged"),
    ("GlassPushButton", "玻璃质感按钮", "enhanced-inputs", "input", "inputs_buttons", "parent=None", "setBorderRadius, setTintColor", "clicked"),
    ("LuminaPushButton", "辉光按钮", "enhanced-inputs", "input", "inputs_buttons", "parent=None", "setBorderRadius, setGlowColors", "clicked"),
    ("TransparentCircleToolButton", "透明圆形工具按钮", "enhanced-inputs", "input", "inputs_buttons", "parent=None", "setEnabled, setVisible", "clicked"),
    ("RoundToolButton", "圆角工具按钮", "enhanced-inputs", "input", "inputs_buttons", "parent=None", "setBorderRadius, setAccent", "clicked"),
    ("SubtitleCheckBox", "带子标题的复选框", "enhanced-inputs", "input", "inputs_selection", "parent=None", "setSubtitle, setCheckedColor, setSubtitleFont", "objectNameChanged"),
    ("CodeEdit", "代码编辑框", "enhanced-inputs", "input", "inputs_editors", "parent=None", "setLineNumbersVisible, setCurrentLineHighlighted, setTabSize, setUseSpaces", "lineCountChanged"),
    ("PinBox", "PIN 码输入框", "enhanced-inputs", "input", "inputs_editors", "length=6, parent=None, *, numericOnly=True, masked=False, spacing=8", "setLength, setNumericOnly, setAllowedPattern, setMasked", "textChanged, pinCompleted, completed"),
    ("TokenLineEdit", "标签输入框", "enhanced-inputs", "input", "inputs_editors", "parent=None, *, allowDuplicates=False, maxTokens=-1, delimiters=(',', ';')", "setTokens, addToken, removeToken, clearTokens", "tokensChanged, tokenAdded, tokenRemoved"),
    ("ImageWatermarkWidget", "图片水印组件", "file-manager-page", "data", "media_image_tools", "parent=None, *, watermark=None", "setWatermarkImage, setWatermarkScale, setImage, setOpacity", "objectNameChanged"),
    ("OutlinedPlainTextEdit", "描边纯文本编辑框", "file-manager-page", "data", "inputs_editors", "parent=None", "setBorderRadius, setError, setCustomFocusedBorderColor", "objectNameChanged"),
    ("OutlinedTextBrowser", "描边富文本浏览器", "file-manager-page", "data", "inputs_editors", "parent=None", "setBorderRadius, setError, setCustomFocusedBorderColor", "objectNameChanged"),
    ("OutlinedTextEdit", "描边富文本框", "file-manager-page", "data", "inputs_editors", "parent=None", "setBorderRadius, setError, setCustomFocusedBorderColor", "objectNameChanged"),
    ("TextWatermarkWidget", "文本水印组件", "file-manager-page", "data", "media_image_tools", "text='WATERMARK', parent=None", "setText, setWatermarkFont, setColor, setImage", "objectNameChanged"),
    ("CalendarTimePicker", "日期时间选择器", "enhanced-inputs", "input", "media_calendar_pickers", "parent=None, *, show_seconds=False", "setDateTime, setDate, setTime, setSecondVisible", "dateTimeChanged, dateChanged, timeChanged"),
    ("RangeCalendarPicker", "日历范围选择器", "enhanced-inputs", "input", "media_calendar_pickers", "parent=None", "startDate, setDateRangeValues, reset, setDateFormat", "rangeChanged, startDateChanged, endDateChanged"),
    ("ProCalendarPicker", "高级日历选择器", "enhanced-inputs", "input", "media_calendar_pickers", "parent=None", "setDate, reset, setDateFormat, setResetEnabled", "dateChanged"),
    ("WaterfallLayout", "瀑布流布局", "adaptive-layout", "layout", "media_waterfall_layout", "parent=None, *, column_width=200, column_count=0, horizontal_spacing=12, vertical_spacing=12, need_ani=False, is_tight=True", "setColumnWidth, setColumnCount, setMinColumnCount, setMaxColumnCount", "objectNameChanged"),
    ("AvatarPicker", "头像选择器", "file-manager-page", "data", "media_image_tools", "parent=None, *, size=96, shape=CropShape.CIRCLE, placeholder_text=''", "setAvatarSize, setShape, setPlaceholderText, setAutoCropOnSelect", "avatarChanged, fileSelected, cleared"),
    ("ImageComparisonSlider", "图像对比滑块", "file-manager-page", "data", "media_image_tools", "parent=None, *, orientation=Qt.Horizontal, split_position=0.5", "setBeforeImage, setAfterImage, setSplitPosition, setOrientation", "splitPositionChanged"),
    ("ImageCropper", "图像裁剪器", "file-manager-page", "data", "media_image_tools", "parent=None, *, shape=CropShape.RECTANGLE", "setImage, cropShape, setCropShape, setCornerRadius", "cropRectChanged, cropShapeChanged, imageChanged"),
    ("ImageMagnifierWidget", "图像放大镜组件", "file-manager-page", "data", "media_image_tools", "parent=None, *, zoom_factor=2.0, lens_radius=56.0", "setImage, setZoomFactor, setLensRadius, setLensShape", "zoomFactorChanged, lensPositionChanged"),
    ("AudiowaveformWidget", "音频波形组件", "file-manager-page", "data", "media_audio_waveform", "parent=None, *, samples=None, style='bars'", "setSamples, clearSamples, setAutoScale, setSampleRange", "progressChanged, seekRequested, samplesChanged"),
    ("ShortcutPicker", "快捷键选择器", "enhanced-inputs", "input", "inputs_shortcuts", "shortcut='', parent=None, *, clearButtonVisible=True, requireModifier=False, validator=None", "setShortcut, setKeySequence, clear, startRecording", "shortcutChanged, keySequenceChanged, recordingChanged"),
    ("FlyoutDialog", "弹出对话框", "drawer-window", "windows", "views_dialogs", "title='', content='', icon=None, image=None, isClosable=True, parent=None, *, yesText='确定', cancelText='取消', showButtons=True, target=None", "setTitle, setContent, setIcon, setImage", "closed"),
    ("ShortcutDialog", "快捷键对话框", "drawer-window", "windows", "inputs_shortcuts", "title='Set Shortcut', content='Press the key combination you want to assign.', shortcut='', parent=None, *, requireModifier=False, validator=None", "setShortcut, setKeySequence, clear", "shortcutChanged"),
    ("TopNavigationDialog", "顶部导航对话框", "drawer-window", "windows", "views_dialogs", "title='', parent=None, *, showButtons=True, yesText='确定', cancelText='取消'", "setTitle, addSubInterface, removeInterface, setCurrentIndex", "currentChanged"),
    ("CustomDropDownColorPalette", "自定义下拉调色盘", "color-pickers", "input", "feedback_color", "icon=FIF.PALETTE, parent=None, color='#009faa', paletteColors=None, customColors=None, enableAlpha=False", "setColor, setPaletteColors, setCustomColors, addCustomColor", "colorChanged, customColorsUpdated"),
    ("CustomDropDownColorPicker", "自定义下拉拾色器", "color-pickers", "input", "feedback_color", "color='#009faa', title='', parent=None, icon=None, showPreview=True, customColors=None, enableAlpha=True", "setColor, setEnableAlpha, setCustomColors, addCustomColor", "customColorsUpdated"),
    ("IndeterminateProgressRingDialog", "等待对话框", "drawer-window", "windows", "feedback_progress", "title='Please wait', content='', parent=None, cancelable=True, ringSize=48", "setTitle, setContent, setCancelButtonVisible, setCancelButtonText", "canceled"),
    ("RoundTabBar", "圆角标签栏", "drawer-window", "navigation", "views_tabs", "parent=None", "setTabBorderRadius, setTabSpacing, insertTab, setCurrentIndex", "objectNameChanged"),
    ("RoundTabWidget", "圆角标签页组件", "drawer-window", "navigation", "views_tabs", "parent=None, autoClose=False", "setAutoCloseEnabled, insertTab, removeTab, clear", "currentChanged, tabCloseRequested, tabMoved"),
    ("ExclusiveLiteFilter", "互斥过滤器", "drawer-window", "navigation", "views_filters", "items=None, parent=None, *, deselectable=False", "setDeselectable, setCurrentIndex, setCurrentText, clearSelection", "currentChanged, selectionChanged"),
    ("MultiSelectionLiteFilter", "多选过滤器", "drawer-window", "navigation", "views_filters", "items=None, parent=None", "setItemSelected, setSelectedIndexes, setSelectedTexts, clearSelection", "itemToggled, selectionChanged"),
    ("FilledMSNavigationBar", "填充微软商店样式导航栏", "drawer-window", "navigation", "views_navigation", "parent=None", "removeWidget, insertItem", "objectNameChanged"),
    ("FilledNavigationBar", "填充导航栏", "drawer-window", "navigation", "views_navigation", "parent=None", "removeWidget, insertItem", "objectNameChanged"),
    ("OutlinedExclusiveLiteFilter", "描边互斥过滤器", "drawer-window", "navigation", "views_filters", "items=None, parent=None, *, deselectable=False", "setDeselectable, setCurrentIndex, setCurrentText, clearSelection", "currentChanged"),
    ("OutlinedMultiSelectionLiteFilter", "描边多选过滤器", "drawer-window", "navigation", "views_filters", "items=None, parent=None", "setItemSelected, setSelectedIndexes, setSelectedTexts, clearSelection", "itemToggled"),
    ("GuideWindow", "分步引导窗口", "drawer-window", "windows", "views_windows", "parent=None, showReturnButton=False, *, prevText='上一步', nextText='下一步', finishText='完成'", "addStep, addSubInterface, removeInterface, setCurrentIndex", "stepChanged, finished"),
    ("FilledFluentWindow", "填充流畅窗口", "drawer-window", "windows", "views_windows", "parent=None, showReturnButton=True, autoResizeNavigation=False, autoExpandWidth=False, autoDetectContentMinimumWidth=False", "addSubInterface", "objectNameChanged"),
    ("FilledMSFluentWindow", "填充微软商店样式的流畅窗口", "drawer-window", "windows", "views_windows", "parent=None", "addSubInterface, switchTo", "objectNameChanged"),
    ("FilledSplitFluentWindow", "填充拆分流畅窗口", "drawer-window", "windows", "views_windows", "parent=None, autoResizeNavigation=False, autoExpandWidth=False, autoDetectContentMinimumWidth=False", "addSubInterface", "objectNameChanged"),
    ("FluentMainWindow", "流畅主窗口", "drawer-window", "windows", "views_windows", "parent=None", "setMenuBar, addMenu, setMenuBarVisible, addToolBar", "statusMessageChanged"),
    ("IndeterminateProgressPushButton", "加载状态按钮", "status-indicators", "feedback", "feedback_progress", "text='', parent=None, icon=None, loadingText='', disableWhileLoading=True", "setText, setLoadingText, setLoading, start", "loadingChanged"),
    ("ProgressInfoBar", "进度消息条", "status-indicators", "feedback", "feedback_notification", "icon, title, content='', orient=Qt.Vertical, isClosable=True, duration=-1, position=InfoBarPosition.TOP_RIGHT, parent=None, minimum=0, maximum=100, autoCloseOnFinish=False", "setRange, setValue, setProgress, setProgressTextVisible", "valueChanged, finished"),
    ("ProgressPushButton", "进度按钮", "status-indicators", "feedback", "feedback_progress", "text='', parent=None, icon=None, minimum=0, maximum=100, useAni=True", "setRange, setValue, setProgress, setUseAni", "valueChanged, progressChanged, finished"),
    ("ProgressToast", "进度吐司通知", "status-indicators", "feedback", "feedback_notification", "title, content='', icon=InfoBarIcon.INFORMATION, minimum=0, maximum=100, duration=-1, isClosable=True, autoCloseOnFinish=False, position=InfoBarPosition.TOP_RIGHT, parent=None", "setRange, setValue, setProgress, setPercentVisible", "valueChanged, finished, closed"),
    ("StepProgressBar", "步骤进度条", "status-indicators", "feedback", "feedback_progress", "steps=None, parent=None, orientation=Qt.Horizontal", "setSteps, addStep, setCurrentStep, nextStep", "currentStepChanged, stepClicked"),
    ("Toast", "吐司通知", "status-indicators", "feedback", "feedback_notification", "title, content='', icon=InfoBarIcon.INFORMATION, duration=3000, isClosable=True, pauseOnHover=True, position=InfoBarPosition.TOP_RIGHT, parent=None", "setTitle, setContent, setIcon, setDuration", "closed, clicked, timedOut"),
    ("MultiScoreWidget", "可交互评分组件", "status-indicators", "feedback", "feedback_score", "items=None, maxScore=5, allowHalf=True, readOnly=False, showAverage=True, starSize=20, parent=None", "setItems, addItem, removeItem, setScore", "scoreChanged, scoresChanged"),
    ("MultiSegmentProgressRing", "分段进度环", "status-indicators", "feedback", "feedback_progress", "parent=None, strokeWidth=10, gapAngle=2.0, useAni=True", "setSegments, addSegment, clearSegments, setTotal", "segmentsChanged, segmentClicked, segmentHovered"),
    ("RadialGauge", "仪表盘", "status-indicators", "feedback", "feedback_progress", "parent=None, minimum=0.0, maximum=100.0, unit='', title='', useAni=True", "setRange, setValue, setUnit, setTitle", "valueChanged"),
    ("SingleScoreWidget", "评分组件", "status-indicators", "feedback", "feedback_score", "maxScore=5, score=0.0, allowHalf=True, readOnly=False, starSize=24, spacing=4, showValueText=False, allowClear=False, parent=None", "setScore, setMaxScore, setReadOnly, setAllowHalf", "scoreChanged, hoverScoreChanged"),
    ("StarWidget", "星型组件", "status-indicators", "feedback", "feedback_score", "fillRatio=1.0, size=24, parent=None, interactive=False", "setFillRatio, setStarSize, setActiveColor, setInactiveColor", "clicked"),
    ("FilledProgressBar", "填充进度条", "status-indicators", "feedback", "feedback_progress", "parent=None, useAni=True, height=18", "setVal, setUseAni, setBorderRadius, setCustomBarColor", "valueChanged"),
    ("IndeterminateProgressToast", "不确定进度吐司通知", "status-indicators", "feedback", "feedback_notification", "title, content='', icon=InfoBarIcon.INFORMATION, duration=-1, isClosable=True, position=InfoBarPosition.TOP_RIGHT, parent=None, start=True", "start, setTitle, setContent, setIcon", "closed, clicked, timedOut"),
    ("RoundProgressInfoBar", "圆角进度消息条", "status-indicators", "feedback", "feedback_notification", "icon, title, content='', orient=Qt.Horizontal, isClosable=True, duration=-1, position=InfoBarPosition.TOP_RIGHT, parent=None, minimum=0, maximum=100, autoCloseOnFinish=False", "setRange, setValue, pause, setProgress", "valueChanged, finished"),
    ("SimpleToastView", "简易吐司通知视图", "status-indicators", "feedback", "feedback_notification", "text='', icon=None, title='', isClosable=False, parent=None", "setText, setTitle, setClosable, setBorderRadius", "closed"),
    ("DropMultiFilesWidget", "拖放多文件组件", "file-manager-page", "data", "media_drop_widgets", "parent=None, *, title=None, description=None, allowed_extensions=None, file_filter='', max_files=0, append_mode=True", "setAllowedExtensions, setFileFilter, setMaxItems, setAppendMode", "filesSelected, pathsChanged, rejected"),
    ("DropMultiFoldersWidget", "拖放多文件夹组件", "file-manager-page", "data", "media_drop_widgets", "parent=None, *, title=None, description=None, max_folders=0, append_mode=True", "setMaxItems, setAppendMode, setFolderPaths, addFolderPaths", "foldersSelected, pathsChanged, rejected"),
    ("DropSingleFileWidget", "拖放单文件组件", "file-manager-page", "data", "media_drop_widgets", "parent=None, *, title=None, description=None, allowed_extensions=None, file_filter=''", "setAllowedExtensions, setFileFilter, setFilePath, setTitle", "fileSelected, pathChanged, rejected"),
    ("DropSingleFolderWidget", "拖放单文件夹组件", "file-manager-page", "data", "media_drop_widgets", "parent=None, *, title=None, description=None", "setFolderPath, setTitle, setDescription, setButtonText", "folderSelected, pathChanged, rejected"),
    ("Pager", "分页组件", "file-manager-page", "data", "feedback_notification", "pageCount=1, parent=None, maxVisiblePages=7, showFirstLast=True, showJumpInput=False, showTotalText=False", "setPageCount, setTotalItems, setPageSize, setCurrentPage", "currentPageChanged"),
    ("CategoryCardListView", "分类卡片列表视图", "file-manager-page", "data", "views_data", "parent=None", "setModel, setCurrentIndex", "clicked, doubleClicked"),
    ("CategoryCardListWidget", "分类卡片列表组件", "file-manager-page", "data", "views_data", "parent=None", "addCardItem", "clicked, doubleClicked"),
    ("GridTableView", "网状表格视图", "file-manager-page", "data", "views_data", "parent=None", "setModel, setCurrentIndex", "clicked, doubleClicked"),
    ("GridTableWidget", "网状表格组件", "file-manager-page", "data", "views_data", "parent=None", "setItem, setRowCount", "clicked, doubleClicked"),
    ("HorizontalCarousel", "水平轮播图", "file-manager-page", "data", "media_carousel", "parent=None", "addWidget, addImage, insertWidget, removeWidget", "currentIndexChanged, itemClicked"),
    ("LineTableView", "下边框表格视图", "file-manager-page", "data", "views_data", "parent=None", "setModel, setCurrentIndex", "clicked, doubleClicked"),
    ("LineTableWidget", "下边框表格组件", "file-manager-page", "data", "views_data", "parent=None", "setItem, setRowCount", "clicked, doubleClicked"),
    ("NoInternetStatusWidget", "无网络连接状态组件", "status-indicators", "feedback", "views_containers", "title='无网络连接', description='无法连接到网络，请检查您的网络设置后重试。', retryText='重试', parent=None, *, showRetryButton=True, icon=None", "setRetryText, setShowRetryButton", "retryRequested"),
    ("RoundListView", "圆角列表视图", "file-manager-page", "data", "views_data", "parent=None, radius=10", "setBorderRadius", "clicked, doubleClicked"),
    ("RoundListWidget", "圆角列表组件", "file-manager-page", "data", "views_data", "parent=None, radius=10", "setBorderRadius", "clicked, doubleClicked"),
    ("RoundTableView", "圆角表格视图", "file-manager-page", "data", "views_data", "parent=None, radius=10", "setBorderRadius", "clicked, doubleClicked"),
    ("RoundTableWidget", "圆角表格组件", "file-manager-page", "data", "views_data", "parent=None, radius=10", "setBorderRadius", "clicked, doubleClicked"),
    ("TimeLineCard", "时间线卡片", "file-manager-page", "data", "media_timeline", "title='', description='', timestamp='', parent=None, *, icon=None, status='default', dot_size=12, content_widget=None", "setTitle, setDescription, setTimestamp, setIcon", "clicked"),
    ("TimeLineWidget", "时间线组件", "file-manager-page", "data", "media_timeline", "parent=None, *, item_spacing=12, indicator_side='left', reverse_order=False", "setItemSpacing, setIndicatorSide, setReverseOrder, setLineWidth", "itemClicked"),
    ("ToolBox", "工具箱", "file-manager-page", "data", "views_containers", "parent=None, *, multipleExpand=False", "setMultipleExpand, addItem, insertItem, removeItem", "currentChanged, itemToggled"),
    ("VerticalCarousel", "垂直轮播图", "file-manager-page", "data", "media_carousel", "parent=None", "addWidget, addImage, insertWidget, removeWidget", "currentIndexChanged, itemClicked"),
    ("AccentCardWidget", "渐变背景卡片组件", "status-indicators", "cards", "feedback_cards", "parent=None, startColor=None, endColor=None, angle=135.0", "setGradientColors, setAccentColor, clearCustomGradient, setGradientAngle", "objectNameChanged"),
    ("ContentDashboardCardWidget", "带内容区的仪表盘卡片", "status-indicators", "cards", "feedback_cards", "title='', value='', subtitle='', icon=None, footerText='', parent=None", "addContentWidget, setContentWidget, setFooterText, addFooterWidget", "objectNameChanged"),
    ("DashboardCardWidget", "仪表盘卡片", "status-indicators", "cards", "feedback_cards", "title='', value='', subtitle='', icon=None, parent=None", "setTitle, setValue, setSubtitle, setTrend", "objectNameChanged"),
    ("FlowCircleColorPicker", "流式圆形拾色器", "color-pickers", "input", "feedback_color", "colors=None, parent=None, horizontalSpacing=10, verticalSpacing=10, showAddButton=True", "setHorizontalSpacing, setVerticalSpacing, setColors, addColor", "colorChanged, addColorClicked, colorRemoved"),
    ("HorizontalCircleColorPicker", "水平圆形拾色器", "color-pickers", "input", "feedback_color", "colors=None, parent=None, spacing=10, showAddButton=True", "setSpacing, setColors, addColor, removeColor", "colorChanged, addColorClicked, colorRemoved"),
    ("SqueezeCarousel", "挤压式轮播图", "file-manager-page", "data", "media_carousel", "parent=None, *, orientation=Qt.Horizontal, item_spacing=8, squeeze_ratio=0.62", "setItemSpacing, setSqueezeRatio, insertWidget, removeAt", "currentIndexChanged, itemClicked"),
    ("TransparentRoundListView", "透明描边圆角列表视图", "file-manager-page", "data", "views_data", "parent=None, radius=10", "setModel, setCurrentIndex", "clicked, doubleClicked"),
    ("TransparentRoundListWidget", "透明描边圆角列表组件", "file-manager-page", "data", "views_data", "parent=None, radius=10", "addItem, setCurrentRow", "clicked, doubleClicked"),
    ("VerticalCircleColorPicker", "垂直圆形拾色器", "color-pickers", "input", "feedback_color", "colors=None, parent=None, spacing=10, showAddButton=True", "setSpacing, setColors, addColor, removeColor", "colorChanged, addColorClicked, colorRemoved"),
    ("ColorPaletteSettingCard", "下拉调色盘设置卡", "color-pickers", "cards", "feedback_color", "configItem, icon, title, content=None, parent=None", "setValue", "colorChanged"),
    ("ColorPickerSettingCard", "下拉拾色器设置卡", "color-pickers", "cards", "feedback_color", "configItem, icon, title, content=None, parent=None, enableAlpha=False", "setValue", "colorChanged"),
    ("MultiSelectionComboBoxSettingCard", "多选下拉框设置卡", "enhanced-inputs", "cards", "inputs_settings", "configItem, icon, title, content=None, texts=None, options=None, parent=None", "setValue", "selectionChanged"),
    ("ShortcutSettingCard", "快捷键设置卡", "enhanced-inputs", "cards", "inputs_settings", "configItem, icon, title, content=None, defaultShortcut=None, parent=None, *, requireModifier=False", "setValue, resetToDefault", "shortcutChanged"),
    ("CustomColorPaletteSettingCard", "自定义下拉调色盘设置卡", "color-pickers", "cards", "feedback_color", "configItem, icon, title, content=None, paletteColors=None, customColors=None, enableAlpha=False, showResetButton=True, parent=None", "setPaletteColors, setCustomColors, resetToDefault, setValue", "colorChanged"),
    ("CustomColorPickerSettingCard", "自定义下拉拾色器设置卡", "color-pickers", "cards", "feedback_color", "configItem, icon, title, content=None, customColors=None, enableAlpha=True, showResetButton=True, parent=None", "setCustomColors, resetToDefault, setValue", "colorChanged"),
    ("ArticleSkeleton", "文章信息骨架", "status-indicators", "feedback", "feedback_cards", "parent=None, showImage=True, showMeta=True, lineCount=3, animated=True", "setShowImage, setShowMeta, setLineCount, setAnimated", "objectNameChanged"),
    ("CirclePersonaSkeleton", "圆形用户信息骨架", "status-indicators", "feedback", "feedback_cards", "parent=None, avatarSize=44, lineCount=2, showAction=False, animated=True", "setAvatarSize, setLineCount, setShowAction, setAnimated", "objectNameChanged"),
    ("SquarePersonaSkeleton", "方形用户信息骨架", "status-indicators", "feedback", "feedback_cards", "parent=None, avatarSize=44, avatarRadius=8, lineCount=2, showAction=False, animated=True", "setAvatarSize, setAvatarRadius, setLineCount, setShowAction", "objectNameChanged"),
)


_ADAPTIVE_SIDEBAR_WINDOWS = frozenset({"FilledFluentWindow", "FilledSplitFluentWindow"})


def _example(name, label):
    if name in _ADAPTIVE_SIDEBAR_WINDOWS:
        return adaptive_nav_window_code(name, var_name="widget")
    args = {
        "Chip": '"仅看已完成", checked=True',
        "StepProgressBar": '["选择文件", "校验", "完成"]',
        "Pager": "pageCount=18",
        "ShortcutPicker": '"Ctrl+K"',
        "MultiScoreWidget": '[("体验", 4.5), ("速度", 4)]',
        "DashboardCardWidget": '"项目", "12"',
        "ContentDashboardCardWidget": '"项目", "12"',
        "TimeLineCard": '"开始测试"',
        "SimpleToastView": '"保存完成"',
    }.get(name, "")
    imports = name
    before = ""
    if name.endswith("SettingCard"):
        color = "Color" in name
        item = "ColorConfigItem" if color else "ConfigItem"
        default = '"#0078d4"' if color else ('[]' if "Combo" in name else '"Ctrl+K"')
        imports += f", {item}, FluentIcon"
        before = f'config = {item}("Demo", "Option", {default})\n'
        args = f'config, FluentIcon.SETTING, "{label}"'
        if "Combo" in name:
            args += ', texts=["设计", "开发"]'
    elif name.endswith("InfoBar"):
        imports += ", InfoBarIcon"
        args = 'InfoBarIcon.INFORMATION, "进度", parent=parent'
    elif name.endswith("Toast"):
        args = '"文件校验", parent=parent'
    elif name.endswith("Dialog"):
        args = "parent=parent"
    elif name.endswith("PushButton"):
        args = '"保存"'
    elif name.endswith("LiteFilter"):
        args = '["设计", "开发"]'
    elif name.endswith("ToolButton"):
        imports += ", FluentIcon"
        args = 'FluentIcon.ADD' if name != 'HyperlinkToolButton' else '"https://liberalchang.github.io/PySide6-Fluent-Kit/", FluentIcon.LINK'
    after = {
        "RangeSlider": "widget.setValues(20, 80)",
        "MultiSelectionComboBox": 'widget.addItems(["设计", "开发"])',
        "TokenLineEdit": 'widget.setTokens(["设计", "开发"])',
        "StepProgressBar": "widget.setCurrentStep(1)",
        "ProgressPushButton": "widget.setValue(60)",
        "IndeterminateProgressPushButton": "widget.start()",
        "ProCalendarPicker": "widget.setDisabledWeekdays([6, 7])",
    }.get(name, "")
    if name.endswith(("Dialog", "Window", "Toast", "InfoBar")):
        after = "widget.show()"
    return f"from fluentkit import {imports}\n\n{before}widget = {name}({args})\n{after}\n"


def extensions():
    """Yield new child entries without replacing existing catalog parents or defaults."""
    for name, label, entry, category, module, args, methods, signals in _CONTROLS:
        is_adaptive = name in _ADAPTIVE_SIDEBAR_WINDOWS
        summary = (
            f"{label}；支持可选 autoExpandWidth、autoResizeNavigation 与 autoDetectContentMinimumWidth"
            "（库构造默认均为 False，本示例默认启用）。"
            if is_adaptive
            else label
        )
        keywords = (
            f"{name} {label} autoExpandWidth autoResizeNavigation autoDetectContentMinimumWidth 自适应 导航"
            if is_adaptive
            else f"{name} {label}"
        )
        yield entry, {
            "targetKey": re.sub(r"(?<=[a-z])(?=[A-Z])", "-", name).lower(),
            "displayName": name,
            "typeId": category,
            "kind": "control",
            "aliases": [label],
            "keywords": keywords,
            "summary": summary,
            "module": f"fluentkit.components.widgets.{module}",
            "importPath": f"from fluentkit import {name}",
            "signature": f"{name}({args})",
            "methods": methods,
            "signals": signals,
            "code": _example(name, label),
        }
