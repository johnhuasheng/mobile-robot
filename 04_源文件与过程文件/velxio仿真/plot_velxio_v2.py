# -*- coding: utf-8 -*-
"""velxio V2 固件仿真日志 -> 论文插图与性能统计
输入：velxio_log_v2.txt（velxio 串口监视器原始输出；首行为测距修改事件，line 为事件发生时串口行号）
      circuit_v2_full.png（velxio 画布高分辨率拼接截图）
输出：../figures/fig_velxio.png（电路）、../figures/fig_velxio_track.png（辨识+跟踪+避障）、velxio_stats_v2.json
"""
import json
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "..", "figures")
plt.rcParams.update({
    "font.family": ["Times New Roman", "SimSun"],
    "mathtext.fontset": "custom", "mathtext.rm": "Times New Roman",
    "mathtext.it": "Times New Roman:italic", "mathtext.fallback": "stix",
    "font.size": 7.5, "axes.linewidth": 0.6, "lines.linewidth": 0.9,
    "xtick.direction": "in", "ytick.direction": "in",
    "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "legend.frameon": False, "legend.fontsize": 6.5,
    "axes.unicode_minus": False, "savefig.dpi": 600,
})
CM = 1 / 2.54
ZH = dict(family="SimSun")
TS = 0.05   # 串口回传周期 20 Hz

L = open(os.path.join(HERE, "velxio_log_v2.txt"), encoding="utf-8").read().splitlines()
events = json.loads(L[0].split("events", 1)[1])
pre = L[1:]

# ---------------- 解析 ----------------
idt, idw, par, rows, rowline = [], [], {}, [], []
for k, l in enumerate(pre):
    if l.startswith("id:"):
        a, b = l[3:].split(",")
        idt.append(float(a)); idw.append(float(b))
    elif re.match(r"# M\d ", l):
        m = int(l[3])
        par[m] = {kk: float(v) for kk, v in re.findall(r"(\w+)=(-?[\d.]+)", l)}
    elif l.startswith("r1:"):
        kv = re.findall(r"(r\d|w\d|d):(-?[\d.]+)", l)
        if len(kv) == 9:
            rows.append([float(v) for _, v in kv]); rowline.append(k)
A = np.array(rows)
R, W, D = A[:, [0, 2, 4, 6]], A[:, [1, 3, 5, 7]], A[:, 8]
t = np.arange(len(A)) * TS
idt, idw = np.array(idt), np.array(idw)
ev_t = [(e["row"] if "row" in e else np.searchsorted(rowline, e["line"] - 1)) * TS for e in events]

# ---------------- 1) 辨识拟合优度 ----------------
p1 = par[1]
K, tau, th, w1, w2 = p1["K"], p1["tau"], p1["theta"], p1["w1"], p1["w2"]
fit = w1 + (w2 - w1) * (1 - np.exp(-np.clip(idt - th, 0, None) / tau))
id_rmse = float(np.sqrt(np.mean((idw - fit) ** 2)))
id_r2 = float(1 - np.sum((idw - fit) ** 2) / np.sum((idw - idw.mean()) ** 2))

# ---------------- 2) 各阶跃段跟踪性能（四轮） ----------------
chg = [0] + [i for i in range(1, len(A)) if np.abs(R[i] - R[i - 1]).max() > 0.3] + [len(A)]
seg = [(chg[k], chg[k + 1]) for k in range(len(chg) - 1) if chg[k + 1] - chg[k] >= 30]
# 13.9~16 s 期间人工点击传感器打开测距面板引起页面重排、仿真步长抖动，该段不计入统计
BAD = (13.9, 16.0)
seg = [(a, b) for a, b in seg if not (BAD[0] <= t[a] < BAD[1])]
# 统计前对测速做 3 点中值滤波，剔除仿真器帧调度抖动造成的四轮同时单点跌落（非电机动态）
from scipy.signal import medfilt
Wf = np.column_stack([medfilt(W[:, j], 3) for j in range(4)])
n_glitch = int(np.sum(np.all(np.abs(W - Wf) > 1.5, axis=1)))
ss_err, osh, settle, detail = [], [], [], []
for a, b in seg:
    for j in range(4):
        r = R[a, j]
        prev = R[a - 1, j] if a > 0 else 0.0
        step = r - prev
        if abs(r) < 5 or abs(step) < 5:
            continue
        y = Wf[a:b, j]
        ss = np.mean(y[-8:])
        ss_err.append(abs(ss - r) / abs(r) * 100)
        pk = (np.max(y) - r) if step > 0 else (r - np.min(y))
        osh.append(max(pk, 0) / abs(step) * 100)
        out = np.where(np.abs(y - r) > 0.05 * abs(r))[0]
        settle.append((out[-1] + 1) * TS if len(out) else 0.0)
        detail.append((round(t[a], 2), j, round(prev, 2), round(r, 2), round(osh[-1], 1), settle[-1]))
summ = lambda v: dict(mean=float(np.mean(v)), max=float(np.max(v)), n=len(v))

# ---------------- 3) 避障 ----------------
obst = (t > ev_t[0]) & (t < ev_t[1])
fwd = np.all(R > 0.3, axis=1) & (np.ptp(R, axis=1) < 0.05)        # 纯前进段：四轮参考同号同值
free_ref = float(np.median(R[fwd & ~obst, 0]))
obst_ref = float(np.mean(R[fwd & obst, 0]))
stats = dict(
    ident={m: par[m] for m in par}, id_rmse=id_rmse, id_r2=id_r2,
    steady_err_pct=summ(ss_err), overshoot_pct=summ(osh), settle_s=summ(settle),
    n_rows=len(A), duration_s=float(t[-1]), obstacle_window_s=ev_t,
    forward_ref_free=free_ref, forward_ref_obstacle=obst_ref, speed_ratio=obst_ref / free_ref,
    dist_obstacle_cm=float(np.mean(D[fwd & obst])),
    dist_free_cm=dict(min=float(D[~obst & (t > 2)].min()), max=float(D[~obst].max()),
                      fwd=float(np.mean(D[fwd & ~obst])), idle=float(np.mean(D[(np.abs(R).max(1) < 0.1) & ~obst]))),
    excluded_window_s=BAD, n_segments=len(seg), n_glitch_samples=n_glitch,
)
json.dump(stats, open(os.path.join(HERE, "velxio_stats_v2.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(json.dumps({k: v for k, v in stats.items() if k != "ident"}, indent=1, ensure_ascii=False))

# ---------------- 电路截图 ----------------
im = Image.open(os.path.join(HERE, "circuit_v2_full.png")).convert("RGB")
im.save(os.path.join(FIG, "fig_velxio.png"), dpi=(400, 400))

# ---------------- 作图 ----------------
t0, t1 = 23.5, 48.0
k = (t >= t0) & (t <= t1)
fig = plt.figure(figsize=(8.3 * CM, 10.6 * CM))
gs = fig.add_gridspec(4, 1, height_ratios=[1.05, 1, 1, 0.62], hspace=0.16)
ax0 = fig.add_subplot(gs[0])
gs2 = gs[1:].subgridspec(3, 1, height_ratios=[1, 1, 0.62], hspace=0.12)
axs = [fig.add_subplot(gs2[i]) for i in range(3)]
fig.subplots_adjust(left=0.135, right=0.975, top=0.985, bottom=0.075)
# 用独立 gridspec 给 (a) 与 (b) 之间留出横轴标签空间
pos = ax0.get_position()
ax0.set_position([pos.x0, pos.y0 + 0.035, pos.width, pos.height - 0.035])

ax0.plot(idt, idw, "o", ms=2.0, mfc="none", mec="k", mew=0.5, label="仿真测速")
tf = np.linspace(0, idt[-1], 300)
ax0.plot(tf, w1 + (w2 - w1) * (1 - np.exp(-np.clip(tf - th, 0, None) / tau)), "k-", lw=0.9,
         label="一阶加纯滞后拟合")
for frac in (0.283, 0.632):
    yv = w1 + frac * (w2 - w1)
    tv = th + tau * -np.log(1 - frac)
    ax0.plot([0, tv, tv], [yv, yv, 11.5], "k:", lw=0.5)
ax0.text(0.97, 0.08, r"$K=%.1f,\ \tau=%.3f\,\mathrm{s},\ \theta=%.3f\,\mathrm{s}$" % (K, tau, th) + "\n" +
         r"$R^2=%.4f$" % id_r2, transform=ax0.transAxes, ha="right", va="bottom", fontsize=6.5)
ax0.set_xlim(0, 1.0)
ax0.set_ylim(11.5, 26.5)
ax0.set_xlabel(r"$t/\mathrm{s}$", labelpad=1)
ax0.set_ylabel(r"$\omega_1/(\mathrm{rad\cdot s^{-1}})$")
ax0.legend(loc="lower right", bbox_to_anchor=(1.0, 0.30), prop=dict(family="SimSun", size=6.5), handlelength=1.6)
ax0.text(-0.12, 1.0, "(a)", transform=ax0.transAxes, ha="left", va="top")

for ax, j in zip(axs[:2], (0, 1)):
    ax.plot(t[k], R[k, j], "k--", lw=0.8, label="参考")
    ax.plot(t[k], W[k, j], "k-", lw=0.9, label="测量")
    ax.set_ylabel(r"$\omega_{%d}/(\mathrm{rad\cdot s^{-1}})$" % (j + 1))
    ax.set_ylim(-17, 25)
    ax.set_yticks([-10, 0, 10, 20])
    ax.tick_params(labelbottom=False)
axs[1].legend(loc="upper left", ncol=2, prop=dict(family="SimSun", size=6.5), handlelength=1.8, borderaxespad=0.3)
axs[0].text(-0.12, 1.0, "(b)", transform=axs[0].transAxes, ha="left", va="top")
axs[2].plot(t[k], D[k], "k-", lw=0.9)
axs[2].axhline(30, color="k", ls=":", lw=0.6)
axs[2].axhline(15, color="k", ls=":", lw=0.6)
axs[2].set_ylabel(r"$d/\mathrm{cm}$")
axs[2].set_ylim(0, 115)
axs[2].set_xlabel(r"$t/\mathrm{s}$", labelpad=1)
for ax in axs:
    ax.set_xlim(t0, t1)
    ax.axvspan(ev_t[0], ev_t[1], color="0.9", lw=0, zorder=0)
axs[2].text((max(ev_t[0], t0) + ev_t[1]) / 2, 50, "障碍物 22 cm", ha="center", va="bottom", fontsize=6.5, **ZH)
# 运动段标注（首个完整周期）
labs = ["前进", "横移", "斜行", "自转", "后退", "停止"]
c0 = 35.95
for i, s in enumerate(labs):
    axs[0].text(c0 + 2 * i + 1, 24.2, s, ha="center", va="top", fontsize=5.8, **ZH)
fig.savefig(os.path.join(FIG, "fig_velxio_track.png"))
plt.close(fig)
print("saved")
for x in sorted(detail, key=lambda z: -z[4])[:8]: print(x)
