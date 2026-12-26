# -*- coding: utf-8 -*-
"""velxio 下位机仿真串口日志 -> 论文插图与性能统计
输入：velxio_log.csv（由 velxio 串口监视器 20 Hz 回传数据整理，t 为采样序号×0.05 s）
输出：../figures/fig_velxio_track.png、velxio_stats.json
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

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

d = np.genfromtxt(os.path.join(HERE, "velxio_log.csv"), delimiter=",", names=True)
t = d["t"]

# ---------------- 统计：各运动段稳态误差、超调 ----------------
def segments(ref):
    """按参考值跳变切分区段"""
    idx = [0] + [i for i in range(1, len(ref)) if abs(ref[i] - ref[i - 1]) > 0.3] + [len(ref)]
    return [(idx[k], idx[k + 1]) for k in range(len(idx) - 1)]

stats = {"steady_err_pct": [], "overshoot_pct": [], "settle_s": []}
for wname, rname in (("w1", "ref1"), ("w2", "ref2")):
    ref, w = d[rname], d[wname]
    for a, b in segments(ref):
        r = ref[a]
        if abs(r) < 5 or b - a < 30:      # 只统计持续 1.5 s 以上的非零阶跃段
            continue
        prev = ref[a - 1] if a > 0 else 0.0
        step = r - prev
        seg = w[a:b]
        ss = np.mean(seg[-8:])            # 段末 0.4 s 平均值作为稳态
        stats["steady_err_pct"].append(abs(ss - r) / abs(r) * 100)
        peak = (np.max(seg) - r) if step > 0 else (r - np.min(seg))
        stats["overshoot_pct"].append(max(peak, 0) / abs(step) * 100)
        band = 0.05 * abs(r)
        out = np.where(np.abs(seg - r) > band)[0]
        stats["settle_s"].append(((out[-1] + 1) if len(out) else 0) * 0.05)
summary = {k: dict(mean=float(np.mean(v)), max=float(np.max(v)), n=len(v)) for k, v in stats.items()}
# 避障减速：距离 < 30 cm 期间前进段参考转速与无障碍时之比
fwd_free = d["ref1"][(t > 0.8) & (t < 2.8)].mean()
fwd_obst = d["ref1"][(t > 13.4) & (t < 14.8)].mean()
summary["forward_ref_free"] = float(fwd_free)
summary["forward_ref_obstacle"] = float(fwd_obst)
summary["dist_obstacle_cm"] = float(d["dist"][(t > 13.4) & (t < 14.8)].mean())
summary["speed_ratio"] = float(fwd_obst / fwd_free)
json.dump(summary, open(os.path.join(HERE, "velxio_stats.json"), "w"), indent=2)
print(json.dumps(summary, indent=2))

# ---------------- 作图 ----------------
fig, axs = plt.subplots(3, 1, figsize=(8.3 * CM, 8.2 * CM), sharex=True,
                        gridspec_kw=dict(height_ratios=[1, 1, 0.62], hspace=0.12))
for ax, (rn, wn, lab) in zip(axs[:2], (("ref1", "w1", "1"), ("ref2", "w2", "2"))):
    ax.plot(t, d[rn], "k--", lw=0.8, label=r"指令 $\omega_{%s,\mathrm{ref}}$" % lab)
    ax.plot(t, d[wn], "k-", lw=0.9, label=r"实测 $\omega_{%s}$" % lab)
    ax.set_ylabel(r"$\omega_{%s}/(\mathrm{rad\cdot s^{-1}})$" % lab)
    ax.set_ylim(-22, 28)
    ax.legend(loc="upper right", ncol=2, prop=dict(family="SimSun", size=6.5), handlelength=2.2)
axs[2].plot(t, d["dist"], "k-", lw=0.9)
axs[2].axhline(30, color="k", ls=":", lw=0.6)
axs[2].axhline(15, color="k", ls=":", lw=0.6)
axs[2].text(25.9, 31.5, "减速阈值 30 cm", ha="right", va="bottom", fontsize=6.5, **ZH)
axs[2].set_ylabel(r"$d/\mathrm{cm}$")
axs[2].set_ylim(0, 125)
axs[2].set_xlabel(r"$t/\mathrm{s}$")
axs[2].set_xlim(0, 26)

# 运动段标注
names = ["前进", "横移", "斜行", "旋转", "后退", "停止"]
for c0 in (0.8, 12.8):
    for k, nm in enumerate(names):
        x0 = c0 + 2 * k
        if x0 >= 26:
            break
        for ax in axs[:2]:
            ax.axvline(x0, color="0.6", lw=0.4, ls="-", zorder=0)
        axs[0].text(x0 + 1.0, 24.5, nm, ha="center", va="center", fontsize=6, **ZH)
axs[2].annotate("障碍物移近", xy=(13.3, 20), xytext=(16.5, 70), fontsize=6.5,
                arrowprops=dict(arrowstyle="->", lw=0.6), **ZH)
axs[0].annotate("前进分量按距离\n线性减速", xy=(13.9, 4.6), xytext=(15.2, -16),
                fontsize=6, arrowprops=dict(arrowstyle="->", lw=0.6), **ZH)
for ax in axs:
    ax.tick_params(labelsize=7)
fig.align_ylabels(axs)
fig.savefig(os.path.join(FIG, "fig_velxio_track.png"), bbox_inches="tight", pad_inches=0.02)
print("saved")
