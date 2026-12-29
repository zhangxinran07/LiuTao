# LiuTao · 高空风力发电 WTPMSG60 自定义模型（PSS/E 35.5，60 Hz 工况）

## WTBTB61 双交流岛试验版

**[给刘韬的修改说明、PSS/E 复跑步骤与下一轮任务](WTPMSG35_60Hz/WTBTB61_35/HANDOFF.md)**

[运行说明与控制假设](WTPMSG35_60Hz/WTBTB61_35/README.md) · [PSS/E 35.5 复验结果](WTPMSG35_60Hz/WTBTB61_35/RESULTS.md)

新版单独提供源码、DLL、SAV、DYR 和回归测试。下文为原交付包的说明。

刘韬的高空风能发电动态模型代码包：PSS/E 35.5 自定义风机模型 `WTPMSG60`（PMSG 永磁同步发电机组，含气动转矩系数表、机侧/直流/网侧）与一体化 BTB 模型 `WTBTB60`（机侧整流 + 直流电容 + 制动电阻 + 网侧换流器，PSS/E 35.5，`dsusr_35.dll`），以及相应的 60 Hz 算例、初始化与无扰动验证输出。

## 目录

| 路径 | 内容 |
|---|---|
| `WTPMSG35_60Hz/START_HERE_zh.md` | **先看这个**：新电脑 PSS/E 35.5 上编译 DLL、校核潮流、跑完整动态模型的步骤 |
| `WTPMSG35_60Hz/WTPMSG60.f90` | WTPMSG60 自定义模型 Fortran 主源码（本体 + PSS/E 接口，USRMDL IC=1 IT=1 NI=2 NC=11 NS=2 NV=17） |
| `WTPMSG35_60Hz/body60.f90`、`verify60.f90`、`verify_init_precision.f90` | 独立数值/精度测试程序（不含 PSS/E SDK 依赖） |
| `WTPMSG35_60Hz/WTPMSG60.dll` | 预编译好的 35.5 模型动态库（旧电脑编译） |
| `WTPMSG35_60Hz/calibrate60.py`、`calibration_solved.json` | 60 Hz 工作点标定（潮流 → 每台机 P/Q、V、转速 720 rpm、气动 s） |
| `WTPMSG35_60Hz/run_in_psse_voltage.py` | 电压调整版完整动态运行脚本（PSS/E 35.5 GUI Python 栏里 `exec`） |
| `WTPMSG35_60Hz/run_in_psse.py` | 电压对照版运行脚本（仅做对照用） |
| `WTPMSG35_60Hz/verify_voltage_psse35.py` | 潮流校核脚本（原 RAW vs 电压调整 RAW） |
| `WTPMSG35_60Hz/original_4_7.raw`、`original_4_7_1.dyr`、`voltage_adjusted.raw` | 原始算例与电压调整后的算例（4_7_1 系统，14 母线） |
| `WTPMSG35_60Hz/case60_solved.sav`、`case60_solved.dyr`、`case60_no_disturbance.out` | 已求解潮流 / 动态数据 / 无扰动约 1 s 输出 |
| `WTPMSG35_60Hz/validation_samples.json`、`psse_progress.txt`、`psse_alert.txt` | 动态运行验证采样与日志（末时刻 15/17 号机 valid=1、error=0） |
| `WTPMSG35_60Hz/WTBTB60_35/README_zh.txt` | BTB 模型说明：DYR 替换、初始化检查、参数与边界 |
| `WTPMSG35_60Hz/WTBTB60_35/dsusr_35.dll`、`case60_WTBTB60.dyr` | 一体化 BTB 模型的 35.5 DLL 与动态数据 |
| `WTPMSG35_60Hz/WTBTB60_35/check_init.py` | 在 PSS/E 35.5 里检查 BTB 模型初始化（只加载 DLL、DYR、做 CONG/CONL/STRT_2，不推进） |
| `WTPMSG35_60Hz/WTBTB60_35/init_uqgoc0_0/`、`init_2g4_ntix/` | BTB 初始化输出：`init.json`（两台机 valid=1、error=0，P/Q、V、Vdc≈2000 V）、`progress.txt`、`btb_init.out` |
| `WTPMSG35_60Hz/aero_pdf_digitized.csv` | 气动转矩系数 CT 插值表（原 PDF 曲线数字化） |
| `WTPMSG35_60Hz/offline_screening.json`、`changes.json`、`provenance.json`、`verification_details.json` | 离线筛查、改动记录、来源说明、验证残差 |

## 模型要点（来自源码与说明）

- **WTPMSG60**：PMSG 永磁同步发电机 + 气动转矩系数表（CT 插值），60 Hz、p=5 → 720 rpm；PDF 的 Rs/Ld/Lq/psi/J/p 与 G=25 保留；固定风速 12.5 m/s。
- 15、17 号母线各一台 PMSG（机组号均为 2），保留两套 VSCDCT 与原同步机控制；WMOD=0（按常规电机处理）。
- 潮流工作点：15/17 号机 P≈0.8920476 MW、Q≈0.0002322 Mvar、V=0.99 pu（由标定反算写入 DYR）。
- **WTBTB60**：一台机含机侧整流、直流电容、制动电阻、网侧换流器；外部两条 VSCDCT 仍是独立输电链路；1 MW 等效（50 台 20 kW 并联）。`case60_WTBTB60.dyr` 只替换 15、17 号机 ID 2。
- **已知边界**：BTB 初始化有 K+8 时钟状态初值告警（时钟导数恒为 1，属正常）；`INITIAL CONDITIONS SUSPECT` 会列出它。DYR 替换不能保证孤岛动态稳定。不能把 6 Hz 或其他频率的仿真结果当作设备定值。

## 怎么复现（在 PSS/E 35.5、64 位环境）

1. 把包解压到 `C:/WTPMSG35_60Hz`（或其它可写目录，脚本用 `WTPMSG60_ROOT` 指过去）。
2. 按 `START_HERE_zh.md`：先用 `verify_voltage_psse35.py` 校核潮流（应显示 `VOLTAGE CHECK PASSED`）。
3. 在新开的 PSS/E 35.5 GUI Python 栏运行 `run_in_psse_voltage.py`（重建工作点、加载 DLL、初始化、推进约 1 s）。
4. 看 `psse_progress.txt`（`INITIAL CONDITIONS CHECK O.K.`、`CHECKPOINT PASSED`）与 `validation_samples.json`。
5. BTB 模型：新开会话，`exec(open(r"...\WTBTB60_35\check_init.py", encoding="utf-8").read())`，看 `init_uqgoc0_0/init.json`。

> 注意：`run_in_psse.py` / `run_in_psse_voltage.py` 的默认路径是 `D:/WTPMSG35_60Hz`，目录不同时先在 PSS/E Python 栏设 `WTPMSG60_ROOT`。
> 重跑会覆盖同目录同名生成文件；`original_*.raw/dyr` 等输入不会被覆盖。

离线分析只需要 Python 3（标准库即可，不需要 numpy/scipy）：`python verify60.py` 可做一次独立的数值核对；`calibrate60.py` 可单独重算标定。
