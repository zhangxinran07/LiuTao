PSS®E 35.5 x64 | 4_7_1 系统 | 只替换 15、17 号母线 ID 2

一、选择文件
1. case60_WTBTB60.dyr 是完整动态数据。适用基准是 15、17 号机端
   均为 0.99 pu、各 P=0.892047584 MW、Q=0.000232225255 Mvar 的已解潮流。
   本次未收到电脑上生成的 case60_solved.dyr 原件。用原工程的 4_7_1(2).dyr、
   calibrate60.py、原气动表和既有潮流日志重建旧记录后替换。其余 14 条
   （GENTPJ1、PSS2A、IEEEX1、IEESGO 各 3 条，VDC1/VDC2 的 VSCDCT 各 1 条）
   与原始 DYR 对应记录逐字节一致。没有改写任何 RAW、SAV 或母线 Code。
2. 如果你电脑上的 DYR 有额外修改，或是另一工况（含 1.05 pu），建议直接
   拖动你实际的旧 case60_solved.dyr 到 replace_dyr.cmd 图标上。需要 py -3.9。
   也可在下述目录结构下直接双击该 cmd，默认读取上一层的 case60_solved.dyr。
   它只识别之前脚本的 WTPMSG60 1 1 2 11 2 17 格式，按原记录 J+8、J+9 的
   P、Q 重新标定。输出在原 DYR 同目录，以 _WTBTB60.dyr 结尾；重名自动加序号。
   原 DYR 不覆盖。若超出此 1 MW 模板、记录缺失或重复则停止，请核实实际潮流。
   仅修改 DYR 不能改变电压设定，也不能解除潮流越限或替代 1.05 pu 工况检查。
3. 将压缩包解压到 D:\WTPMSG35_60Hz\，应有：
   D:\WTPMSG35_60Hz\case60_solved.sav       （你已有、CONG 之前的已解 SAV）
   D:\WTPMSG35_60Hz\WTBTB60_35\case60_WTBTB60.dyr
   D:\WTPMSG35_60Hz\WTBTB60_35\dsusr_35.dll
   D:\WTPMSG35_60Hz\WTBTB60_35\check_init.py
   只需 DYR 时，直接取出上述 DYR 即可。DLL、两个 Intel 运行库和 calibrate_btb.py
   均来自你提供的 WTBTB60_详细模型.zip，未改动。不要使用 36 版 dsusr.dll。

二、可选：在 PSS®E 35.5 中检查初始化
1. 先保存正在编辑的工作，开一个新的 PSS®E 会话。只加载本包 dsusr_35.dll，
   它同时导出了 WTBTB60、TTBTB60 和旧模型入口；避免同时加载 WTPMSG60.dll。
   不要运行旧 run_in_psse_voltage.py 或 run_in_psse_105.py 来加载新模型，
   旧脚本会重新生成旧 DYR，且旧 VAR 通道偏移不适用。
2. 使用包内现成 DYR 和默认路径的 SAV 时，在 PSS®E 的 Python 输入栏执行：
   exec(open(r"D:\WTPMSG35_60Hz\WTBTB60_35\check_init.py", encoding="utf-8").read())
   若用自己刚刚转换的 DYR，请在执行上面命令前，分别设置实际路径，例如：
   BTB_DYR = r"D:\WTPMSG35_60Hz\case60_solved_WTBTB60.dyr"
   BTB_SAV = r"D:\WTPMSG35_60Hz\case60_solved.sav"
   若工具目录不同，也要设置 BTB_ROOT 为工具文件夹的路径，并调整 exec 的路径。
3. 脚本重新读取 SAV，检查 P/Q、机组基准、WMOD、参数和运行范围，加载 DLL、
   DYR，执行 CONG/CONL、ORDR/FACT/TYSL，建通道并执行 STRT_2。只到初始化，
   不推进仿真。转换仅发生在内存，不保存 SAV。结果写入新的 init_* 子目录。
   查看 init.json、progress.txt、alert.txt、report.txt；异常时有 error.txt。
   两机分别核对 valid=1、error=0、P/Q、V、直流电压约 2000 V；同时检查网络收敛、
   所有初值告警和电压参考。K+8 是模型时钟，导数恒为 1；不能将其他初值告警
   归因于该时钟。状态 K 是机械转速，K+1 是直流电压，不再是旧模型的电角。

三、参数与边界
• 两条记录均为 USRMDL，IC/IT/NI/NC/NS/NV = 1/1/6/42/9/34，
  ICON=5 1 0 0 0 0。使用可控整流 MPPT；耦合、高度寻优、额定限幅、湍流均关。
• 保留附件 50 台等效的 1 MW 参数。附件默认风速 12.5 m/s 时模型给出
  1.043796 MW；为匹配已有潮流，反求 500 m 高度固定风速 11.862642 m/s，
  写入 J+8 的是 10 m 参考风速 6.783775 m/s。J+16 采用 232.22525 var。
  这是匹配旧出力的设定值，不是实测风速。按附件给出的 1.5 MVA 示例基准和
  1.1 pu 电流限值折算到原机组 55/50 MVA，J+20 为 0.030/0.033 pu。
  原 SAV 的 ZR、ZX、机组容量和出力限值未重设，不能当成实测变流器参数。
• WTBTB60 内含机侧整流、直流电容、制动电阻和网侧换流器，外部两条 VSCDCT
  仍是独立的输电链路。原 15–16、17–18 为两个独立交流区，15、17 在潮流时是
  平衡节点。附件的并网电流源没有独立的成网角度控制；需核实每个交流区是否有
  电压/频率参考。勿直接把两台平衡机改为 PQ/PV。DYR 替换不能保证孤岛动态稳定。
• 离线复算：按附件方程，参考点每台 P_aero≈890451 W、Pe≈892048 W、
  Pcu≈1596 W，稳态 P_aero−Pe−Pcu≈−3193 W（VAR L+12）。该工况下原公式
  将定子电阻项计入正输出，需复核电流方向和铜耗符号。未更改附件的源码或 DLL。
• 已离线核对记录数量、参数、稳态出力和 DLL 导出名。检查脚本仅做过模拟接口
  流程检查，尚未在本算例的 PSS®E 35.5 中验证 DLL 加载、初始化或动态运行。
