> **历史 60 Hz 资料。** 当前仿真已全部转到 [50 Hz 版交接说明](../WTPMSG35_50Hz/WTBTB61_35/HANDOFF.md)。请从新目录运行。

# 新电脑运行指南：PSS®E 35.5，WTPMSG60 电压调整版

本包整合已在旧电脑通过初始化及约 1 秒无扰动验证的 fix1 源码、最新电压调整算例和运行脚本。没有改动 Fortran 物理方程、原始 DYR、气动表或电压调整脚本。两台 PMSG 位于 15、17 号母线（机组 ID 均为 2），保留两套 VSCDCT 和原同步机控制。这里是源码和输入的完整包，不含 PSS®E、编译器、专有 SDK 或预编译 DLL；SAV、正式运行 DYR 和仿真输出由新电脑生成。

## 1. 安装、检查和解压

用新电脑上实际安装的 PSS®E 35.5 64 位环境，先确认软件能正常启动、授权可用。编译需要该安装自带的用户模型工具和 SDK，以及与其相配的 Intel Fortran 和 Microsoft x64 链接工具。旧电脑实测可用的组合为 Intel Fortran Classic 16.0.110 + Visual Studio 2015 x64 链接环境；这是旧机记录，不是新电脑的唯一组合或官方兼容性承诺。新机不同版本请以安装文档和本机编译器选择为准，不要把 ifx 当作 ifort 直接替换。

建议将 ZIP 内全部文件放在可写目录 `C:\WTPMSG35_60Hz`（也可用 D 盘或其他目录）。确认此目录直接包含 `WTPMSG60.f90`、`voltage_adjusted.raw`、`original_4_7_1.dyr`、`run_in_psse_voltage.py`，没有多套一层同名文件夹。

在 PSS®E GUI 的 **Python 命令输入栏**逐行执行：

```python
import sys, struct, psspy
print(sys.executable, sys.version, struct.calcsize('P') * 8, psspy.__file__)
```

应能导入 psspy，且显示 64 位，模块路径应来自本机的 35.5 安装。项目脚本使用 Python 3.8+ 语法/API；旧电脑使用 PSS®E 对应的 64 位 Python 3.9。优先使用 GUI 自带或正确配置的 Python，不需要给本项目安装 numpy、scipy 等包。

## 2. 可选：先单独验证本体

若有 `ifort`，打开已加载 Intel Fortran 和 Visual Studio x64 环境的 **Windows CMD**（不是 PSS®E 的 Python 栏），执行：

```bat
where ifort
where link
cd /d C:\WTPMSG35_60Hz
test_core_ifort.bat
```

`where link` 应找到 Microsoft 链接工具，并且编译环境目标为 x64。预期看到两条 `PASS`（本体测试与近零无功精度回归）。这个步骤不使用 PSS®E SDK，也不会生成 DLL；若采用另一套编译工具，不能把此批处理的成功当作该工具与 PSS®E 接口兼容的证明。

## 3. 用 35.5 的工具编译 DLL

先关闭 PSS®E，避免旧 DLL 被占用。使用本机 35.5 安装自带的 **Create User DLL / Environment Manager**。旧电脑使用的入口是安装目录下 `PSSPY39\createusrdllw.pyw`；如果新电脑使用别的 Python 版本，按其安装配置选对应入口，不要照搬旧机 Python 或 PSS®E 的路径。可在本机安装目录搜索 `createusrdllw.pyw`，并检查 SDK 是否包含 `COMON4.INS`（旧电脑在 `PSSLIB`）。

如果需要从 CMD 手动启动工具，下面是**路径示例**，两个路径都要替换为你新电脑上的实际位置。用 `python.exe` 启动，便于看到启动错误：

```bat
"C:\实际Python39目录\python.exe" "C:\实际PSSE35.5安装目录\PSSPY39\createusrdllw.pyw"
```

在工具中设置：

| 选项 | 设置 |
|---|---|
| PSS®E 版本 | 本机 35.5 安装 |
| Fortran 工具链 | 本机检测到、能为该 35.5 安装编译的 Intel x64 环境 |
| User Model Fortran Source Files | **只添加** `C:\WTPMSG35_60Hz\WTPMSG60.f90` |
| Module / Object 附加输入 | 留空 |
| Output DLL | `C:\WTPMSG35_60Hz\WTPMSG60.dll` |

点击 **Compile DLL**。确认编译和链接成功、输出文件存在且是本次生成。主源码已包含本体和接口，**不要同时加入 `body60.f90` 或两个测试程序**。也不要把旧的 `WTPMSG35_2.dll` 改名当作这版。工具无法启动、识别不到编译器或找不到 SDK 时，优先记录启动报错/编译日志和 `where ifort`、`where link` 输出；不要先改模型方程。

## 4. 先核对电压调整后的潮流

在新开的 PSS®E 35.5 GUI Python 栏逐行执行（若目录不同，改第一行即可）：

```python
WTPMSG60_ROOT = r"C:\WTPMSG35_60Hz"
exec(open(WTPMSG60_ROOT + r"\verify_voltage_psse35.py", encoding="utf-8").read())
```

脚本分别求解原 RAW 与电压调整 RAW。检查通过时显示 `VOLTAGE CHECK PASSED`，生成 `voltage_comparison.json` 和 `voltage_adjusted_solved.sav`。旧电脑参考：1 号机 Q 从 −38.29 降低吸收量至 −21.94 Mvar，母线电压范围约 0.980～0.993 pu；1、6、8 号机电压设定分别为 0.980、0.990、0.985 pu。该潮流 SAV 不等同于下一步的 PMSG 配套 SAV。

## 5. 运行完整动态模型

关闭上一步会话，再开一个新的 PSS®E 35.5。无需手动加载 SAV、DYR 或 DLL。在 GUI Python 栏逐行执行：

```python
WTPMSG60_ROOT = r"C:\WTPMSG35_60Hz"
exec(open(WTPMSG60_ROOT + r"\run_in_psse_voltage.py", encoding="utf-8").read())
```

脚本读取 `voltage_adjusted.raw`，从潮流重新标定两台 PMSG，设置 15、17 号机的 WMOD、ZR、ZX，保存 `case60_solved.sav` 和 `case60_solved.dyr`。它用 WTPMSG60 替换原 WT4G1/WT4E1，保留两套 VSCDCT，转换网络、初始化并无扰动推进至约 1 秒。注意它从修改 RAW 重建工作点，不读取第 4 步生成的 SAV；也不要误运行原电压对照脚本 `run_in_psse.py`。运行会替换当前内存算例并覆盖同目录的同名生成文件，原 RAW/DYR 输入不会被覆盖。

## 6. 看结果和定位失败

| 文件 | 看什么 |
|---|---|
| `psse_progress.txt` | DLL 加载、模型读取、`INITIAL CONDITIONS CHECK O.K.`、`CHECKPOINT PASSED`（日志有时会缺开头字符 C） |
| `validation_samples.json` | 末时刻约 1 s；15/17 号机所有采样均 `valid=1`、`error=0` |
| `case60_no_disturbance.out` | P、Q、转速、电压等通道的完整时序 |
| `case60_solved.sav` / `case60_solved.dyr` | 配套的潮流工作点和动态记录；运行时还需匹配的 DLL |
| `calibration_solved.json` | 本次潮流对应的模型标定参数 |
| `psse_alert.txt` / `run_exception.txt` | 软件消息；后者只在运行失败时生成 |

旧机实测末时刻为 1.0000535 s，两台机约 0.892048 MW、720 rpm，首末有功变化均小于 0.25 W。新电脑尚需复跑验证。已知原算例存在跨基准电压的普通支路警告、9/14 号可控补偿提示，以及初始表 ANGLE 星号；它们不等同于本次的 PMSG 错误标志。短时无扰动通过也不等于故障验证通过。

若失败，按出错阶段保留：编译阶段发完整编译日志；潮流阶段发 `voltage_progress.txt` 和 `voltage_exception.txt`（如有）；动态阶段发 `psse_progress.txt`、`psse_alert.txt`、`validation_samples.json`（如有）和 `run_exception.txt`（如有）。
