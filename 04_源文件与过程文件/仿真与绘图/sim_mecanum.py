# -*- coding: utf-8 -*-
"""
四麦克纳姆轮全方位移动机器人 —— 数值仿真
内容：
  1) 车轮转速环：开环 / 增量式PID / 增量式PID+前馈 阶跃与负载扰动响应
  2) 轨迹跟踪：传统PID 与 积分滑模(ISMC) 在车轮打滑、外部扰动下的“8”字轨迹跟踪
  3) 航向估计：编码器里程计 / 陀螺仪积分 / 打滑检测卡尔曼融合
运行：python sim_mecanum.py   （图片输出到 ../figures，统计结果输出 results.json）
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "..", "figures")
os.makedirs(FIG, exist_ok=True)

# ---------------- 期刊作图规范：黑白、线型区分、6号字(7.5pt)、刻度朝内 ----------------
plt.rcParams.update({
    "font.family": ["Times New Roman", "SimSun"],
    "mathtext.fontset": "custom",
    "mathtext.rm": "Times New Roman",
    "mathtext.it": "Times New Roman:italic",
    "mathtext.bf": "Times New Roman:bold",
    "mathtext.fallback": "stix",
    "font.size": 7.5,
    "axes.linewidth": 0.6,
    "lines.linewidth": 0.9,
    "xtick.direction": "in",
    "ytick.direction": "in",
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "xtick.major.size": 2.5,
    "ytick.major.size": 2.5,
    "legend.frameon": False,
    "legend.fontsize": 7,
    "axes.unicode_minus": False,
    "savefig.dpi": 600,
})
CM = 1 / 2.54

# ---------------- 机器人参数 ----------------
r = 0.05          # 车轮半径 /m
a = 0.16          # 轮心到质心纵向距离 /m
b = 0.14          # 轮心到质心横向距离 /m
L = a + b
K_m = 24.0        # 电机稳态增益：满占空比对应车轮转速 /(rad/s)
tau = 0.10        # 电机-车轮机电时间常数 /s
CPR = 1560        # 车轮每转编码器计数（13线×4倍频×减速比30）
DT = 0.001        # 物理仿真步长 /s
TS_IN = 0.01      # 转速环周期 /s
TS_OUT = 0.02     # 位姿环周期 /s
W_MAX = 24.0      # 车轮转速上限 /(rad/s)
KP_W, KI_W = 0.080, 1.50   # 转速环（带前馈）PID 参数
ZH = dict(family="SimSun")  # 含中文且含公式的标签：中文宋体，公式 Times


def ik(v):
    """逆运动学：机体速度[vx, vy, wz] -> 四轮角速度[w1..w4]（1左前 2右前 3左后 4右后）"""
    vx, vy, wz = v
    return np.array([vx - vy - L * wz, vx + vy + L * wz,
                     vx + vy - L * wz, vx - vy + L * wz]) / r


def fk(w):
    """正运动学：四轮角速度 -> 机体速度"""
    return r / 4 * np.array([w.sum(), -w[0] + w[1] + w[2] - w[3],
                             (-w[0] + w[1] - w[2] + w[3]) / L])


def rot(th):
    c, s = np.cos(th), np.sin(th)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


class IncPID:
    """增量式PID + 速度前馈 + 积分限幅抗饱和
    带前馈时比例项作用于测量值（比例先行），避免设定值突变引起的比例冲击"""

    def __init__(self, kp, ki, kd, kff):
        self.kp, self.ki, self.kd, self.kff = kp, ki, kd, kff
        self.e1 = self.e2 = 0.0
        self.y1 = self.y2 = 0.0
        self.ui = 0.0

    def step(self, ref, meas):
        e = ref - meas
        if self.kff > 0:
            dp = -(meas - self.y1)
            dd = -(meas - 2 * self.y1 + self.y2)
        else:
            dp = e - self.e1
            dd = e - 2 * self.e1 + self.e2
        du = self.kp * dp + self.ki * TS_IN * e + self.kd * dd
        self.e2, self.e1 = self.e1, e
        self.y2, self.y1 = self.y1, meas
        uff = self.kff * ref
        self.ui = np.clip(self.ui + du, -1 - uff, 1 - uff)
        return float(np.clip(self.ui + uff, -1, 1))


class Wheels:
    """四个直流减速电机+车轮：一阶模型，含负载扰动与编码器量化"""

    def __init__(self, n=4):
        self.w = np.zeros(n)
        self.ang = np.zeros(n)
        self.cnt_last = np.zeros(n)

    def step(self, u, load=0.0):
        self.w += DT / tau * (K_m * (np.asarray(u) - load) - self.w)
        self.ang += self.w * DT

    def measure(self):
        cnt = np.floor(self.ang / (2 * np.pi) * CPR)
        wm = (cnt - self.cnt_last) * 2 * np.pi / CPR / TS_IN
        self.cnt_last = cnt
        return wm


# =====================================================================
# 1 转速环阶跃 + 负载扰动
# =====================================================================
def speed_loop():
    T = 1.4
    cases = {
        "开环": IncPID(0, 0, 0, 1 / K_m),
        "PID": IncPID(0.045, 0.9, 0.0, 0.0),
        "PID+前馈": IncPID(KP_W, KI_W, 0.0, 1 / K_m),
    }
    out = {}
    for name, pid in cases.items():
        wh = Wheels(1)
        t_log, w_log = [], []
        u = 0.0
        wm = 0.0
        n_in = int(TS_IN / DT)
        for k in range(int(T / DT)):
            t = k * DT
            ref = 15.0 if t >= 0.1 else 0.0
            load = 0.18 if 0.7 <= t < 1.1 else 0.0
            if k % n_in == 0:
                wm = wh.measure()[0]
                u = pid.step(ref, wm)
            wh.step([u], load)
            t_log.append(t)
            w_log.append(wh.w[0])
        out[name] = (np.array(t_log), np.array(w_log))
    t = out["开环"][0]
    ref = np.where(t >= 0.1, 15.0, 0.0)

    # 指标
    stats = {}
    for name, (tt, ww) in out.items():
        m = (tt >= 0.1) & (tt < 0.7)
        tr = tt[m][np.argmax(ww[m] >= 0.9 * 15)] - 0.1 if (ww[m] >= 0.9 * 15).any() else None
        mpk = (ww[m].max() - 15) / 15 * 100
        ss = abs(ww[(tt > 0.6) & (tt < 0.7)].mean() - 15) / 15 * 100
        md = (tt >= 0.7) & (tt < 1.1)
        drop = (15 - ww[md].min()) / 15 * 100
        rec = ww[(tt > 1.0) & (tt < 1.1)].mean()
        stats[name] = dict(rise=tr, overshoot=mpk, ss_err=ss, drop=drop, w_before_release=rec)

    fig, ax = plt.subplots(figsize=(8.2 * CM, 5.0 * CM))
    ax.plot(t, ref, color="k", ls=":", lw=0.8, label="参考转速")
    ax.plot(*out["开环"], color="k", ls="--", lw=0.8, label="开环")
    ax.plot(*out["PID"], color="k", ls="-.", lw=0.8, label="增量式PID")
    ax.plot(*out["PID+前馈"], color="k", ls="-", lw=1.0, label="增量式PID+前馈")
    ax.axvspan(0.7, 1.1, color="0.88", lw=0)
    ax.text(0.9, 17.2, "负载扰动", ha="center")
    ax.set_xlim(0, T)
    ax.set_ylim(0, 18.5)
    ax.set_xlabel(r"时间 $t\mathrm{/s}$", **ZH)
    ax.set_ylabel(r"车轮转速 $\omega\mathrm{/(rad\cdot s^{-1})}$", **ZH)
    ax.legend(loc="lower center", ncol=1, handlelength=2.6, bbox_to_anchor=(0.42, 0.02))
    fig.tight_layout(pad=0.3)
    fig.savefig(os.path.join(FIG, "fig_speed_step.png"))
    plt.close(fig)
    return stats


# =====================================================================
# 2 轨迹跟踪：PID vs 积分滑模
# =====================================================================
T_TRK = 20.0
W0 = 2 * np.pi / T_TRK


def traj(t):
    q = np.array([1.2 * np.sin(W0 * t), 0.6 * np.sin(2 * W0 * t), 0.5 * np.sin(W0 * t)])
    dq = np.array([1.2 * W0 * np.cos(W0 * t), 1.2 * W0 * np.cos(2 * W0 * t), 0.5 * W0 * np.cos(W0 * t)])
    return q, dq


def slip_profile(t, rng_phase):
    s = 0.02 + 0.01 * np.sin(2 * np.pi * 0.7 * t + rng_phase)
    if 6.0 <= t < 9.0:          # 低附着路面：左侧两轮严重打滑
        s = s.copy()
        s[[0, 2]] = 0.30
    return s


def ext_dist(t):
    if 12.0 <= t < 15.0:        # 外部侧向推力等效速度扰动（世界坐标）
        return np.array([0.06, -0.05, 0.08])
    return np.zeros(3)


def tracking(ctrl, seed=1):
    rng = np.random.default_rng(seed)
    phase = rng.uniform(0, 2 * np.pi, 4)
    q = np.array([-0.08, 0.06, 0.12])     # 初始位姿偏差
    wh = Wheels(4)
    pids = [IncPID(KP_W, KI_W, 0.0, 1 / K_m) for _ in range(4)]
    w_ref = np.zeros(4)
    u = np.zeros(4)
    ei = np.zeros(3)
    n_in, n_out = int(TS_IN / DT), int(TS_OUT / DT)
    lam, Kp, Ki = 1.5, 1.5, 0.6
    ks = np.array([0.12, 0.12, 0.15])
    phi = 0.01
    log = {k: [] for k in ["t", "q", "qd", "e", "wref", "wm", "slip", "wz_true", "wz_enc"]}
    wm = np.zeros(4)
    for k in range(int(T_TRK / DT) + 1):
        t = k * DT
        qd, dqd = traj(t)
        if k % n_out == 0:
            qm = q + rng.normal(0, [0.002, 0.002, 0.004])
            e = qd - qm
            e[2] = (e[2] + np.pi) % (2 * np.pi) - np.pi
            ei += e * TS_OUT
            if ctrl == "PID":
                dqc = dqd + Kp * e + Ki * ei
            else:
                s = e + lam * ei
                dqc = dqd + lam * e + ks * np.tanh(s / phi)
            v_body = rot(qm[2]).T @ dqc
            w_ref = np.clip(ik(v_body), -W_MAX, W_MAX)
        if k % n_in == 0:
            wm = wh.measure()
            u = np.array([pids[i].step(w_ref[i], wm[i]) for i in range(4)])
        wh.step(u)
        sl = slip_profile(t, phase)
        v_act = fk(wh.w * (1 - sl))
        dq = rot(q[2]) @ v_act + ext_dist(t)
        if k % 10 == 0:
            e_true = qd - q
            log["t"].append(t); log["q"].append(q.copy()); log["qd"].append(qd)
            log["e"].append(e_true); log["wref"].append(w_ref.copy()); log["wm"].append(wm.copy())
            log["slip"].append(sl); log["wz_true"].append(dq[2]); log["wz_enc"].append(fk(wm)[2])
        q = q + dq * DT
    return {k: np.array(v) for k, v in log.items()}


def tracking_figs(lp, ls_):
    # 轨迹
    fig, ax = plt.subplots(figsize=(8.2 * CM, 6.0 * CM))

    def draw(axx, lw=0.8):
        axx.plot(lp["qd"][:, 0], lp["qd"][:, 1], color="k", ls=":", lw=lw + 0.2, label="期望轨迹")
        axx.plot(lp["q"][:, 0], lp["q"][:, 1], color="k", ls="--", lw=lw, label="PID")
        axx.plot(ls_["q"][:, 0], ls_["q"][:, 1], color="k", ls="-", lw=lw, label="积分滑模")

    draw(ax)
    ax.plot(lp["q"][0, 0], lp["q"][0, 1], "ko", ms=2.5, mfc="w")
    ax.annotate("起点", xy=(lp["q"][0, 0], lp["q"][0, 1]), xytext=(0.3, -0.08),
                arrowprops=dict(arrowstyle="-", lw=0.5))
    # 工况标注
    m = (lp["t"] >= 6) & (lp["t"] < 9)
    i0 = np.where(m)[0][len(np.where(m)[0]) // 2]
    ax.annotate("打滑区段", xy=(lp["qd"][i0, 0], lp["qd"][i0, 1]), xytext=(0.72, -0.93),
                arrowprops=dict(arrowstyle="->", lw=0.5))
    m = (lp["t"] >= 12) & (lp["t"] < 15)
    i1 = np.where(m)[0][len(np.where(m)[0]) // 2]
    ax.annotate("外部扰动", xy=(lp["qd"][i1, 0], lp["qd"][i1, 1]), xytext=(-1.38, 0.80),
                arrowprops=dict(arrowstyle="->", lw=0.5))
    ax.set_xlabel(r"$X\mathrm{/m}$")
    ax.set_ylabel(r"$Y\mathrm{/m}$")
    ax.set_xlim(-1.45, 1.45)
    ax.set_ylim(-1.0, 0.95)
    ax.legend(loc="lower center", ncol=1, handlelength=2.4, bbox_to_anchor=(0.5, 0.0), labelspacing=0.2)
    # 局部放大：打滑区段
    eP = np.hypot(lp["e"][:, 0], lp["e"][:, 1])
    m = (lp["t"] >= 6) & (lp["t"] < 9.5)
    im = np.where(m)[0][np.argmax(eP[m])]
    x0 = 0.5 * (lp["qd"][im, 0] + lp["q"][im, 0])
    y0 = 0.5 * (lp["qd"][im, 1] + lp["q"][im, 1])
    ins = ax.inset_axes([0.38, 0.72, 0.26, 0.26])
    draw(ins, lw=0.7)
    ins.set_xlim(x0 - 0.11, x0 + 0.11)
    ins.set_ylim(y0 - 0.07, y0 + 0.07)
    ins.set_xticks([])
    ins.set_yticks([])
    for sp in ins.spines.values():
        sp.set_linewidth(0.5)
    ax.indicate_inset_zoom(ins, edgecolor="k", lw=0.5, alpha=1)
    fig.tight_layout(pad=0.3)
    fig.savefig(os.path.join(FIG, "fig_traj.png"))
    plt.close(fig)

    # 误差
    fig, axs = plt.subplots(2, 1, figsize=(8.2 * CM, 6.6 * CM), sharex=True)
    for lg, ls, lab in [(lp, "--", "PID"), (ls_, "-", "积分滑模")]:
        ep = np.hypot(lg["e"][:, 0], lg["e"][:, 1]) * 1000
        axs[0].plot(lg["t"], ep, color="k", ls=ls, lw=0.8, label=lab)
        axs[1].plot(lg["t"], np.degrees(lg["e"][:, 2]), color="k", ls=ls, lw=0.8, label=lab)
    for ax in axs:
        ax.axvspan(6, 9, color="0.88", lw=0)
        ax.axvspan(12, 15, color="0.93", lw=0)
    axs[0].set_ylim(0, 60)
    axs[0].set_ylabel(r"位置误差 $e_\mathrm{p}\mathrm{/mm}$", **ZH)
    axs[0].text(7.5, 50, "打滑", ha="center")
    axs[0].text(13.5, 50, "外部扰动", ha="center", va="center")
    axs[1].legend(loc="lower right", handlelength=2.4, ncol=2, bbox_to_anchor=(1.0, 0.0))
    axs[1].set_ylabel(r"航向误差 $e_\theta\mathrm{/(°)}$", **ZH)
    axs[1].set_xlabel(r"时间 $t\mathrm{/s}$", **ZH)
    axs[1].set_xlim(0, T_TRK)
    fig.tight_layout(pad=0.3, h_pad=0.4)
    fig.align_ylabels(axs)
    fig.savefig(os.path.join(FIG, "fig_err.png"))
    plt.close(fig)


def err_stats(lg):
    ep = np.hypot(lg["e"][:, 0], lg["e"][:, 1])
    eth = np.abs(lg["e"][:, 2])
    st = lg["t"] >= 2.0                      # 剔除初始收敛段
    sl = (lg["t"] >= 6) & (lg["t"] < 9)
    ex = (lg["t"] >= 12) & (lg["t"] < 15)
    conv = lg["t"][np.argmax(ep < 0.005)]
    return dict(
        rmse_p_mm=float(np.sqrt(np.mean(ep[st] ** 2)) * 1000),
        max_p_mm=float(ep[st].max() * 1000),
        max_p_slip_mm=float(ep[sl].max() * 1000),
        max_p_ext_mm=float(ep[ex].max() * 1000),
        rmse_th_deg=float(np.degrees(np.sqrt(np.mean(eth[st] ** 2)))),
        max_th_deg=float(np.degrees(eth[st].max())),
        conv_time_s=float(conv),
    )


# =====================================================================
# 3 航向估计：编码器 / 陀螺仪 / 打滑检测卡尔曼融合
# =====================================================================
def heading_est(lg, seed=7):
    """陀螺仪零偏的零速修正(ZUPT)卡尔曼估计 + 编码器/陀螺仪角速度残差打滑检测"""
    rng = np.random.default_rng(seed)
    t = lg["t"]
    dt = t[1] - t[0]
    n0 = int(2.0 / dt)                            # 运动前 2 s 静止（零速修正窗口）
    wz = np.r_[np.zeros(n0), lg["wz_true"]]
    wz_enc = np.r_[np.zeros(n0), lg["wz_enc"]]
    static = np.r_[np.ones(n0, bool), np.zeros(len(t), bool)]
    bias = np.deg2rad(0.12)                       # 陀螺零偏 0.12°/s
    sg = np.deg2rad(0.08)                         # 陀螺角速度噪声
    wz_g = wz + bias + rng.normal(0, sg, len(wz))
    # 卡尔曼：状态 x=[theta, b]；静止时量测 z1 = wz_g = b + v，theta 伪量测为 0
    x = np.zeros(2)
    P = np.diag([1e-6, np.deg2rad(0.5) ** 2])
    Q = np.diag([(sg * dt) ** 2, (np.deg2rad(0.001)) ** 2 * dt])
    H = np.array([[1.0, 0.0], [0.0, 1.0]])
    Rm = np.diag([np.deg2rad(0.01) ** 2, sg ** 2])
    th_kf = np.zeros(len(wz))
    bhat = np.zeros(len(wz))
    for k in range(len(wz)):
        F = np.array([[1, -dt], [0, 1]])
        x = np.array([x[0] + (wz_g[k] - x[1]) * dt, x[1]])
        P = F @ P @ F.T + Q
        if static[k]:
            z = np.array([0.0, wz_g[k]])
            S = H @ P @ H.T + Rm
            Kg = P @ H.T @ np.linalg.inv(S)
            x = x + Kg @ (z - H @ x)
            P = (np.eye(2) - Kg @ H) @ P
        th_kf[k] = x[0]
        bhat[k] = x[1]
    # 打滑检测：0.2 s 滑动平均后的编码器与陀螺(去零偏)横摆角速度残差
    win = np.ones(20) / 20
    res = np.convolve(wz_enc - (wz_g - bhat), win, mode="full")[:len(wz)]
    flag = np.abs(res) > np.deg2rad(5.0)
    # 截取运动段
    sel = ~static
    th_true = np.cumsum(wz[sel]) * dt
    th_enc = np.cumsum(wz_enc[sel]) * dt
    th_gyr = np.cumsum(wz_g[sel]) * dt            # 未补偿零偏的直接积分
    th_kf = th_kf[sel] - th_kf[sel][0] + wz_g[sel][0] * 0
    th_kf = np.cumsum(wz_g[sel] - bhat[sel]) * dt
    flag = flag[sel]

    fig, ax = plt.subplots(figsize=(8.2 * CM, 4.8 * CM))
    ax.plot(t, np.degrees(th_enc - th_true), color="k", ls="--", lw=0.8, label="编码器里程计")
    ax.plot(t, np.degrees(th_gyr - th_true), color="k", ls="-.", lw=0.8, label="陀螺仪积分")
    ax.plot(t, np.degrees(th_kf - th_true), color="k", ls="-", lw=1.0, label="零速修正KF")
    ax.axvspan(6, 9, color="0.88", lw=0)
    ax.text(7.5, 27.5, "打滑", ha="center")
    ax.axhline(0, color="k", lw=0.4)
    ax.set_xlim(0, T_TRK)
    ax.set_xlabel(r"时间 $t\mathrm{/s}$", **ZH)
    ax.set_ylabel(r"航向估计误差 $\Delta\theta\mathrm{/(°)}$", **ZH)
    ax.legend(loc="upper left", handlelength=2.0, bbox_to_anchor=(0.0, 0.9))
    ax.set_ylim(-2, 30)
    fig.tight_layout(pad=0.3)
    fig.savefig(os.path.join(FIG, "fig_heading.png"))
    plt.close(fig)
    sl = (t >= 6) & (t < 9)
    return dict(
        enc_final_deg=float(np.degrees(th_enc[-1] - th_true[-1])),
        gyr_final_deg=float(np.degrees(th_gyr[-1] - th_true[-1])),
        kf_final_deg=float(np.degrees(th_kf[-1] - th_true[-1])),
        kf_max_deg=float(np.degrees(np.abs(th_kf - th_true).max())),
        enc_max_deg=float(np.degrees(np.abs(th_enc - th_true).max())),
        gyr_max_deg=float(np.degrees(np.abs(th_gyr - th_true).max())),
        slip_detect_rate=float(flag[sl].mean()),
        bias_true_dps=0.12,
        bias_est_dps=float(np.degrees(bhat[n0 - 1])),
        false_alarm_rate=float(flag[~sl].mean()),
    )


def wheel_ref_fig(lg):
    fig, ax = plt.subplots(figsize=(8.2 * CM, 4.6 * CM))
    styles = ["-", "--", "-.", ":"]
    for i in range(4):
        ax.plot(lg["t"], lg["wref"][:, i], color="k", ls=styles[i], lw=0.8, label=f"车轮{i + 1}")
    ax.set_xlim(0, T_TRK)
    ax.set_xlabel(r"时间 $t\mathrm{/s}$", **ZH)
    ax.set_ylabel(r"参考转速 $\omega_\mathrm{ref}\mathrm{/(rad\cdot s^{-1})}$", **ZH)
    ax.legend(loc="upper center", ncol=4, handlelength=2.2, bbox_to_anchor=(0.5, 1.18), columnspacing=0.8)
    fig.tight_layout(pad=0.3)
    fig.savefig(os.path.join(FIG, "fig_wref.png"))
    plt.close(fig)


if __name__ == "__main__":
    res = {}
    res["speed_loop"] = speed_loop()
    lp = tracking("PID")
    ls_ = tracking("SMC")
    tracking_figs(lp, ls_)
    res["track_pid"] = err_stats(lp)
    res["track_smc"] = err_stats(ls_)
    res["heading"] = heading_est(ls_)
    res["max_wref"] = float(np.abs(ls_["wref"]).max())
    with open(os.path.join(HERE, "results.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print(json.dumps(res, ensure_ascii=False, indent=2))
