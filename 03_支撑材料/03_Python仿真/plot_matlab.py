# -*- coding: utf-8 -*-
"""MATLAB/Simulink 仿真结果绘图：Simulink 模型框图裁剪、蒙特卡洛鲁棒性统计"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import scipy.io as sio
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ML = os.path.join(HERE, "..", "MATLAB仿真")
FIG = os.path.join(HERE, "..", "figures")
plt.rcParams.update({
    "font.family": ["Times New Roman", "SimSun"], "mathtext.fontset": "custom",
    "mathtext.rm": "Times New Roman", "mathtext.it": "Times New Roman:italic", "mathtext.fallback": "stix",
    "font.size": 7.5, "axes.linewidth": 0.6, "xtick.direction": "in", "ytick.direction": "in",
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "legend.frameon": False, "legend.fontsize": 7, "axes.unicode_minus": False, "savefig.dpi": 600,
})
CM = 1 / 2.54
ZH = dict(family="SimSun")

# 1) Simulink 顶层框图：去白边
im = Image.open(os.path.join(ML, "simulink_model.png")).convert("RGB")
a = np.asarray(im)
ys, xs = np.where((a < 245).any(axis=2))
im = im.crop((xs.min() - 20, ys.min() - 20, xs.max() + 20, ys.max() + 20))
im.save(os.path.join(FIG, "fig_simulink.png"), dpi=(600, 600))

# 2) 标称工况统计（与 Python 仿真对照）
nom = sio.loadmat(os.path.join(ML, "nominal.mat"), squeeze_me=True, struct_as_record=False)
stats = {}
for k in ("PID", "ISMC"):
    s = nom[k].stats
    stats[k] = {f: float(getattr(s, f)) for f in s._fieldnames}

# 3) 蒙特卡洛
M = sio.loadmat(os.path.join(ML, "mc.mat"), squeeze_me=True)["M"]   # (2, N, 5)
names = ["rmse_p", "max_p", "rmse_th", "max_th", "max_p_slip"]
mc = {}
for i, k in enumerate(("PID", "ISMC")):
    mc[k] = {n: dict(mean=float(np.nanmean(M[i, :, j])), std=float(np.nanstd(M[i, :, j])),
                     max=float(np.nanmax(M[i, :, j])), p95=float(np.nanpercentile(M[i, :, j], 95)))
             for j, n in enumerate(names)}
mc["N"] = int(M.shape[1])
mc["ratio_rmse_p"] = float(np.nanmean(M[1, :, 0] / M[0, :, 0]))
mc["ismc_better_all"] = bool(np.all(M[1, :, 0] < M[0, :, 0]))

fig, axs = plt.subplots(1, 3, figsize=(8.2 * CM, 4.6 * CM), gridspec_kw=dict(wspace=0.62))
rng = np.random.default_rng(0)
items = [(0, r"位置误差RMSE/mm"), (1, r"最大位置误差/mm"), (2, r"航向误差RMSE/(°)")]
for ax, (j, lab) in zip(axs, items):
    data = [M[0, :, j], M[1, :, j]]
    bp = ax.boxplot(data, widths=0.5, patch_artist=True, showfliers=False,
                    medianprops=dict(color="k", lw=0.9), whiskerprops=dict(lw=0.6),
                    capprops=dict(lw=0.6), boxprops=dict(lw=0.6))
    for patch, fc in zip(bp["boxes"], ("0.85", "w")):
        patch.set_facecolor(fc)
    for x, d, mk in ((1, data[0], "o"), (2, data[1], "^")):
        ax.plot(x + rng.uniform(-0.17, 0.17, len(d)), d, mk, ms=1.6, mfc="none", mec="k", mew=0.35, alpha=0.8)
    ax.set_xticks([1, 2])
    ax.set_xticklabels(["PID", "ISMC"])
    ax.set_ylabel(lab, **ZH)
    ax.set_ylim(bottom=0)
fig.subplots_adjust(left=0.12, right=0.99, bottom=0.12, top=0.97)
fig.savefig(os.path.join(FIG, "fig_mc.png"))
plt.close(fig)

json.dump(dict(nominal=stats, mc=mc), open(os.path.join(ML, "matlab_stats.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print(json.dumps(dict(nominal=stats, mc={k: v for k, v in mc.items()}), ensure_ascii=False, indent=1)[:2500])
