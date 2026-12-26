%PARAMS_NOMINAL  标称参数（与 Python 仿真 sim_mecanum.py 一致）
Tsim = 20;
Km_v = 24*ones(4,1);          % 电机稳态增益 /(rad/s)
tau_v = 0.10*ones(4,1);       % 机电时间常数 /s
Am = -diag(1./tau_v);
Bm = diag(Km_v./tau_v);
q0 = [-0.08; 0.06; 0.12];     % 初始位姿偏差
rng(1);
slipPhase = 2*pi*rand(4,1);
slipSev = 0.30;               % 打滑区段左侧两轮滑移率
dMag = [0.06; -0.05; 0.08];   % 外部扰动等效速度
noiseSeed = 11;
ctrlMode = 2;
