%RUN_NOMINAL  标称工况：搭建模型 -> PID / ISMC 两次仿真 -> 保存数据与模型截图
here = fileparts(mfilename('fullpath'));
cd(here);
mdl = 'mecanum_robot';
build_model();
params_nominal;
res = struct();
names = {'PID', 'ISMC'};
for m = 1:2
    ctrlMode = m; %#ok<NASGU>
    out = sim(mdl);
    r = pack(out, Tsim);
    res.(names{m}) = r;
    st = stats(r);
    fprintf('%s: rmse_p=%.2f mm  max_p=%.2f mm  max_p_slip=%.2f  max_p_ext=%.2f  rmse_th=%.3f deg  max_th=%.3f\n', ...
        names{m}, st.rmse_p, st.max_p, st.max_p_slip, st.max_p_ext, st.rmse_th, st.max_th);
    res.(names{m}).stats = st;
end
save(fullfile(here, 'nominal.mat'), '-struct', 'res');
% 模型截图
set_param(mdl, 'ShowLineDimensions', 'off');
print(['-s' mdl], '-dpng', '-r400', fullfile(here, 'simulink_model.png'));
print(['-s' mdl], '-dsvg', fullfile(here, 'simulink_model.svg'));
print(['-s' mdl '/车体运动学'], '-dpng', '-r400', fullfile(here, 'simulink_plant.png'));
fprintf('done\n');

function r = pack(out, Tsim_)
r.t = (0:0.01:Tsim_)';
ls = out.logsout;
r.q = grab(ls, 'q', r.t); r.qd = grab(ls, 'qd', r.t); r.wref = grab(ls, 'wref', r.t);
r.w = grab(ls, 'w', r.t); r.u = grab(ls, 'u', r.t);
end

function x = grab(ls, name, t)
ts = ls.getElement(name).Values;
x = flat(ts.Data);
x = interp1(ts.Time, x, t, 'previous', 'extrap');
end

function x = flat(x)
% 列向量信号以 n×1×N 三维数组记录，转为 N×n
if ndims(x) == 3, x = permute(x, [3 1 2]); end
end

function st = stats(r)
e = r.qd - r.q;
e(:, 3) = mod(e(:, 3) + pi, 2*pi) - pi;
ep = hypot(e(:, 1), e(:, 2)) * 1000;
t = r.t;
k = t >= 2;   % 剔除初始收敛段（与 Python 统计口径一致）
st.rmse_p = sqrt(mean(ep(k).^2));
st.max_p = max(ep(k));
st.max_p_slip = max(ep(t >= 6 & t < 9));
st.max_p_ext = max(ep(t >= 12 & t < 15));
st.rmse_th = sqrt(mean(rad2deg(e(k, 3)).^2));
st.max_th = max(abs(rad2deg(e(k, 3))));
end
