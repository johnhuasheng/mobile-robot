/*
 * 四麦克纳姆轮全向移动机器人 —— 下位机运动控制固件 (Arduino Mega 2560)
 * 功能：串口指令解析 -> 逆运动学 -> 4 路增量式PID+速度前馈转速闭环
 *       -> 超声波前向避障减速 -> 状态回传
 * velxio 仿真接线（受平台元件数量限制，1、2号轮接入编码器减速电机实体模型，
 * 3、4号轮由固件内一阶电机模型代替，控制算法与实体轮完全相同）：
 *   TB6612FNG: PWMA-D5 AIN1-D7 AIN2-D8 PWMB-D6 BIN1-D10 BIN2-D11 STBY-D9
 *   轮1编码器: A-D2(INT) B-D4      轮2编码器: A-D3(INT) B-D12
 *   HC-SR04  : TRIG-D14 ECHO-D15
 * 串口指令（115200）：  V vx vy wz   (m/s, m/s, rad/s)    S 急停    D 演示模式
 */
#include <Arduino.h>

// ---------------- 机构参数 ----------------
const float R_W   = 0.05f;          // 轮半径 /m
const float L_AB  = 0.16f + 0.14f;  // a+b /m
const float TS    = 0.01f;          // 转速环周期 10 ms
const float CPR   = 11.0f * 30.0f * 2.0f;  // A相双边沿计数：11线×30减速比×2

// ---------------- 引脚 ----------------
const uint8_t PWM_PIN[2] = {5, 6};
const uint8_t IN1_PIN[2] = {7, 10};
const uint8_t IN2_PIN[2] = {8, 11};
const uint8_t STBY_PIN = 9;
const uint8_t ENC_A[2] = {2, 3};
const uint8_t ENC_B[2] = {4, 12};
const uint8_t TRIG_PIN = 14, ECHO_PIN = 15;

volatile long encCnt[2] = {0, 0};
void isrEnc0() { encCnt[0] += (digitalRead(ENC_A[0]) == digitalRead(ENC_B[0])) ? 1 : -1; }
void isrEnc1() { encCnt[1] += (digitalRead(ENC_A[1]) == digitalRead(ENC_B[1])) ? 1 : -1; }

// ---------------- 增量式PID + 速度前馈（比例先行 + 抗积分饱和） ----------------
struct IncPID {
  float kp, ki, kff;
  float ui = 0, yPrev = 0;
  float update(float ref, float y) {
    float uff = kff * ref;
    ui += ki * TS * (ref - y) - kp * (y - yPrev);   // 比例项作用于测量值，避免设定值突变冲击
    yPrev = y;
    ui = constrain(ui, -1.0f - uff, 1.0f - uff);    // 抗积分饱和
    return constrain(uff + ui, -1.0f, 1.0f);
  }
  void reset() { ui = 0; yPrev = 0; }
};

IncPID pid[4];
float wRef[4] = {0}, wMeas[4] = {0}, duty[4] = {0};
float Kmot = 30.0f;          // 电机静态增益 (rad/s)/占空比，上电自整定
float wMax = 30.0f;
float vVirt[2] = {0, 0};     // 3、4号虚拟轮状态
const float TAU_V = 0.08f;

float cmdVx = 0, cmdVy = 0, cmdWz = 0;
float distCm = 400.0f, kSafe = 1.0f;
bool demo = true;
unsigned long tDemo0 = 0;

// ---------------- 电机驱动 ----------------
void driveMotor(uint8_t i, float u) {
  int pwm = (int)(fabs(u) * 255.0f + 0.5f);
  digitalWrite(IN1_PIN[i], u >= 0 ? HIGH : LOW);
  digitalWrite(IN2_PIN[i], u >= 0 ? LOW : HIGH);
  analogWrite(PWM_PIN[i], pwm);
}

// ---------------- 逆运动学 ----------------
void inverseKinematics(float vx, float vy, float wz, float w[4]) {
  w[0] = (vx - vy - L_AB * wz) / R_W;   // 左前
  w[1] = (vx + vy + L_AB * wz) / R_W;   // 右前
  w[2] = (vx + vy - L_AB * wz) / R_W;   // 左后
  w[3] = (vx - vy + L_AB * wz) / R_W;   // 右后
  float m = 0;                           // 等比例限幅，保持运动方向不变
  for (int i = 0; i < 4; i++) m = max(m, fabs(w[i]));
  if (m > 0.85f * wMax) for (int i = 0; i < 4; i++) w[i] *= 0.85f * wMax / m;
}

// ---------------- 超声波测距 ----------------
float readDistance() {
  digitalWrite(TRIG_PIN, LOW);  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH); delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);
  unsigned long d = pulseIn(ECHO_PIN, HIGH, 25000UL);
  return d == 0 ? 400.0f : d / 58.0f;
}

// ---------------- 电机参数自整定（开环阶跃辨识静态增益） ----------------
void identifyMotor() {
  Serial.println(F("# 电机静态增益辨识: 开环占空比 0.6, 0.8 s"));
  for (int i = 0; i < 2; i++) driveMotor(i, 0.6f);
  delay(500);
  long c0[2] = {encCnt[0], encCnt[1]};
  delay(300);
  long c1[2] = {encCnt[0], encCnt[1]};
  for (int i = 0; i < 2; i++) driveMotor(i, 0);
  float w = 0;
  for (int i = 0; i < 2; i++) w += fabs((c1[i] - c0[i]) / CPR * TWO_PI / 0.3f);
  w *= 0.5f;
  if (w > 1.0f) Kmot = w / 0.6f;
  wMax = Kmot;
  for (int i = 0; i < 4; i++) { pid[i].kff = 1.0f / Kmot; pid[i].kp = 0.25f / Kmot; pid[i].ki = 6.0f / Kmot; }
  Serial.print(F("# K = ")); Serial.print(Kmot, 2); Serial.println(F(" rad/s per duty"));
  delay(400);
}

// ---------------- 演示任务：前进-横移-斜行-原地旋转-停止 ----------------
void demoCommand(float t) {
  float v = 0.45f * wMax * R_W;          // 线速度幅值随电机能力自适应
  float w = 0.35f * wMax * R_W / L_AB;
  t = fmod(t, 12.0f);
  if      (t < 2.0f)  { cmdVx = v;  cmdVy = 0;  cmdWz = 0; }
  else if (t < 4.0f)  { cmdVx = 0;  cmdVy = v;  cmdWz = 0; }
  else if (t < 6.0f)  { cmdVx = v * 0.707f; cmdVy = -v * 0.707f; cmdWz = 0; }
  else if (t < 8.0f)  { cmdVx = 0;  cmdVy = 0;  cmdWz = w; }
  else if (t < 10.0f) { cmdVx = -v; cmdVy = 0;  cmdWz = 0; }
  else                { cmdVx = 0;  cmdVy = 0;  cmdWz = 0; }
}

// ---------------- 串口指令解析 ----------------
char buf[48]; uint8_t bl = 0;
void parseSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      buf[bl] = 0;
      if (bl > 0) {
        if (buf[0] == 'V') { float a, b, c2; if (sscanf(buf + 1, "%f %f %f", &a, &b, &c2) == 3) { cmdVx = a; cmdVy = b; cmdWz = c2; demo = false; } }
        else if (buf[0] == 'S') { cmdVx = cmdVy = cmdWz = 0; demo = false; }
        else if (buf[0] == 'D') { demo = true; tDemo0 = millis(); }
      }
      bl = 0;
    } else if (bl < sizeof(buf) - 1) buf[bl++] = c;
  }
}

void setup() {
  Serial.begin(115200);
  for (int i = 0; i < 2; i++) {
    pinMode(PWM_PIN[i], OUTPUT); pinMode(IN1_PIN[i], OUTPUT); pinMode(IN2_PIN[i], OUTPUT);
    pinMode(ENC_A[i], INPUT_PULLUP); pinMode(ENC_B[i], INPUT_PULLUP);
  }
  pinMode(STBY_PIN, OUTPUT); digitalWrite(STBY_PIN, HIGH);
  pinMode(TRIG_PIN, OUTPUT); pinMode(ECHO_PIN, INPUT);
  attachInterrupt(digitalPinToInterrupt(ENC_A[0]), isrEnc0, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ENC_A[1]), isrEnc1, CHANGE);
  Serial.println(F("# Mecanum lower controller ready"));
  identifyMotor();
  tDemo0 = millis();
}

void loop() {
  static unsigned long tPrev = micros(), tPrint = 0, tSonar = 0;
  static long cPrev[2] = {0, 0};
  static uint16_t k = 0;
  parseSerial();

  if (millis() - tSonar >= 100) {                     // 10 Hz 超声波测距
    tSonar = millis();
    distCm = readDistance();
    // 前向安全距离：30 cm 起线性减速，15 cm 内禁止前进
    kSafe = constrain((distCm - 15.0f) / 15.0f, 0.0f, 1.0f);
  }

  unsigned long now = micros();
  if (now - tPrev < (unsigned long)(TS * 1e6f)) return;
  tPrev += (unsigned long)(TS * 1e6f);

  if (demo) demoCommand((millis() - tDemo0) * 1e-3f);
  float vx = cmdVx > 0 ? cmdVx * kSafe : cmdVx;      // 仅限制朝向障碍物的前进分量
  inverseKinematics(vx, cmdVy, cmdWz, wRef);

  // 实体轮 1、2：编码器测速 + 一阶低通
  noInterrupts(); long c[2] = {encCnt[0], encCnt[1]}; interrupts();
  for (int i = 0; i < 2; i++) {
    float w = (c[i] - cPrev[i]) / CPR * TWO_PI / TS;
    cPrev[i] = c[i];
    wMeas[i] += 0.35f * (w - wMeas[i]);
    duty[i] = pid[i].update(wRef[i], wMeas[i]);
    driveMotor(i, duty[i]);
  }
  // 虚拟轮 3、4：一阶电机模型（与实体轮共用同一控制器）
  for (int j = 0; j < 2; j++) {
    int i = j + 2;
    duty[i] = pid[i].update(wRef[i], wMeas[i]);
    vVirt[j] += TS / TAU_V * (Kmot * duty[i] - vVirt[j]);
    wMeas[i] = vVirt[j];
  }

  if (++k >= 5) {                                     // 20 Hz 状态回传（Serial Plotter 格式）
    k = 0;
    Serial.print(F("ref1:")); Serial.print(wRef[0], 2);
    Serial.print(F(",w1:"));  Serial.print(wMeas[0], 2);
    Serial.print(F(",ref2:")); Serial.print(wRef[1], 2);
    Serial.print(F(",w2:"));  Serial.print(wMeas[1], 2);
    Serial.print(F(",w3:"));  Serial.print(wMeas[2], 2);
    Serial.print(F(",w4:"));  Serial.print(wMeas[3], 2);
    Serial.print(F(",dist:")); Serial.println(distCm, 0);
  }
}
