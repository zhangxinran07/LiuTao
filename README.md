# 刘韬 · 高空风力发电模型 · PSS/E 35.5 · 50 Hz

**[刘韬从这里开始｜复制给 Codex 的指令、单机测试程序与整站验收](WTPMSG35_50Hz/WTBTB62_35/single/README.md)**

**[WTBTB62 给刘韬的修改说明、复跑步骤与下一轮任务](WTPMSG35_50Hz/WTBTB62_35/HANDOFF.md)**

当前主模型为 [WTBTB62](WTPMSG35_50Hz/WTBTB62_35)。两套多风轮装置分别接入 2、3 号母线。每套有 12 个独立风轮、俯仰和横滚动态、一回直流系绳及地面构网换流器。额外串接的 PSS/E 原生直流已移除。

## 快速复现

在仓库根目录打开 PowerShell，使用已安装并授权的 PSS/E 35.5 x64 和 Python 3.9 x64。保留整个 50 Hz 目录。

```powershell
Set-Location .\WTPMSG35_50Hz\WTBTB62_35
py -3.9 suite.py prepared
py -3.9 suite.py all
```

- [13 组 PSS/E 复验与曲线](WTPMSG35_50Hz/WTBTB62_35/README.md) · [逐站数据](WTPMSG35_50Hz/WTBTB62_35/results.csv) · [参数及通道](WTPMSG35_50Hz/WTBTB62_35/PARAMETERS.md)
- [50 Hz 总入口及直连 PMSG 对照](WTPMSG35_50Hz/START_HERE_zh.md)
- [此前 WTBTB61 的双交流岛方案](WTPMSG35_50Hz/WTBTB61_35/HANDOFF.md)及[该版 18 组结果](WTPMSG35_50Hz/WTBTB61_35/RESULTS.md)留作对照，仍保留原生直流。新旧模型的接线、容量及控制分工不同。
- 原 60 Hz 目录和[历史版本](https://github.com/zhangxinran07/LiuTao/tree/a84abed)仅用于追溯。请勿跨版本混用 SAV、DYR 和 DLL。

当前结果仅覆盖短时仿真，尚需按实物核实风轮布置、姿态响应、变流器和系绳参数。
