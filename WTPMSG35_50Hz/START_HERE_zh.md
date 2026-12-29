# 50 Hz 算例与复验入口

请保留整个 `WTPMSG35_50Hz`。所有命令从本目录的 PowerShell 启动。实跑环境为 Windows、PSS/E 35.5.0 x64、Python 3.9 x64，需要动态仿真授权。各次仿真分别在新的临时目录运行，控制台会打印结果路径。若系统临时目录包含 PSS/E 不能识别的字符，可把当前会话的 TEMP、TMP 指到可写的英文目录。

## 主模型 WTBTB62

每套 12 风轮，考虑非均匀入流、姿态与共用直流系绳，地面换流器已在自定义模型内部实现。详见[给刘韬的修改说明](WTBTB62_35/HANDOFF.md)、[复验记录和曲线](WTBTB62_35/README.md)。从本目录运行以下命令。

```powershell
py -3.9 WTBTB62_35/suite.py prepared
py -3.9 WTBTB62_35/suite.py all
```

## 对照模型 WTBTB61

```powershell
py -3.9 WTBTB61_35/test_physics.py
py -3.9 WTBTB61_35/suite.py prepared
py -3.9 WTBTB61_35/suite.py
```

依次运行离线检验、随包算例、6 组基础仿真。两台 1 MW 等效机的机侧和网侧由直流环节解耦。每个孤岛由风机网侧换流器构网。请先读[交接说明](WTBTB61_35/HANDOFF.md)和[实跑结果](WTBTB61_35/RESULTS.md)。

## 直连 PMSG 与网络对照

```powershell
py -3.9 verify50.py
py -3.9 run50.py voltage
py -3.9 run50.py pmsg
py -3.9 run50.py original
py -3.9 run50.py legacy
```

| 命令 | 本机复验及输出 |
|---|---|
| verify50.py | 12 组 P/Q、单精度初值、功率平衡和 DYR 替换检查通过。只做离线验证 |
| voltage | 对比原始和调压网络的潮流，输出 [voltage_comparison.json](voltage_comparison.json) 和 voltage_adjusted_solved.sav |
| pmsg | 调压网络上重标定，保存 case50_solved.sav、case50_solved.dyr，直连机无扰动运行 1 s 通过。见[工作点](calibration_solved.json)和[抽样](validation_samples.json) |
| original | 以未调压的 50 Hz 网络独立标定，直连机无扰动运行 1 s 通过。输出文件同名，保留在独立目录 |
| legacy | 旧 WTBTB60 仅核对 50 Hz 初始化。每台轴系残差约 −3192.846 W，禁止用作物理或稳定性依据 |

五对极直连机同步转速为 60 × 50 / 5 = 600 rpm。齿轮比 25，风轮 24 rpm，风速 12.5 m/s，气动查表参数为 1.92。保留原机 Rs、Ld、Lq、磁链和惯量，重算机侧电压基准及等效容量倍数。15、17 号机的倍数约 1149.42、1011.03，用于对齐潮流。它们没有实际台数含义。直连算例用于检验方程，不能代替 BTB 变速机组。

RAW 的 BASFRQ、PSS/E 基频、直连模型 J+7 及 BTB 频率换算统一为 50 Hz。网络沿用原标幺参数，尚待按设备资料核实。重编译两套新 DLL 用 `py -3.9 WTBTB61_35/build.py`，依赖见[技术说明](WTBTB61_35/README.md)。旧模型名中的 60 是历史标识。该目录还提供 Intel 运行库及重建 BTB 算例需要的 DYR 模板。
