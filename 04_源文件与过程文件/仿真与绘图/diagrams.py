# -*- coding: utf-8 -*-
"""
框图绘制：系统总体架构、双闭环控制框图、下位机硬件接线图
运行：python diagrams.py   输出 ../figures/fig_arch.png、fig_ctrl.png、fig_hw.png
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "..", "figures")
plt.rcParams.update({
    "font.family": ["Times New Roman", "SimSun"],
    "mathtext.fontset": "custom",
    "mathtext.rm": "Times New Roman",
    "mathtext.it": "Times New Roman:italic",
    "mathtext.bf": "Times New Roman:bold",
    "mathtext.fallback": "stix",
    "font.size": 7,
    "savefig.dpi": 600,
    "axes.unicode_minus": False,
})
CM = 1 / 2.54
ZH = dict(family="SimSun")


def canvas(w_cm, h_cm):
    fig = plt.figure(figsize=(w_cm * CM, h_cm * CM))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w_cm)
    ax.set_ylim(0, h_cm)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, txt, fs=7, fc="w", lw=0.6, ls="-", bold=False, math=False, radius=0.05):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={radius}",
                                fc=fc, ec="k", lw=lw, ls=ls))
    kw = ZH if math else {}
    ax.text(x + w / 2, y + h / 2, txt, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", linespacing=1.25, **kw)
    return (x, y, w, h)


def arrow(ax, p0, p1, txt=None, tpos=None, both=False, lw=0.6, fs=6.5, ha="center", va="bottom", math=False):
    ax.annotate("", xy=p1, xytext=p0,
                arrowprops=dict(arrowstyle="<|-|>" if both else "-|>", lw=lw, color="k",
                                mutation_scale=6, shrinkA=0, shrinkB=0))
    if txt:
        tx, ty = tpos if tpos else ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2 + 0.06)
        ax.text(tx, ty, txt, ha=ha, va=va, fontsize=fs, **(ZH if math else {}))


def line(ax, pts, lw=0.6, ls="-"):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color="k", lw=lw, ls=ls, solid_capstyle="butt")


# ============================================================= 系统总体架构
def arch():
    W, H = 8.2, 9.0
    fig, ax = canvas(W, H)
    # 上位机层
    ax.add_patch(FancyBboxPatch((0.15, 6.55), 7.9, 2.3, boxstyle="round,pad=0,rounding_size=0.08",
                                fc="0.93", ec="k", lw=0.6, ls=(0, (4, 2))))
    ax.text(0.3, 8.62, "上位机（树莓派 4B，ROS）", fontsize=7, va="center", fontweight="bold")
    box(ax, 0.35, 6.75, 2.35, 1.55, "激光雷达SLAM\n定位与建图")
    box(ax, 2.95, 6.75, 2.35, 1.55, "全局路径规划\n与轨迹生成")
    box(ax, 5.55, 6.75, 2.35, 1.55, "积分滑模\n轨迹跟踪控制\n（50 Hz）")
    arrow(ax, (2.7, 7.52), (2.95, 7.52))
    arrow(ax, (5.3, 7.52), (5.55, 7.52))
    # 通信
    arrow(ax, (4.1, 6.55), (4.1, 5.95), both=True)
    ax.text(4.25, 6.25, "UART串口：速度指令↓  里程计与状态↑", fontsize=6.2, va="center")
    # 下位机层
    ax.add_patch(FancyBboxPatch((0.15, 3.15), 7.9, 2.8, boxstyle="round,pad=0,rounding_size=0.08",
                                fc="0.93", ec="k", lw=0.6, ls=(0, (4, 2))))
    ax.text(0.3, 5.72, "下位机（Arduino Mega 2560）", fontsize=7, va="center", fontweight="bold")
    box(ax, 0.35, 4.35, 2.35, 1.1, "逆运动学解算")
    box(ax, 2.95, 4.35, 2.35, 1.1, "四轮增量式PID\n+速度前馈\n（100 Hz）")
    box(ax, 5.55, 4.35, 2.35, 1.1, "里程计/IMU融合\n打滑检测")
    box(ax, 0.35, 3.35, 3.6, 0.75, "超声波避障与急停保护")
    box(ax, 4.3, 3.35, 3.6, 0.75, "电量监测与故障诊断")
    arrow(ax, (2.7, 4.9), (2.95, 4.9))
    # 驱动系统 / 传感系统
    box(ax, 0.15, 0.25, 3.85, 2.45, "", fc="w", lw=0.6)
    ax.text(2.07, 2.47, "驱动系统", ha="center", va="center", fontweight="bold")
    box(ax, 0.35, 1.3, 1.65, 0.85, "H桥驱动器\nDRV8871×4", fs=6.5)
    box(ax, 2.15, 1.3, 1.65, 0.85, "24 V直流\n减速电机×4", fs=6.5)
    box(ax, 0.35, 0.4, 3.45, 0.65, "麦克纳姆轮×4（45°辊子）", fs=6.5)
    arrow(ax, (2.0, 1.72), (2.15, 1.72))
    arrow(ax, (2.97, 1.3), (2.97, 1.05))
    box(ax, 4.2, 0.25, 3.85, 2.45, "", fc="w", lw=0.6)
    ax.text(6.12, 2.47, "传感系统", ha="center", va="center", fontweight="bold")
    box(ax, 4.4, 1.3, 1.65, 0.85, "内部传感器\n编码器×4\nMPU6050", fs=6.2)
    box(ax, 6.2, 1.3, 1.65, 0.85, "外部传感器\n激光雷达\n超声波×3", fs=6.2)
    box(ax, 4.4, 0.4, 3.45, 0.65, "电源：6S锂电池 24 V/5.2 A·h", fs=6.5)
    # 连线
    arrow(ax, (2.07, 3.15), (2.07, 2.7))
    ax.text(2.17, 2.92, "PWM", fontsize=6.2, va="center")
    arrow(ax, (6.12, 2.7), (6.12, 3.15))
    ax.text(6.22, 2.92, "传感器反馈", fontsize=6.2, va="center")
    fig.savefig(os.path.join(FIG, "fig_arch.png"))
    plt.close(fig)


# ============================================================= 控制框图
def ctrl():
    W, H = 8.2, 5.6
    fig, ax = canvas(W, H)
    y1 = 4.35          # 外环主线
    y2 = 1.75          # 内环主线
    r = 0.13

    def summer(x, y):
        ax.add_patch(Circle((x, y), r, fc="w", ec="k", lw=0.6))
        line(ax, [(x - r * 0.7, y - r * 0.7), (x + r * 0.7, y + r * 0.7)], lw=0.4)
        line(ax, [(x - r * 0.7, y + r * 0.7), (x + r * 0.7, y - r * 0.7)], lw=0.4)

    # 外环（位姿环）
    ax.text(0.05, y1 + 0.12, r"$\boldsymbol{q}_\mathrm{d}$", fontsize=7.5)
    arrow(ax, (0.05, y1), (0.75 - r, y1))
    summer(0.75, y1)
    ax.text(0.75 - 0.28, y1 + 0.13, "+", fontsize=7)
    ax.text(0.75 + 0.06, y1 - 0.42, "−", fontsize=7)
    arrow(ax, (0.75 + r, y1), (1.35, y1), r"$\boldsymbol{e}$", (1.05, y1 + 0.05))
    box(ax, 1.35, y1 - 0.45, 1.65, 0.9, "积分滑模\n控制器")
    ax.text(2.17, y1 + 0.72, r"$\dot{\boldsymbol{q}}_\mathrm{d}$ 前馈", ha="center", fontsize=6.5, **ZH)
    arrow(ax, (2.17, y1 + 0.65), (2.17, y1 + 0.45))
    arrow(ax, (3.0, y1), (3.45, y1), r"$\dot{\boldsymbol{q}}_\mathrm{c}$", (3.22, y1 + 0.05))
    box(ax, 3.45, y1 - 0.45, 1.1, 0.9, r"$\boldsymbol{R}^\mathrm{T}(\theta)$", fs=7.5)
    arrow(ax, (4.55, y1), (5.0, y1), r"$\boldsymbol{v}_\mathrm{c}$", (4.77, y1 + 0.05))
    box(ax, 5.0, y1 - 0.45, 1.2, 0.9, "逆运动学\n" + r"$\boldsymbol{J}^{-1}$", math=True)
    ax.text(7.55, y1 + 0.08, r"$\omega_{\mathrm{ref},i}$", fontsize=7, ha="center")
    line(ax, [(6.2, y1), (7.9, y1), (7.9, 3.05), (0.2, 3.05), (0.2, y2)])
    # 内环（转速环，×4）
    ax.add_patch(FancyBboxPatch((0.45, 0.85), 7.3, 1.62, boxstyle="round,pad=0,rounding_size=0.06",
                                fc="none", ec="k", lw=0.5, ls=(0, (4, 2))))
    ax.text(7.68, 0.98, "转速环×4", ha="right", va="bottom", fontsize=6.3)
    arrow(ax, (0.2, y2), (0.9 - r, y2))
    summer(0.9, y2)
    ax.text(0.9 - 0.3, y2 + 0.13, "+", fontsize=7)
    ax.text(0.9 + 0.06, y2 - 0.42, "−", fontsize=7)
    arrow(ax, (0.9 + r, y2), (1.35, y2))
    box(ax, 1.35, y2 - 0.42, 1.65, 0.84, "增量式PID\n+前馈")
    arrow(ax, (3.0, y2), (3.45, y2), r"$u_i$", (3.22, y2 + 0.05))
    box(ax, 3.45, y2 - 0.42, 1.25, 0.84, "H桥+\n直流电机")
    arrow(ax, (4.7, y2), (5.25, y2), r"$\omega_i$", (4.97, y2 + 0.05))
    box(ax, 5.25, y2 - 0.42, 1.3, 0.84, "正运动学\n车体运动")
    arrow(ax, (6.55, y2), (7.95, y2), r"$\boldsymbol{q}$", (7.85, y2 + 0.05))
    # 内环反馈：编码器
    line(ax, [(5.0, y2), (5.0, 1.05), (3.6, 1.05)])
    box(ax, 2.55, 0.9, 1.05, 0.32, "编码器", fs=6.5)
    line(ax, [(2.55, 1.05), (0.9, 1.05)])
    arrow(ax, (0.9, 1.05), (0.9, y2 - r))
    # 外环反馈：位姿估计
    line(ax, [(7.55, y2), (7.55, 0.4), (5.6, 0.4)])
    box(ax, 1.3, 0.16, 4.3, 0.48, "位姿估计（激光雷达+里程计+IMU融合）", fs=6.3)
    line(ax, [(1.3, 0.4), (0.12, 0.4), (0.12, 3.45), (0.75, 3.45)])
    arrow(ax, (0.75, 3.45), (0.75, y1 - r))
    ax.text(0.82, 3.62, r"$\hat{\boldsymbol{q}}$", fontsize=7)
    # 扰动
    ax.text(5.9, y2 + 0.97, "打滑/外扰", ha="center", va="bottom", fontsize=6.3)
    arrow(ax, (5.9, y2 + 0.95), (5.9, y2 + 0.42))
    fig.savefig(os.path.join(FIG, "fig_ctrl.png"))
    plt.close(fig)


# ============================================================= 硬件接线图
def hw():
    W, H = 8.2, 8.4
    fig, ax = canvas(W, H)
    # 主控
    mx, my, mw, mh = 2.85, 2.0, 2.5, 4.55
    ax.add_patch(FancyBboxPatch((mx, my), mw, mh, boxstyle="round,pad=0,rounding_size=0.06", fc="0.9", ec="k", lw=0.8))
    ax.text(mx + mw / 2, my + mh + 0.12, "Arduino Mega 2560 主控板", ha="center", va="bottom", fontsize=7)
    ax.text(mx + mw / 2, my + mh / 2, "ATmega\n2560\n16 MHz", ha="center", va="center", fontsize=6.2, color="0.35")

    def pin(side, y, label):
        if side == "L":
            ax.text(mx + 0.07, y, label, ha="left", va="center", fontsize=5.8)
        else:
            ax.text(mx + mw - 0.07, y, label, ha="right", va="center", fontsize=5.8)

    # 左侧：电机驱动 ×4
    names = ["左前", "右前", "左后", "右后"]
    pwm = [("4", "5"), ("6", "7"), ("8", "9"), ("10", "11")]
    enc = [("2", "22"), ("3", "23"), ("18", "24"), ("19", "25")]
    for i in range(4):
        yc = 5.95 - i * 1.15
        box(ax, 0.1, yc - 0.42, 1.75, 0.84, f"DRV8871-{i + 1}\n{names[i]}电机+编码器", fs=5.8)
        line(ax, [(1.85, yc + 0.2), (mx, yc + 0.2)], lw=0.5)
        line(ax, [(1.85, yc - 0.2), (mx, yc - 0.2)], lw=0.5)
        ax.text(2.4, yc + 0.25, "IN1/IN2", fontsize=5.3, ha="center", va="bottom")
        ax.text(2.4, yc - 0.15, "A/B相", fontsize=5.3, ha="center", va="bottom")
        pin("L", yc + 0.2, f"D{pwm[i][0]}/D{pwm[i][1]}")
        pin("L", yc - 0.2, f"D{enc[i][0]}/D{enc[i][1]}")
    # 右侧：传感器与通信
    items = [
        (6.0, "MPU6050\n六轴IMU", "SDA/SCL", "D20/D21"),
        (4.95, "HC-SR04×3\n超声波", "Trig/Echo", "D30～D35"),
        (3.9, "树莓派4B\n上位机", "TX2/RX2", "D16/D17"),
        (2.85, "HC-05\n蓝牙遥控", "TX3/RX3", "D14/D15"),
    ]
    for yc, nm, sig, pins in items:
        box(ax, 6.35, yc - 0.42, 1.75, 0.84, nm, fs=6)
        line(ax, [(mx + mw, yc), (6.35, yc)], lw=0.5)
        ax.text(5.8, yc + 0.05, sig, fontsize=5.3, ha="center", va="bottom")
        pin("R", yc, pins)
    # 电源
    box(ax, 0.1, 0.15, 2.2, 0.95, "6S锂电池\n22.2 V / 5.2 A·h", fs=6.2)
    box(ax, 2.85, 0.15, 2.5, 0.95, "DC-DC降压\n22.2 V→5 V/5 A", fs=6.2)
    box(ax, 6.35, 0.15, 1.75, 0.95, "急停开关\n电压检测A0", fs=6.0)
    arrow(ax, (2.3, 0.62), (2.85, 0.62))
    arrow(ax, (4.1, 1.1), (4.1, my))
    ax.text(4.18, 1.5, "5 V", fontsize=6)
    # 电池直接为 4 块驱动板供电：引线接到驱动板列的底部
    arrow(ax, (0.95, 1.1), (0.95, 5.95 - 3 * 1.15 - 0.42))
    ax.text(1.03, 1.6, "22.2 V→驱动板×4", fontsize=5.6, va="center")
    line(ax, [(6.35, 0.62), (5.35, 0.62)], lw=0.5)
    line(ax, [(7.2, 1.1), (7.2, 2.3), (mx + mw, 2.3)], lw=0.5)
    pin("R", 2.3, "D26/A0")
    fig.savefig(os.path.join(FIG, "fig_hw.png"))
    plt.close(fig)


if __name__ == "__main__":
    arch()
    ctrl()
    hw()
    print("ok")
