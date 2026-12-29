# 刘韬 · 高空风力发电模型 · PSS/E 35.5 · 50 Hz

**[给刘韬的修改说明、复跑步骤和下一轮任务](WTPMSG35_50Hz/WTBTB61_35/HANDOFF.md)**

当前仿真统一用 [WTPMSG35_50Hz](WTPMSG35_50Hz)。主模型为 WTBTB61 双交流岛构网试验版。直连永磁机、原始网络、调压潮流和旧模型初始化对照也都使用 50 Hz。

## 快速复现

在仓库根目录打开 PowerShell，使用已安装并授权的 PSS/E 35.5 x64 和 Python 3.9 x64。

```powershell
Set-Location .\WTPMSG35_50Hz\WTBTB61_35
py -3.9 test_physics.py
py -3.9 suite.py prepared
```

- [50 Hz 总入口与直连机复验](WTPMSG35_50Hz/START_HERE_zh.md)
- [BTB 控制、参数、重编译](WTPMSG35_50Hz/WTBTB61_35/README.md)
- [PSS/E 实跑结果](WTPMSG35_50Hz/WTBTB61_35/RESULTS.md) · [18 组数据](WTPMSG35_50Hz/WTBTB61_35/results.csv)

17 组通过。旧求解设置下的无功压力对照 `ref_q` 未收敛。小扰动结果不能推断持续功率失配下的孤岛稳定性。

原 60 Hz 目录仅用于历史追溯。[此前的整套说明与版本](https://github.com/zhangxinran07/LiuTao/tree/a84abed) 可供对照。请勿跨目录混配模型库和算例。
