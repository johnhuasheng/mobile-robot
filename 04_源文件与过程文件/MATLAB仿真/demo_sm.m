%DEMO_SM  在 MATLAB 桌面中运行：打开 Simscape Multibody 整车模型，按 ISMC 仿真结果驱动，
%         并在 Mechanics Explorer 中观看三维 AMR 沿“8”字轨迹运动
here = fileparts(mfilename('fullpath'));
cd(here);
mdl = 'amr_multibody';
if ~exist(fullfile(here, [mdl '.slx']), 'file'), build_sm(true); end
S = load(fullfile(here, 'nominal.mat'));
t = S.ISMC.t; q = S.ISMC.q; q(:, 3) = unwrap(q(:, 3));
phi = cumtrapz(t, S.ISMC.w);
ts_x = timeseries(q(:, 1), t); ts_y = timeseries(q(:, 2), t); ts_th = timeseries(q(:, 3), t);
for i = 1:4, eval(sprintf('ts_phi%d = timeseries(phi(:, %d), t);', i, i)); end
Tend = t(end); mBody = 13; mLoad = 5; mWheel = 0.5;
open_system(mdl);
try, set_param(mdl, 'SimscapeMultibodyOpenEditorOnUpdate', 'on'); catch, end
sim(mdl);
