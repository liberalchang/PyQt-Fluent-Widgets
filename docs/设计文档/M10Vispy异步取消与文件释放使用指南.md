# M10.2 Vispy 异步取消与文件释放使用指南

本文说明 `qfluentwidgets.components.vispy.scene_view` 在 M10.2 中新增的后台读取生命周期跟踪、任务级完成凭据（`LoadTaskHandle`）、在途归零信号（`loadsDrained`）以及 Windows 文件立即替换/删除的安全用法。

## 1. 背景与原竞态复现

原实现中，`cancel_load()`、`clear_scene()` 和 `shutdown()` 会立即将任务从界面活跃表 `_active_jobs` 移除并调用 `future.cancel()`，但已经进入 `read_asset()` 的后台线程仍可能持有操作系统文件句柄。此时：

- `get_resource_stats()["active_jobs"]` 已显示为 `0`；
- `shutdown()` 使用 `executor.shutdown(wait=False, cancel_futures=True)` 非阻塞返回；
- 若调用方或测试在短暂固定休眠（如 120 ms）后立刻重命名或删除文件，在 Windows 上会触发 `PermissionError: [WinError 32]`。

复现结果（offscreen，模拟读取器持有 `good.pcd` 句柄 250 ms）：

- `active_jobs before shutdown: 0`
- `active_jobs after shutdown: 0`
- `file handle still open: True`
- `PermissionError: [WinError 32] 另一个程序正在使用此文件，进程无法访问。`

## 2. 生命周期契约与状态分离

M10.2 将“界面展示状态”与“后台文件句柄释放状态”明确拆分：

| 概念 | API / 信号 | 语义 |
|---|---|---|
| 界面活跃任务 | `get_resource_stats()["active_jobs"]` | 仍可回写到当前场景的未取消任务数 |
| 展示结果通知 | `loadStarted` / `loadFinished` / `loadFailed` / `loadCancelled` / `loadDegraded` | 仅描述场景展示结果；同一任务终态只通知一次 |
| 后台在途任务 | `pending_load_count()`、`get_resource_stats()["pending_loads"]` | 尚未完全退出并释放句柄的后台任务数（含已取消但仍在读的任务） |
| 在途归零通知 | `loadsDrained` | 后台在途计数由 `> 0` 变为 `0` 后在 GUI 线程发出；发出前复核代次与计数，不重复触发过期通知 |
| 任务完成凭据 | `LoadTaskHandle`、`get_load_handle(job_id)` | 独立于 `VispySceneView` 存活，控件关闭或销毁后仍可安全查询状态与等待 |
| 单文件重入等待 | `get_path_load_handles(path)`、`wait_for_path(path, timeout)` | 按规范化路径键匹配同一文件的全部在途任务 |
| 全局等待 | `wait_for_loads(timeout)` | 按统一截止时间等待全部在途任务（仅等待后台 `threading.Event`，不泵送 Qt 事件） |

`LoadJobState` 包含五种状态：

- `PENDING`：已登记，等待提交或排队执行
- `RUNNING`：后台读取器已开始执行
- `COMPLETED`：读取完成且句柄已释放
- `FAILED`：读取抛错或提交失败且资源已释放
- `CANCELLED`：排队取消或运行中取消，且后台已退出并释放资源

## 3. 安全用法示例

### 3.1 取消或清空后立即替换/删除文件

```python
from pathlib import Path
from qfluentwidgets.components.vispy.scene_view import VispySceneView

view = VispySceneView()
pcd_path = Path("data/scan.pcd")

job_id = view.load_file(pcd_path)
handle = view.get_load_handle(job_id)

# 立即取消场景更新（不阻塞 GUI）
view.cancel_load(job_id)

# 需要替换或删除文件前，等待完成凭据（而非固定 sleep）
if handle is not None and handle.wait(timeout=5.0):
    pcd_path.replace(Path("data/scan_replaced.pcd"))
```

### 3.2 同一文件并发重入加载

若同一路径同时发起了多个读取任务，请等待该路径下的全部凭据退出：

```python
j1 = view.load_file(pcd_path)
j2 = view.load_file(str(pcd_path).replace("\\", "/"))

# 等待所有引用该路径的在途任务退出
assert view.wait_for_path(pcd_path, timeout=5.0)
assert view.pending_load_count() == 0
```

### 3.3 关闭或销毁控件后等待后台收尾

`shutdown()` 始终保持非阻塞；若退出流程需要确保文件不再被占用，应在调用前保存凭据或在控件存活期间使用 `wait_for_loads()`：

```python
handles = [view.get_load_handle(jid) for jid in job_ids]
view.shutdown()  # 非阻塞，可安全重复调用

# 即使控件已 deleteLater() 销毁，凭据仍可安全等待
for h in handles:
    if h is not None:
        assert h.wait(timeout=5.0), h.snapshot()
```

### 3.4 订阅 `loadsDrained`

```python
def on_drained():
    assert view.pending_load_count() == 0
    # 此时该批次对应的 loadFinished / loadFailed / loadCancelled 均已投递

view.loadsDrained.connect(on_drained)
```

## 4. 关键实现与内存保障

1. **先登记后提交**：`load_file()` 在发出 `loadStarted` 前先向 `_active_jobs` 与独立 `_LoadTracker` 登记；若 `loadStarted` 回调中同步调用了 `cancel_load()`、`clear_scene()` 或 `shutdown()`，任务不会再提交到线程池，且立即完成收尾。
2. **提交失败回滚**：`executor.submit()` 抛异常时自动移出活跃表与在途表、标记 `FAILED` 并释放凭据、发出 `loadFailed` 并重新抛出原异常。
3. **统一完成回调**：`Future.add_done_callback()` 统一处理正常完成、异常、排队取消与运行中取消，在锁外发送信号。
4. **轻量历史与及时释放大对象**：`_run_load_worker` 捕获异常后立即清除 `exc.__traceback__ = None`；完成回调立即转移并清空 `job.outcome` 与局部变量 `outcome`、`job.future`，通过 `_load_error_to_dict()` 将错误归一化为纯字符串字典后再经 `Qt.QueuedConnection` 回传（不在跨线程队列信号中传递原始异常对象），已完成句柄只保留 ID、路径、代次、状态、时间戳和错误摘要字符串，避免持有大型 `SceneAsset`、异常 traceback 或 `Future` 闭包引用。
5. **在途与历史分离**：`_inflight_handles` 保存全部在途凭据，`_recent_handles` 仅缓存已完成历史（默认上限 512），不会因最老任务长时间阻塞而导致历史表无限增长。
6. **无循环引用**：`_LoadTracker`、`_AsyncResultBridge`、后台 worker 与销毁钩子均不持有 `VispySceneView` 强引用；`destroyed` 时立即 `detach()` 桥接对象并取消在途任务，避免销毁后回调异常。

## 5. 回归与压力验证

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:PYTHONPATH = '.'
./.venv/Scripts/python.exe -B -m unittest tests/test_m10_scene.py -v
./.venv/Scripts/python.exe -B -m unittest tests/test_m7_engineering_visualization.py -v
```

`tests/test_m10_scene.py` 覆盖：排队取消、重复取消、运行中真实文件句柄取消、读取异常/取消后抛错/提交失败回滚、`loadStarted` 同步重入取消/清空/关闭、非阻塞关闭后完成、控件先销毁后完成、同路径双任务重入、清空后立即重载代次隔离、过期 `loadsDrained` 代次抑制、Windows 每路径 30 次压力循环 + 真实 PCD 循环、`weakref + gc` 内存释放、在途最老任务阻塞下的有界历史淘汰、`_wait_for_handles` 超时多凭据校验以及 30 次创建/异步失败/销毁/`destroyed` 与弱引用回收回归。

## 6. 兼容性与未验边界

- 保留 `VispySceneView` 原有全部公开方法、信号签名及 `qfluentwidgets.components.vispy.scene_view.read_asset` patch 点；M10 本身未修改 `scene_assets.py` 与 `vispy/__init__.py`（后续 M15 集成 `09cede3` 在 `vispy/__init__.py` 补充了 D 批渲染导出，仍未修改 `scene_assets.py`）。
- 未在真实 OpenGL 桌面窗口下重跑 `test_17_real_gl_window_maximize_resize_smoke`（当前环境为 Qt offscreen）。
- 可选依赖 Open3D（压缩 PCD）在当前 `.venv` 中未安装，未验证其底层 C++ 文件句柄释放行为。
- `LoadTaskHandle` 与 `LoadJobState` 目前从 `qfluentwidgets.components.vispy.scene_view` 导出，按范围约定未改动 `vispy/__init__.py`。
