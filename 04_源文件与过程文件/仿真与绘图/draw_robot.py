# -*- coding: utf-8 -*-
"""
机器人三维结构示意渲染（灰度）与麦克纳姆轮运动学示意图
运行：python draw_robot.py   输出 ../figures/fig_kinematics.png（render3d() 为早期示意图，已由 SolidWorks 渲染图替代，不再调用）
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, Rectangle, Arc, Polygon
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "..", "figures")
os.makedirs(FIG, exist_ok=True)
plt.rcParams.update({
    "font.family": ["Times New Roman", "SimSun"],
    "mathtext.fontset": "custom",
    "mathtext.rm": "Times New Roman",
    "mathtext.it": "Times New Roman:italic",
    "mathtext.bf": "Times New Roman:bold",
    "mathtext.fallback": "stix",
    "font.size": 7.5,
    "savefig.dpi": 600,
    "axes.unicode_minus": False,
})
CM = 1 / 2.54

# 几何参数 /m
R_W = 0.05      # 车轮半径
W_W = 0.045     # 车轮宽度
A = 0.16        # 半轴距
B = 0.14        # 半轮距
S_SIGN = {1: -1, 2: +1, 3: +1, 4: -1}           # 触地辊子方向符号，与逆运动学一致
POS = {1: (A, B), 2: (A, -B), 3: (-A, B), 4: (-A, -B)}

LIGHT = np.array([0.35, -0.45, 0.82])
LIGHT = LIGHT / np.linalg.norm(LIGHT)


# ---------------------------------------------------------------- 网格工具
def _quad_tiles(p0, du, dv, nu, nv):
    out = []
    for i in range(nu):
        for j in range(nv):
            a = p0 + du * i / nu + dv * j / nv
            out.append(np.array([a, a + du / nu, a + du / nu + dv / nv, a + dv / nv]))
    return out


def box(cx, cy, cz, lx, ly, lz, tile=0.02):
    """长方体，各面按 tile 尺寸细分（画家算法更稳定）"""
    o = np.array([cx - lx / 2, cy - ly / 2, cz - lz / 2])
    X, Y, Z = np.array([lx, 0, 0]), np.array([0, ly, 0]), np.array([0, 0, lz])
    n = lambda L: max(1, int(np.ceil(L / tile)))
    f = []
    f += _quad_tiles(o, X, Y, n(lx), n(ly))
    f += _quad_tiles(o + Z, X, Y, n(lx), n(ly))
    f += _quad_tiles(o, X, Z, n(lx), n(lz))
    f += _quad_tiles(o + Y, X, Z, n(lx), n(lz))
    f += _quad_tiles(o, Y, Z, n(ly), n(lz))
    f += _quad_tiles(o + X, Y, Z, n(ly), n(lz))
    return f


def plate(cx, cy, cz, lx, ly, lz, nx=12, ny=6):
    return box(cx, cy, cz, lx, ly, lz, tile=0.02)


def cylinder(c, axis, rad, length, n=28, caps=True, profile=None):
    """沿 axis 方向的圆柱/鼓形体；profile(s)->半径系数，s∈[-1,1]"""
    axis = np.asarray(axis, float)
    axis /= np.linalg.norm(axis)
    tmp = np.array([1, 0, 0]) if abs(axis[0]) < 0.9 else np.array([0, 1, 0])
    e1 = np.cross(axis, tmp)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(axis, e1)
    th = np.linspace(0, 2 * np.pi, n + 1)
    ss = np.linspace(-1, 1, 7 if profile else 2)
    rings = []
    for s in ss:
        rr = rad * (profile(s) if profile else 1.0)
        rings.append([np.asarray(c) + axis * s * length / 2 + rr * (np.cos(t) * e1 + np.sin(t) * e2) for t in th])
    faces = []
    for k in range(len(ss) - 1):
        for i in range(n):
            faces.append(np.array([rings[k][i], rings[k][i + 1], rings[k + 1][i + 1], rings[k + 1][i]]))
    if caps:
        faces.append(np.array(rings[0][:-1]))
        faces.append(np.array(rings[-1][:-1]))
    return faces


def mecanum_wheel(idx, n_roll=10):
    xc, yc = POS[idx]
    side = 1 if yc > 0 else -1
    c = np.array([xc, yc + side * 0.0, R_W])
    faces, tone = [], []
    # 轮毂两侧板
    for dy in (-W_W * 0.42, W_W * 0.42):
        f = cylinder(c + [0, dy, 0], [0, 1, 0], R_W * 0.72, 0.004, n=24)
        faces += f
        tone += [0.55] * len(f)
    # 轮轴
    f = cylinder(c, [0, 1, 0], 0.008, W_W * 1.1, n=12)
    faces += f
    tone += [0.35] * len(f)
    # 辊子（鼓形）
    s = S_SIGN[idx]
    rc = R_W - 0.011
    for k in range(n_roll):
        phi = 2 * np.pi * k / n_roll + 0.15
        p = c + rc * np.array([np.cos(phi), 0, np.sin(phi)])
        t = np.array([-np.sin(phi), 0, np.cos(phi)])
        d = np.cos(np.pi / 4) * t + s * np.sin(np.pi / 4) * np.array([0, 1, 0])
        f = cylinder(p, d, 0.0105, 0.048, n=12, profile=lambda q: np.sqrt(1 - 0.55 * q * q))
        faces += f
        tone += [0.30] * len(f)
    return faces, tone


def shade(faces, tones):
    cols = []
    for f, t in zip(faces, tones):
        f = np.asarray(f)
        nrm = np.cross(f[1] - f[0], f[2] - f[0])
        nn = np.linalg.norm(nrm)
        lam = abs(nrm @ LIGHT) / nn if nn > 1e-12 else 0.5
        g = np.clip(t * (0.45 + 0.75 * lam), 0, 0.97)
        cols.append((g, g, g, 1.0))
    return cols


AZ = 122


def render3d():
    faces, tones = [], []

    def add(fs, t):
        faces.extend(fs)
        tones.extend([t] * len(fs))

    z_plate = R_W + 0.012
    # 底盘主板
    add(plate(0, 0, z_plate, 0.42, 0.20, 0.006), 0.78)
    # 前后防撞梁
    add(box(0.215, 0, z_plate + 0.032, 0.012, 0.22, 0.026), 0.55)
    add(box(-0.215, 0, z_plate + 0.032, 0.012, 0.22, 0.026), 0.55)
    # 摆臂悬挂 + 电机
    for i in (1, 2, 3, 4):
        xc, yc = POS[i]
        side = np.sign(yc)
        add(box(xc, side * 0.093, z_plate - 0.012, 0.07, 0.018, 0.012), 0.6)              # 摆臂座
        add(cylinder([xc, side * 0.075, R_W], [0, 1, 0], 0.019, 0.07, n=20), 0.45)        # 电机
        add(cylinder([xc, side * 0.108, R_W], [0, 1, 0], 0.022, 0.012, n=20), 0.5)        # 减速器端盖
        add(cylinder([xc - side * 0.0 - 0.035 * np.sign(xc), side * 0.093, z_plate - 0.03], [0, 0, 1],
                     0.007, 0.05, n=12), 0.7)                                            # 减振器
        f, t = mecanum_wheel(i)
        faces += f
        tones += t
    # 电池仓、控制盒
    add(box(-0.06, 0, z_plate + 0.035, 0.16, 0.12, 0.06), 0.42)
    add(box(0.10, 0, z_plate + 0.022, 0.12, 0.10, 0.034), 0.62)
    # 铜柱 + 上层板
    z_top = z_plate + 0.105
    for sx in (-0.17, 0.17):
        for sy in (-0.08, 0.08):
            add(cylinder([sx, sy, (z_plate + z_top) / 2], [0, 0, 1], 0.005, z_top - z_plate, n=10), 0.75)
    add(plate(0, 0, z_top, 0.38, 0.20, 0.005), 0.88)
    # 激光雷达
    add(cylinder([0.12, 0, z_top + 0.025], [0, 0, 1], 0.036, 0.04, n=36), 0.35)
    add(cylinder([0.12, 0, z_top + 0.052], [0, 0, 1], 0.03, 0.014, n=36), 0.6)
    # 上位机
    add(box(-0.08, 0, z_top + 0.016, 0.095, 0.07, 0.026), 0.5)
    # 超声波探头（前/左/右）
    for (px, py) in [(0.223, 0.045), (0.223, -0.045)]:
        add(cylinder([px, py, z_plate + 0.032], [1, 0, 0], 0.008, 0.012, n=16), 0.3)

    # ---------- 自定义正交投影 + 画家算法 ----------
    az, el = np.radians(AZ), np.radians(24)
    Rz = np.array([[np.cos(az), -np.sin(az), 0], [np.sin(az), np.cos(az), 0], [0, 0, 1]])
    # 相机：先绕 z 转 az，再绕 x 俯仰
    Rx = np.array([[1, 0, 0], [0, np.sin(el), np.cos(el)], [0, -np.cos(el), np.sin(el)]])
    M = Rx @ Rz.T

    def proj(pts):
        q = np.asarray(pts) @ M.T
        return q[:, 0], q[:, 1], q[:, 2]          # 屏幕 x, y, 深度(越大越近)

    view = M.T @ np.array([0, 0, 1.0])            # 指向观察者
    polys, cols, depth = [], [], []
    for f, c in zip(faces, shade(faces, tones)):
        f = np.asarray(f)
        nrm = np.cross(f[1] - f[0], f[2] - f[0])
        x, y, z = proj(f)
        polys.append(np.c_[x, y])
        cols.append(c)
        depth.append(z.mean() + 0.0 * (nrm @ view))
    order = np.argsort(depth)
    fig = plt.figure(figsize=(8.2 * CM, 4.9 * CM))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_aspect("equal")
    ax.axis("off")
    from matplotlib.collections import PolyCollection
    # 地面投影阴影
    sh = np.array([[-0.25, -0.20, 0], [0.25, -0.20, 0], [0.25, 0.20, 0], [-0.25, 0.20, 0]])
    x, y, _ = proj(sh)
    ax.add_patch(Polygon(np.c_[x, y], closed=True, fc="0.94", ec="none"))
    ax.add_collection(PolyCollection([polys[i] for i in order], facecolors=[cols[i] for i in order],
                                     edgecolors=[cols[i] for i in order], linewidths=0.15))
    allxy = np.vstack(polys)
    cx0, cx1 = allxy[:, 0].min(), allxy[:, 0].max()
    cy0, cy1 = allxy[:, 1].min(), allxy[:, 1].max()
    padx = 0.48 * (cx1 - cx0)
    ax.set_xlim(cx0 - padx, cx1 + padx)
    ax.set_ylim(cy0 - 0.04 * (cy1 - cy0), cy1 + 0.06 * (cy1 - cy0))
    xl, yl = ax.get_xlim(), ax.get_ylim()

    def to_ax(xyz):
        x, y, _ = proj(np.array([xyz]))
        return x[0], y[0]

    sx, sy = np.sign(view[0]), np.sign(view[1])      # 朝向观察者的一侧
    bat_face = (-0.06, sy * 0.06, z_plate + 0.035)
    notes = [
        ((0.12, 0.0, z_top + 0.059), "激光雷达", "L"),
        ((0.10 + sx * 0.06, 0.0, z_plate + 0.03), "下位机控制盒", "L"),
        ((sx * A, sy * 0.06, R_W - 0.012), "直流减速电机", "L"),
        ((sx * A, sy * (B + W_W / 2), R_W + 0.02), "麦克纳姆轮", "R"),
        ((0.229, sy * 0.045, z_plate + 0.032), "超声波传感器", "L"),
        ((-0.08, 0.0, z_top + 0.029), "上位机", "R"),
        ((-0.15, sy * 0.08, z_top + 0.003), "上层安装板", "R"),
        (bat_face, "锂电池组", "R"),
        ((-sx * A, sy * 0.093, z_plate - 0.008), "摆臂悬挂", "R"),
    ]
    for sd in ("L", "R"):
        grp = [(to_ax(xyz), txt) for xyz, txt, side in notes if side == sd]
        grp.sort(key=lambda g: -g[0][1])
        ys = np.linspace(0.93, 0.07, len(grp)) if len(grp) > 1 else [0.5]
        for ((px, py), txt), fy in zip(grp, ys):
            ty = yl[0] + fy * (yl[1] - yl[0])
            tx = xl[0] + (0.19 if sd == "L" else 0.81) * (xl[1] - xl[0])
            ax.plot([px, tx], [py, ty], color="k", lw=0.35)
            ax.plot([px], [py], "o", color="k", ms=1.2)
            ax.text(tx + (-0.004 if sd == "L" else 0.004), ty, txt, ha="right" if sd == "L" else "left",
                    va="center", fontsize=7)
    fig.savefig(os.path.join(FIG, "fig_robot3d.png"), dpi=600)
    plt.close(fig)


# ---------------------------------------------------------------- 运动学示意图
def kinematics():
    fig, ax = plt.subplots(figsize=(8.2 * CM, 7.0 * CM))
    ax.set_aspect("equal")
    ax.axis("off")
    # 俯视：页面 x = -y_robot（左为正 y），页面 y = x_robot（向前）
    P = lambda xr, yr: (-yr, xr)
    # 车体
    ax.add_patch(Rectangle(P(0.21, 0.10)[::1] if False else (-0.10, -0.21), 0.20, 0.42,
                           fc="0.93", ec="k", lw=0.7))
    # 车轮
    for i in (1, 2, 3, 4):
        xr, yr = POS[i]
        px, py = P(xr, yr)
        ax.add_patch(Rectangle((px - W_W / 2, py - R_W), W_W, 2 * R_W, fc="0.75", ec="k", lw=0.7))
        # 触地辊子方向线（虚线表示位于底部）
        s = S_SIGN[i]
        u = np.array([1.0, s]) / np.sqrt(2)               # 机体坐标系方向
        upg = np.array([-u[1], u[0]])                      # 页面方向
        for k in np.linspace(-0.035, 0.035, 5):
            c0 = np.array([px, py + k])
            seg = np.array([c0 - upg * 0.022, c0 + upg * 0.022])
            # 裁剪到车轮矩形内
            seg[:, 0] = np.clip(seg[:, 0], px - W_W / 2, px + W_W / 2)
            seg[:, 1] = np.clip(seg[:, 1], py - R_W, py + R_W)
            ax.plot(seg[:, 0], seg[:, 1], color="k", lw=0.5, ls=(0, (2, 1)))
        ax.text(px + (0.040 if px > 0 else -0.040), py + 0.065, f"{i}", ha="center", va="center",
                fontsize=7.5, bbox=dict(boxstyle="circle,pad=0.15", fc="w", ec="k", lw=0.5))
        # 车轮转速箭头
        ax.add_patch(FancyArrowPatch((px + (0.042 if px > 0 else -0.042), py - 0.03),
                                     (px + (0.042 if px > 0 else -0.042), py + 0.03),
                                     arrowstyle="-|>", mutation_scale=5, lw=0.6, color="k"))
        ax.text(px + (0.042 if px > 0 else -0.042), py - 0.047, rf"$\omega_{i}$", ha="center", va="center")
    # 机体坐标系
    ax.add_patch(FancyArrowPatch((0, 0), (0, 0.13), arrowstyle="-|>", mutation_scale=7, lw=0.8, color="k"))
    ax.add_patch(FancyArrowPatch((0, 0), (-0.13, 0), arrowstyle="-|>", mutation_scale=7, lw=0.8, color="k"))
    ax.text(0.012, 0.13, r"$x_\mathrm{B}$", va="center")
    ax.text(-0.13, 0.014, r"$y_\mathrm{B}$", ha="center")
    ax.text(0.012, 0.010, r"$O_\mathrm{B}$")
    ax.add_patch(Arc((0, 0), 0.09, 0.09, theta1=200, theta2=330, lw=0.6))
    ax.add_patch(FancyArrowPatch((0.0375, -0.0262), (0.0405, -0.0185), arrowstyle="-|>", mutation_scale=5, lw=0.6, color="k"))
    ax.text(0.05, -0.045, r"$\omega_z$")
    # 尺寸 a、b
    ax.annotate("", xy=(0.235, 0), xytext=(0.235, A), arrowprops=dict(arrowstyle="<->", lw=0.5))
    ax.plot([0.17, 0.245], [A, A], color="k", lw=0.3)
    ax.plot([0.10, 0.245], [0, 0], color="k", lw=0.3, ls=":")
    ax.text(0.243, A / 2, r"$a$", va="center")
    ax.annotate("", xy=(0, -0.265), xytext=(-B, -0.265), arrowprops=dict(arrowstyle="<->", lw=0.5))
    ax.plot([-B, -B], [-0.21, -0.275], color="k", lw=0.3)
    ax.plot([0, 0], [-0.21, -0.275], color="k", lw=0.3, ls=":")
    ax.text(-B / 2, -0.285, r"$b$", ha="center", va="top")
    # 世界坐标系
    ox, oy = -0.31, -0.29
    ax.add_patch(FancyArrowPatch((ox, oy), (ox + 0.08, oy), arrowstyle="-|>", mutation_scale=6, lw=0.6, color="k"))
    ax.add_patch(FancyArrowPatch((ox, oy), (ox, oy + 0.08), arrowstyle="-|>", mutation_scale=6, lw=0.6, color="k"))
    ax.text(ox + 0.085, oy, r"$X$", va="center")
    ax.text(ox, oy + 0.09, r"$Y$", ha="center")
    ax.text(ox - 0.02, oy - 0.02, r"$O$")
    # 辊子说明
    ax.text(0.15, -0.30, "虚线：触地辊子轴线\n（与轮轴夹角45°）", fontsize=6.5, ha="left", va="center")
    ax.set_xlim(-0.36, 0.33)
    ax.set_ylim(-0.33, 0.27)
    fig.tight_layout(pad=0.1)
    fig.savefig(os.path.join(FIG, "fig_kinematics.png"))
    plt.close(fig)


if __name__ == "__main__":
    kinematics()
    print("ok")
