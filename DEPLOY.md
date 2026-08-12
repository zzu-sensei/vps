# 一键部署

适用于全新的 Ubuntu 22.04、24.04 或 26.04 服务器。以 `root` 用户执行：

```bash
curl -fsSL https://raw.githubusercontent.com/zzu-sensei/vps/main/install.sh \
  -o /tmp/stm32-power-install.sh
bash /tmp/stm32-power-install.sh --demo
```

`--demo` 会启动模拟 STM32 数据源；接入真实设备时可以省略。脚本将自动：

1. 从 Docker 官方仓库安装 Docker Engine 与 Compose；
2. 将项目克隆到 `/opt/stm32-power-platform`；
3. 生成数据库、MQTT、API 和 Grafana 随机密码；
4. 构建并启动全部服务；
5. 等待 FastAPI 健康检查通过并显示访问地址。

查看生成的账号：

```bash
grep -E '^(GRAFANA_|MQTT_|API_KEY)' \
  /opt/stm32-power-platform/.env
```

查看容器状态：

```bash
cd /opt/stm32-power-platform
docker compose --profile demo ps
```

## 可选参数

```text
--demo          启动模拟数据源
--dir PATH      指定安装目录
--branch NAME   指定 Git 分支
--help          查看帮助
```

例如：

```bash
bash /tmp/stm32-power-install.sh \
  --dir /opt/my-power-platform \
  --branch main
```

重复执行脚本会从 GitHub 拉取最新代码，并保留已有的 `.env`、数据库和 Grafana 数据卷。

> 脚本不会自动修改云安全组或防火墙。测试时需要按需放行 TCP 3000、8000 和 1883；正式环境建议使用 HTTPS 与 MQTT TLS 8883。

