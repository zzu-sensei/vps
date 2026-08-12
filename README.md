# STM32 电力物联网监测与负荷预测平台

面向电气工程实验和作品集展示的轻量平台。STM32/ESP32 通过 MQTT 上传电压、电流、有功功率、功率因数、频率、电能和温度；FastAPI 将数据写入 PostgreSQL；Grafana 展示实时曲线；API 提供短期负荷预测。

## 架构

```text
STM32 / ESP32 ──MQTT QoS 1──> Mosquitto ──> FastAPI subscriber
                                                │
                                                v
                                            PostgreSQL
                                             │       │
                                             v       v
                                          Grafana  Forecast API
```

## 快速启动

新 Ubuntu 服务器可以使用 [`install.sh`](install.sh) 一键部署，具体命令见 [`DEPLOY.md`](DEPLOY.md)。

```bash
cp .env.example .env
nano .env                     # 修改全部密码
docker compose up -d --build
docker compose --profile demo up -d simulator
```

访问地址：

- FastAPI 文档：`http://服务器IP:8000/docs`
- Grafana：`http://服务器IP:3000`
- MQTT：`服务器IP:1883`

## MQTT 协议

Topic 为 `power/{device_id}/telemetry`，QoS 建议为 1：

```json
{
  "device_id": "stm32-lab-01",
  "timestamp": "2026-08-12T12:00:00+00:00",
  "voltage": 220.4,
  "current": 1.52,
  "active_power": 318.2,
  "power_factor": 0.95,
  "frequency": 50.01,
  "energy_kwh": 12.345,
  "temperature": 28.4,
  "metadata": {"firmware": "0.1.0"}
}
```

STM32 JSON 组包示例位于 `firmware/stm32_mqtt_example.c`。设备时钟应由 RTC 与 NTP/SNTP 校准，统一使用 UTC ISO 8601。

## API

| 方法 | 地址 | 说明 |
|---|---|---|
| `GET` | `/health` | 健康检查 |
| `GET` | `/api/v1/devices` | 设备和最后在线时间 |
| `GET` | `/api/v1/measurements?device_id=stm32-demo-01` | 历史测量值 |
| `GET` | `/api/v1/summary?device_id=stm32-demo-01&hours=24` | 电气指标摘要 |
| `GET` | `/api/v1/forecast?device_id=stm32-demo-01&horizon_hours=24` | 小时负荷预测 |
| `POST` | `/api/v1/measurements` | HTTP 写入，需要 `X-API-Key` |

预测器使用线性趋势和小时季节性残差，给出 95% 经验区间。它适合课程演示和基线系统，不应直接用于电网调度。收集 7～14 天以上的数据后更有参考价值。

## 资源与安全

- Compose 服务内存上限合计约 1.1GB，适合 2GB VPS。
- PostgreSQL、Grafana 和 MQTT 使用 Docker 卷持久化。
- MQTT 禁止匿名访问，但 1883 是明文协议；正式公网使用应配置域名和 TLS 8883。
- Grafana 禁止自行注册；首次启动前必须修改管理员密码。
- `.env` 已忽略，严禁提交密钥或密码。
- 强电测量必须使用合规隔离传感器、保险丝和保护外壳。

## 验证

```bash
python -m unittest discover -s tests
python -m compileall api scripts
docker compose config
```

