# Tests 文件简要说明

本文档用于管理 tests 目录中每个测试文件的简要说明，便于快速定位组件与功能示例。

## 绘图与可视化
- test_vispy_widget.py：Vispy 2D/3D 综合演示，包含相机、交互与窗口效果
- test_drawing_view.py：绘图视图基础功能示例
- drawing_app.py：交互式绘图应用示例

## 图表
- echarts_test.py：ECharts 图表动态更新示例
- chart_presets_test.py 图表view快速接口

## 表格与数据
- table_view.py：表格视图与委托样式示例
- test_sortable_table.py：可排序表格三态排序与智能排序

## 导航与窗口
- test_navigation.py：基础导航窗口示例
- test_navigation_acrylic.py：亚克力导航窗口示例
- test_top_navigation.py：顶部导航窗口示例
- test_top_navigation_simple.py：简化版顶部导航示例
- test_top_navigation_window.py：完整顶部导航窗口示例
- test_maximize_mica_effect.py：最大化云母特效验证

## 命令栏与菜单
- test_command_bar_orientation.py：CommandBar 方向与响应式示例
- test_command_bar_views.py：CommandBar 视图封装类示例
- test_command_bar_advanced.py：CommandBar 高级综合示例
- test_menu_bar.py：MenuBar 与菜单体系示例

## 面板与布局
- test_splitter.py：分割器组件示例
- test_drag_only_splitter_complete.py：仅可拖拽分割器完整示例
- test_tool_panel.py：工具面板基础示例
- test_tool_panel_views.py：工具面板视图模式示例
- test_tool_panel_with_text.py：带文本标签的工具面板示例

## 输入与交互
- test_color_pickers.py：颜色选择器组件示例
- test_tooltip_follow.py：工具提示跟随行为示例
- test_tooltip_slider.py：带提示的滑块组件示例

## 其他
- test_cleanup_regressions.py：打包缓存隔离、wheel 白名单审计、QConfig 迁移与阿拉伯语回退回归测试
- test_fix_verification.py：修复验证汇总脚本
