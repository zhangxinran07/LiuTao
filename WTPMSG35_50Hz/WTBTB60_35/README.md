# WTBTB60 旧模型 · 仅供 50 Hz 初始化对照

从上一级运行 `py -3.9 run50.py legacy`。旧 DLL 保留原始行为。50 Hz 下每台轴系功率残差约 −3.193 kW，即使初值标志正常，仍不能用于稳定性结论。请使用 [WTBTB61](../WTBTB61_35/HANDOFF.md) 进行动态仿真。

这里还提供 Intel 运行库和 `case50_WTBTB60.dyr` 模板。重建 WTBTB61 时会替换模板中两台机的记录，保留主网模型和两条 VSCDCT。
