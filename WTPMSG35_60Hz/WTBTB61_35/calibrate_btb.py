#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WTBTB61, PSS/E 35.5. 50-unit surface PMSG. See README.md for layout."""

import math
import struct

PI = math.pi
SQRT2 = math.sqrt(2.0)
SQRT3 = math.sqrt(3.0)
SQRT6 = math.sqrt(6.0)

LAMBDA_OPT = 8.75

# S500 气动转矩系数 CT 插值表（论文表 2.3 反推，等效 1MW = 50x 单台）
LAM_TAB = [
    0.0,
    3.7819,
    4.8865,
    5.4508,
    6.2552,
    6.9996,
    7.6599,
    8.2602,
    8.7765,
    9.2327,
    9.4969,
    9.6049,
    9.7010,
    9.7730,
    9.8451,
    9.9051,
    10.0131,
]
CT_TAB = [
    0.0,
    12.590,
    14.617,
    13.949,
    12.646,
    11.631,
    10.828,
    10.181,
    9.582,
    9.109,
    8.491,
    7.916,
    7.363,
    6.916,
    6.514,
    6.164,
    5.561,
]


def FP32(x):
    return struct.unpack("f", struct.pack("f", float(x)))[0]


def ct_of(lam):
    """转矩系数 CT(lam) 线性插值（与 wt_btb_core.btb_ct 一致）。"""
    if not math.isfinite(lam):
        return 0.0
    if lam <= LAM_TAB[0]:
        return 0.0
    if lam >= LAM_TAB[-1]:
        return CT_TAB[-1]
    for i in range(len(LAM_TAB) - 1):
        if LAM_TAB[i] <= lam <= LAM_TAB[i + 1]:
            w = (lam - LAM_TAB[i]) / (LAM_TAB[i + 1] - LAM_TAB[i])
            return CT_TAB[i] + w * (CT_TAB[i + 1] - CT_TAB[i])
    return CT_TAB[-1]


def aero(r_eff, vwind, omega_m, rho_ratio=1.0, ct_scale=1.0):
    """气动：返回 (t_drive, lam, ct)，T_drive = rho_ratio * ct_scale * CT(lam)*v^2。

    rho_ratio = rho/rho0，CT 表在标准海平面密度 rho0 下标定，
    按当前高度密度 rho 缩放（能量分布层次1）。
    ct_scale = 并联台数缩放系数（S500 多机等效并联，CT 表随台数线性放大）。
    """
    if omega_m <= 0.0 or vwind <= 0.0:
        return 0.0, 0.0, 0.0
    lam = omega_m * r_eff / vwind
    ct = ct_of(lam) * ct_scale
    t_drive = rho_ratio * ct * vwind**2
    return t_drive, lam, ct


def machine_ctrl(rs, ld, lq, psi_f, poles, vdc_ref, omega_m, iq):
    """可控整流给定 iq，反解 id(弱磁)/ud/uq/te/pe/pcu/we。"""
    we = poles * omega_m
    ud0, uq0 = we * lq * iq, we * psi_f - rs * iq
    a, b = rs**2 + (we * ld) ** 2, rs * ud0 + we * ld * uq0
    c = ud0**2 + uq0**2 - vdc_ref**2 / 3
    if c > 0 and (b <= 0 or b * b < a * c):
        raise ValueError("No feasible field current")
    id_ = 0.0 if c <= 0 else -c / (b + math.sqrt(b * b - a * c))
    ud = rs * id_ + ud0
    uq = uq0 + we * ld * id_
    te = 1.5 * poles * (psi_f * iq + (ld - lq) * id_ * iq)
    pe = 1.5 * (uq * iq - ud * id_)
    pcu = 1.5 * rs * (id_**2 + iq**2)
    return id_, ud, uq, te, pe, pcu, we


def calibrate(
    vwind=12.5,
    rect_mode=1,
    coupling=0,
    *,
    n_units=50,
    rs=0.002,
    ld=5.0e-5,
    lq=5.0e-5,
    psi_f=0.2352,
    inertia=1.0,
    damping=0.0,
    poles=5,
    rho0=1.225,
    r_eff=0.15,
    z_ref=10.0,
    z_op=500.0,
    shear=1.0 / 7.0,
    k_rho=1.194e-4,
    tau_z=60.0,
    z_min=10.0,
    z_max=8000.0,
    opt_z=0,
    kp_w=10.0,
    ki_w=220.0,
    t_i=5.0e-3,
    alpha=1.660,
    beta=0.840,
    c_dc=0.01,
    vdc_ref=2000.0,
    r_chop=4.0,
    v_chop_on=2200.0,
    v_chop_off=2060.0,
    kp_vdc=1000.0,
    ki_vdc=10000.0,
    q_ref=0.0,
    v_lvrt=0.90,
    k_lvrt=5.0e5,
    p_lvrt_max=2.0e5,
    i_max=1.1,
    a1=0.015779,
    a2=0.000749,
    b0=-0.000028,
    k_veff=0.001,
    p_rated=1.0e6,
    omega_rated=785.398,
    pitch_mode=1,
    turb_mode=0,
    i_ref=0.10,
    turb_f_min=0.05,
    turb_f_max=1.0,
):
    """
    标定 1MW 高空风力发电系统（S500 多机等效并联）稳态运行点。

    输入 vwind 视为「运行高度 z_op 处风速」；层次1 由 z_op 反推参考高度
    风速 v_ref = vwind/(z_op/z_ref)^shear 存入 CON，并计算该高度空气密度
    rho = rho0 - k_rho*z_op，气动转矩按 rho/rho0 缩放。
    层次3 湍流参数（turb_mode/i_ref/turb_f_min/turb_f_max）仅写入 CON/ICON，
    供动态仿真（wt_btb_core 的 btb_turb）使用，标定稳态不叠加脉动。

    返回 dict：con(42 项)、icons(6 项) 与诊断量（含能量分布、湍流）。
    """
    if n_units != 50 or rect_mode != 1 or ld != lq or ki_w <= 0 or ki_vdc <= 0:
        raise ValueError(
            "WTBTB61 requires 50 units, controlled SPMSG and positive integral gains"
        )
    if vwind <= 0.0:
        raise ValueError("vwind must be > 0")
    if (
        pitch_mode not in (0, 1)
        or min(r_eff, c_dc, inertia, vdc_ref, p_rated, poles, psi_f, i_max) <= 0
    ):
        raise ValueError("Invalid machine or controller parameter")
    if z_ref <= 0.0 or z_op <= 0.0 or z_min <= 0.0 or z_max <= z_min:
        raise ValueError("invalid altitude bounds")
    if opt_z not in (0, 1):
        raise ValueError("opt_z must be 0 (fixed) or 1 (optimize)")
    if turb_mode not in (0, 1):
        raise ValueError("turb_mode must be 0 (off) or 1 (harmonic)")
    if i_ref < 0.0 or turb_f_min <= 0.0 or turb_f_max <= turb_f_min:
        raise ValueError("turbulence params invalid: i_ref>=0, 0<turb_f_min<turb_f_max")

    # CT in the 35.5 core is tabulated for exactly 50 units.
    k = 1.0
    # ---- 能量分布层次1：运行高度 -> 密度与风速（与 btb_rho/btb_vwind 一致）----
    z0 = min(max(z_op, z_min), z_max)
    rho = rho0 - k_rho * z0
    if rho < 0.05 * rho0:
        rho = 0.05 * rho0
    v_geo = vwind  # 运行高度处风速（用户输入）
    v_ref = vwind / (z0 / z_ref) ** shear  # 反推参考高度风速（存 CON）
    rho_ratio = rho / rho0
    # 层次2：WPD 最优高度 z*（与 btb_zstar 一致）
    den = k_rho * (1.0 + 3.0 * shear)
    z_star = (3.0 * shear * rho0 / den) if den > 1e-12 else z_op
    wpd = 0.5 * rho * v_geo**3
    # 层次3：湍流强度随高度 I(z) = i_ref*(z_ref/z)^(1/7)（与 btb_turb_i 一致）
    i_z = i_ref * (z_ref / z0) ** (1.0 / 7.0) if z0 > 0 else 0.0

    omega_ref = 0.0
    id_ref = iq_ref = idc = 0.0

    # ---- 可控整流：MPPT 稳态 omega_m = omega_ref（含额定转速上限）----
    omega_m = LAMBDA_OPT * v_geo / r_eff
    if pitch_mode == 1 and omega_m > omega_rated:
        omega_m = omega_rated
    omega_ref = omega_m
    t_drive, lam, ct = aero(r_eff, v_geo, omega_m, rho_ratio, ct_scale=k)
    p_aero_raw = t_drive * omega_m
    k_pitch = 1.0
    # 额定功率限幅（区域3 等效变桨，与 btb_init 一致）
    if pitch_mode == 1 and p_aero_raw > p_rated:
        k_pitch = p_rated / p_aero_raw
        t_drive = t_drive * k_pitch
    # 机械平衡 -> Te = T_drive - B*omega_m
    te = t_drive - damping * omega_m
    iq = te / (1.5 * poles * psi_f)
    id_, ud, uq, te, pe, pcu, we = machine_ctrl(
        rs, ld, lq, psi_f, poles, vdc_ref, omega_m, iq
    )
    id_ref, iq_ref = id_, iq
    x_pi = pe / ki_vdc  # 稳态 P_gsc = Ki*x_pi = Pe
    x_w = iq / ki_w  # 转速环积分稳态 iq = Ki_w*x_w
    idc = 0.0
    f_e = we / (2.0 * PI)
    p_aero = t_drive * omega_m
    resid_torque = t_drive - te - damping * omega_m
    resid_power = p_aero - pe - pcu - damping * omega_m**2
    vdc = vdc_ref
    p_gsc = pe

    if abs(resid_power) > 1e-5 or abs(resid_torque) > 1e-6:
        raise ValueError("Invalid steady-state power/torque")
    con = [
        FP32(x)
        for x in (
            rs,
            ld,
            lq,
            psi_f,
            inertia,
            damping,
            rho0,
            r_eff,
            v_ref,
            c_dc,
            vdc_ref,
            r_chop,
            v_chop_on,
            v_chop_off,
            kp_vdc,
            ki_vdc,
            q_ref,
            v_lvrt,
            k_lvrt,
            p_lvrt_max,
            i_max,
            kp_w,
            ki_w,
            t_i,
            alpha,
            beta,
            a1,
            a2,
            b0,
            k_veff,
            z_ref,
            z_op,
            shear,
            k_rho,
            tau_z,
            z_min,
            z_max,
            p_rated,
            omega_rated,
            i_ref,
            turb_f_min,
            turb_f_max,
        )
    ]
    return {
        "vwind": vwind,
        "rect_mode": rect_mode,
        "coupling": coupling,
        "poles": poles,
        "n_units": n_units,
        "k": k,
        "omega_m": omega_m,
        "lambda": lam,
        "ct": ct,
        "t_drive": t_drive,
        "p_aero": p_aero,
        "id": id_ref,
        "iq": iq_ref,
        "te": te,
        "pe": pe,
        "pcu": pcu,
        "ud": ud,
        "uq": uq,
        "we": we,
        "f_e": f_e,
        "x_w": x_w,
        "vdc": vdc,
        "x_pi": x_pi,
        "p_gsc": p_gsc,
        "idc": idc,
        "omega_ref": omega_ref,
        "id_ref": id_ref,
        "iq_ref": iq_ref,
        "resid_torque": resid_torque,
        "resid_power": resid_power,
        "H_equiv": 0.5 * inertia * omega_m**2 / 1.0e6,
        # 能量分布
        "rho": rho,
        "rho0": rho0,
        "v_geo": v_geo,
        "v_ref": v_ref,
        "z_op": z_op,
        "z_ref": z_ref,
        "shear": shear,
        "k_rho": k_rho,
        "z_star": z_star,
        "wpd": wpd,
        "opt_z": opt_z,
        "p_rated": p_rated,
        "omega_rated": omega_rated,
        "pitch_mode": pitch_mode,
        "k_pitch": k_pitch,
        "p_aero_raw": p_aero_raw,
        # 层次3 湍流
        "turb_mode": turb_mode,
        "i_ref": i_ref,
        "turb_f_min": turb_f_min,
        "turb_f_max": turb_f_max,
        "i_z": i_z,
        "con": con,
        "icons": [poles, rect_mode, coupling, opt_z, pitch_mode, turb_mode],
    }
