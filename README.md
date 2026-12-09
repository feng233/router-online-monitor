# 路由器在线监控

> [!IMPORTANT]
> **AI 编写声明**：本项目由 AI（DeepSeek Harness 编码代理）编写，人类负责提出需求、验收与部署。AI 生成的代码、文档和测试可能存在错误，使用前请自行审查与验证。

自托管的多路由器客户端在线监控面板。定时轮询路由器，把每个客户端的在线状态记录成会话，在 WEB 页面用 **24 小时长条**展示，支持按日期回看、每日总时长、客户端重命名/隐藏，以及多台路由器。已适配 OpenWrt、TP-Link（WDR/Archer dynaform）、H3C Magic（NX54）、小米 / 红米 MiWiFi、华硕 ASUSWRT、通用 JSON API 和内置演示数据。

- 后端：Python 3.12 标准库 + SQLite，无第三方 Python 依赖
- 前端：原生 HTML / CSS / JavaScript，无构建步骤
- 部署：单容器，数据持久化在 `/data/monitor.db`
- 镜像体积小，启动快，适合放在 NAS、软路由或家里常开的小主机上

## 功能

| 功能 | 说明 |
| --- | --- |
| 24 小时时间线 | 每台客户端一条长条，在线时段高亮，离线/无记录为深色底 |
| 实时状态 | 在线客户端显示绿色徽标，当前时间有橙色刻度线 |
| 每日总时长 | 每行显示当日累计在线时长，跨天/多段会话自动合并 |
| 历史日期 | 顶部日期选择器或前后一天按钮，查看任意已记录日期 |
| 多路由器 | 可添加任意数量路由器，顶部标签筛选；全部视图按路由器分组展示 |
| 路由器类型 | OpenWrt ubus、TP-Link WDR/Archer、H3C Magic、小米 MiWiFi、华硕 ASUSWRT、通用 JSON API、演示数据 |
| 排序 | 稳定顺序（刷新不跳动）、名称、当日时长、最近在线；可拖拽行首手柄手动排序，离线设备始终置底 |
| 离线开关 | 一键隐藏当天离线设备；当天无记录的已知设备也会显示在离线组 |
| 连接状态 | 行首拖拽、当日时长前显示有线/WiFi 图标；H3C 同时合并无线与 LAN 有线终端 |
| 设备详情 | 点击设备名称查看 IP/MAC、连接方式、频段/信道、协商速率、信号、首次发现、最后在线、当日时间线、最近 7 天时长 |
| 日期面板 | 自定义月历，仅可选择有记录的日期，支持月份切换、今天/昨天快捷选择，不能选择未来 |
| 数据库 | 可导出全部或单台路由器数据库；支持导入恢复；删除数据库前自动备份 |
| 编辑 / 隐藏 | 「编辑」中重命名；设备离线时可删除客户端及历史；隐藏客户端可随时恢复 |
| 持久化 | 所有记录写入 SQLite，容器重建不丢数据 |
| CSV 导出 | 按日期导出客户端、总时长与在线时段 |
| 自动刷新 | 今天视图每 20 秒刷新，页面切回前台立即刷新 |
| 时区 | 通过 `TZ` 配置，默认 `Asia/Shanghai`，按本地自然日统计 |

## 快速开始

需要已安装 Docker（或 Docker Desktop）。

```bash
# 方式一：docker build
docker build -t router-monitor:1.0.0 .
docker run -d \
  --name router-monitor \
  -p 8787:8080 \
  -v router-monitor-data:/data \
  -e TZ=Asia/Shanghai \
  --restart unless-stopped \
  router-monitor:1.0.0
```

```bash
# 方式二：docker compose
docker compose up -d --build
```

打开 <http://localhost:8787>。

首次进入没有数据，点击「添加路由器」：

- 想先看效果：类型选 **演示数据**，保存后会生成 7 台模拟设备和最近 14 天记录。
- 真实路由器：从下拉框选 **OpenWrt**、**TP-Link**、**H3C Magic**、**小米 / 红米**、**华硕 ASUSWRT** 或 **JSON API**，填写地址和凭据。

停止 / 升级：

```bash
docker compose down          # 停止，保留数据卷
docker compose up -d --build # 重新构建并启动
```

## 路由器接入

### 1. 演示数据（零配置）

添加路由器时选择「演示数据」，无需地址和密码。系统会按一周作息生成 7 台设备的在线记录，用于预览时间线、日期切换、改名和隐藏。

### 2. OpenWrt（ubus / LuCI）

适用于原版 OpenWrt、ImmortalWrt、LEDE 等带 LuCI 的系统。

1. 确保路由器已开启 LuCI（`uhttpd`）和 `rpcd`，并能访问 `http://路由器IP/ubus`。
2. 在面板中添加路由器：
   - 地址：`http://192.168.1.1`（会自动使用 `/ubus`）
   - 用户名：通常为 `root`
   - 密码：路由器后台密码
   - 采集间隔：建议 30 秒（最低 10 秒）
3. 点「测试连接」，成功会显示当前在线的 Wi‑Fi 客户端数量。

实现方式：通过 ubus JSON-RPC 登录，调用 `iwinfo devices` / `iwinfo assoclist` 获取无线关联客户端，再通过 `luci-rpc getDHCPLeases` 和 `getHostHints` 补充 IP 与主机名。

> 当前 OpenWrt 适配器统计的是 **Wi‑Fi 关联客户端**。有线客户端可通过下面的 JSON API 方式自行提供。

若 HTTPS 使用自签名证书，面板会忽略证书错误（家庭内网场景）。

### 3. TP-Link（WDR / Archer 家用路由器）

适用于使用 dynaform 管理界面的 TP-Link 家用路由器，已实测 **TL-WDR6500 千兆版**。

1. 地址填路由器后台地址，例如 `http://192.168.0.1`。
2. 管理密码填路由器登录密码（不需要用户名）。
3. 点「测试连接」，成功会显示当前在线终端数量。

实现方式：按 TP-Link 页面的密码编码算法登录，取得 `stok` 后请求 `/stok=<stok>/ds` 的 `online_host` 表。适配器会缓存会话，避免每 30 秒重复登录。

> 该方法适用于旧版 dynaform 接口。较新的 Archer 型号如果使用 RSA/AES 登录，会提示登录失败，需要单独适配。

### 4. H3C Magic（NX54 等）

已实测 **H3C NX54**。

1. 地址填 `http://192.168.124.1`（或实际管理地址）。
2. 管理密码填 H3C Magic 管理密码（不需要用户名）。
3. 点「测试连接」，成功会显示当前在线终端数量。

实现方式：使用 H3C 登录页的密码替换算法提交登录，从返回的 `resultInfo` 中取会话号；同时读取无线客户端页（频段/信道/协商速率/信号）和接入用户列表页（含 `LAN` 有线终端），合并后只保留在线终端。

> 不同 H3C 型号/固件的页面结构可能不同；若提示找不到客户端列表，请提供型号与固件版本以便适配。

### 5. 小米 / 红米 MiWiFi（实验）

1. 地址填 `http://192.168.31.1`（或实际管理地址）。
2. 用户名通常为 `admin`，密码填小米路由器管理密码。
3. 适配器会读取登录页中的 `key`、`deviceId` 与 `newEncryptMode`，自动选择 SHA1 / SHA256 登录，再读取 `xqsystem/device_list`。

> 小米固件版本差异较大，此适配器为实验性支持；若登录失败，请提供型号、固件版本，或改用 JSON API。

### 6. 华硕 ASUSWRT（实验）

1. 地址填 `http://192.168.50.1`（或实际管理地址）。
2. 用户名默认 `admin`，密码填路由器管理密码。
3. 适配器通过 `login.cgi` 获取 `asus_token`，再读取 `appGet.cgi?hook=get_clientlist()`。

> 适用于经典 ASUSWRT 登录接口；部分较新固件使用 `login_v2.cgi`，暂未覆盖。

### 7. JSON API（通用）

任何能返回客户端列表的 HTTP 接口都可以接入，适合：
- 华硕/小米/爱快/OpenWrt 等路由器的自定义脚本或插件
- Home Assistant、Node-RED、软路由 API
- 从 DHCP 租约、ARP 表或防火墙导出在线设备

接口返回以下任一结构即可：

```json
[
  {"mac": "AA:BB:CC:DD:EE:01", "ip": "192.168.1.20", "hostname": "小明的手机", "online": true}
]
```

```json
{
  "clients": [
    {"mac": "AA:BB:CC:DD:EE:01", "ip": "192.168.1.20", "hostname": "小明的手机", "online": true},
    {"mac": "AA:BB:CC:DD:EE:02", "ip": "192.168.1.21", "hostname": "客厅电视", "online": false}
  ]
}
```

也支持 `devices` / `results` / `data` / `hosts` 作为数组字段名，以及以 MAC 为 key 的字典。字段兼容：

- MAC：`mac`、`macaddr`、`mac_address`、`hwaddr`
- IP：`ip`、`ipaddr`、`ip_address`、`address`
- 名称：`hostname`、`name`、`host`、`nickname`
- 在线：`online`、`active`、`connected`、`is_online`、`state`

`online: false` 的条目会被忽略；未提供 `online` 时默认视为在线。接口可选 Bearer Token，会以 `Authorization: Bearer <token>` 发送。

## 使用说明

### 时间线

- 横轴固定为所选日期的 `00:00 – 24:00`，每 2 小时一个刻度，细线为每小时。
- 绿色长条 = 在线时段；深色底 = 离线或没有记录。
- 鼠标悬停在线段可查看起止时间与时长。
- 当前时间用橙色竖线标记；在线且仍在持续的会话会更亮。
- 行右侧显示该客户端当天的总在线时长，包含多段会话。
- 选择「全部路由器」时，时间线按路由器分组显示；选择单台路由器则只显示该组。

### 排序与离线

- 默认「稳定顺序」：新设备追加到末尾，刷新数据时已有设备不跳动，只有当天离线设备会移到组内最后。
- 可切换「名称」「当日时长」「最近在线」排序；离线设备始终置底。
- 在「稳定顺序」下，拖动客户端最左侧的六点手柄可手动调整顺序；顺序会写入数据库，刷新和重启后保持。
- 右上角「显示离线」可一键隐藏当天离线设备（历史日期不受影响），开关状态会记忆在浏览器本地。
- 「显示已隐藏」用于查看和恢复被隐藏的客户端。

### 客户端管理

- **设备详情**：点击设备名称打开详情，可查看 IP、MAC、所属路由器、连接方式、频段/信道、协商速率、信号强度、首次发现、最后在线、当日时间线和最近 7 天在线时长。
- 行内会显示拖拽手柄，并在当日在线时长前显示有线/WiFi 小图标；悬停图标可查看具体连接方式。
- 适配器无法获取连接方式时会显示未知。
- **编辑**：行右侧铅笔图标或详情页「编辑」；可以重命名。设备当前离线时，编辑窗口会启用「删除客户端」；删除会同时移除该设备的历史记录，在线设备不能删除。
- **重命名**：保存后只影响本系统显示，不修改路由器配置。留空保存可恢复路由器上报的主机名。
- **隐藏**：编辑窗口中切换「隐藏客户端 / 恢复显示」；隐藏后可在「显示已隐藏」中重新找到。隐藏操作支持 Toast 撤销。
- 搜索框可按名称、IP、MAC 或路由器名过滤。

### 日期与统计

- 顶部 `‹` / `›` 切换前后一天，「今天」回到当天。
- 点击日期区域打开自定义月历，只有存在记录的日期可选；没有数据的日期会置灰，不能点击。
- 未来日期不可选；「今天」始终可选，用于查看实时状态。
- 四张统计卡分别显示：当前在线、当日在线总时长、监控路由器、已隐藏数量。
- 选择单台路由器后，统计与时间线只显示该路由器的客户端。

### 多路由器

- 顶部标签展示每台路由器的在线数量与采集状态：绿点正常、红点异常、灰点停用/等待首采。
- 「全部路由器」视图按路由器分组，每组显示名称、类型、在线/总数，并有独立设置入口。
- 悬停标签或分组标题上的齿轮图标可编辑地址、凭据、采集间隔，或删除路由器。
- 删除路由器会一并删除其客户端和历史记录。

## 数据与运维

### 持久化

容器内数据库路径：`/data/monitor.db`（SQLite WAL 模式）。

Compose / 运行命令使用命名卷 `router-monitor-data`。只要卷保留，重建容器不会丢数据。

### 备份与恢复

页面右上角「数据」提供完整数据库备份/恢复/清理：

- 导出：可选择「全部路由器」或「单台路由器」；单台只包含该路由器配置、它下面的全部客户端和历史记录
- 导入：选择 `.db` 文件后覆盖当前数据库，可用于迁移设备或恢复误删数据
- 删除数据库：清空全部路由器、客户端和历史记录；删除前会自动在服务器生成备份，并提供下载
- 导入接口为 `POST /api/restore`，导出为 `GET /api/backup`（单台路由器加 `?router_id=<id>`），删除为 `POST /api/database/reset`

也可以在容器内手动备份：

```bash
docker exec router-monitor python -c "import sqlite3; s=sqlite3.connect('/data/monitor.db'); d=sqlite3.connect('/data/backup.db'); s.backup(d); d.close(); s.close()"
docker cp router-monitor:/data/backup.db ./monitor-backup.db
```

> 导出的数据库包含明文路由器密码，请按敏感文件保管，不要上传公共网盘或提交到 Git。
> 删除数据库前的自动备份保存在数据目录的 `backups/` 中（容器内 `/data/backups`），默认保留最近 20 份。

### 保留天数

默认保留 365 天，可用环境变量调整：

```yaml
environment:
  RETENTION_DAYS: "180"
```

过期清理只删除已关闭的会话，不影响客户端名称/隐藏设置。

### 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `TZ` | `Asia/Shanghai` | 自然日边界、时间轴、演示作息的时区 |
| `PORT` | `8080` | 容器内监听端口 |
| `BIND` | `0.0.0.0` | 监听地址 |
| `DATA_DIR` | `/data` | SQLite 所在目录（镜像内） |
| `RETENTION_DAYS` | `365` | 会话保留天数，`0` 表示不清理 |
| `LOG_LEVEL` | `INFO` | 日志级别 |

### 绑定挂载权限

镜像以 UID/GID `10001` 的非 root 用户运行。若把宿主机目录直接挂载到 `/data`，请确保该目录对 `10001` 可写：

```bash
sudo chown -R 10001:10001 /path/to/router-monitor-data
```

命名卷方式无需手动处理。

## 安全说明

- 面板本身**没有登录认证**，默认面向家庭内网。不要直接暴露到公网。
- 如需外网访问，请放在带认证的反向代理（Nginx / Caddy / Authelia 等）后面，并启用 HTTPS。
- OpenWrt 密码、TP-Link / H3C / 小米 / 华硕管理密码、JSON Token 需要用于轮询，会以明文形式保存在 SQLite 中。请限制数据目录权限，不要把数据库提交到代码仓库。
- 轮询请求由服务端发起，地址由管理员填写，请勿让不可信用户修改路由器配置。

## 工作原理

1. 调度器按每台路由器的间隔发起采集，同一台路由器不会并发采集。
2. 适配器返回当前在线客户端列表；服务端按 MAC 归一化。
3. 首次出现的客户端写入 `clients` 表；在线状态变化形成 `sessions` 会话：
   - 持续在线：延长当前开放会话的 `last_ts`；
   - 超过 `max(3 × 间隔, 120s)` 未再出现：关闭会话；
   - 路由器采集失败：保留会话，不误判离线，状态栏标红。
4. 查询某一天时，将会话裁剪到自然日边界，合并间隔 ≤ 45 秒的相邻会话，得到时间线条和总时长。
5. 所有时间以 Unix 时间戳存储，展示时按 `TZ` 计算自然日，修改时区不会破坏历史记录。

> 这是「在线状态」监控，不是流量统计；精度受采集间隔限制，默认 30 秒。

## 本地开发与测试

无需安装任何 Python 依赖：

```bash
# macOS / Linux
PORT=8787 DATA_DIR=./data python -m app.server

# Windows PowerShell
$env:PORT=8787; $env:DATA_DIR='./data'; python -m app.server
```

接口测试（会使用独立的临时数据目录）：

```bash
python -m unittest discover -s tests -v
```

前端 DOM 冒烟测试（可选，需 jsdom；先启动一个实例并添加演示路由器）：

```bash
npm install --prefix .uicheck --no-save jsdom
# 另开终端：PORT=8787 DATA_DIR=./.ui-data python -m app.server
# 然后在页面中添加一台“演示数据”路由器，或调用 POST /api/routers
BASE_URL=http://127.0.0.1:8787 node tests/ui_smoke.mjs
```

## 目录结构

```
.
├── app/
│   ├── server.py          # HTTP API + 静态文件服务
│   ├── poller.py          # 调度器与会话落库
│   ├── adapters.py        # OpenWrt / TP-Link / H3C / 小米 / 华硕 / JSON / Demo
│   ├── demo.py            # 演示数据与历史回填
│   ├── db.py              # SQLite 结构与连接
│   ├── timeutil.py        # 时区与自然日工具
│   └── static/            # 前端页面
├── tests/
│   ├── test_api.py
│   ├── test_adapters.py
│   └── ui_smoke.mjs
├── Dockerfile
├── docker-compose.yml
└── README.md
```

## 已知限制

- 无用户系统、无告警通知、无流量统计。
- OpenWrt 适配器仅统计 Wi‑Fi 关联客户端；需要有线设备时请用 JSON API 提供完整列表。
- TP-Link 适配器仅覆盖旧版 dynaform 接口；RSA/AES 登录的新型号暂不支持。
- H3C 适配器按 NX54 页面结构解析，其他 Magic 型号可能需要调整。
- 小米 / 华硕适配器为实验性支持，尚未覆盖全部固件；失败时可改用 JSON API。
- 华为 / 荣耀、部分新版 TP-Link（RSA/AES 登录）暂未单独适配，可通过 JSON API 接入。
- 排序提供稳定顺序与名称/时长等模式，暂不支持手动拖动排序。
- 轮询间隔决定了时长精度；路由器重启或面板停机期间无法补采。
- 单实例 SQLite，适合家庭/小团队规模；不建议多副本并发写同一数据库。

## GitHub 开源

项目地址：**<https://github.com/feng233/router-online-monitor>**

本项目以 **MIT License** 开源，欢迎提交 Issue / Pull Request。

```bash
git clone https://github.com/feng233/router-online-monitor.git
cd router-online-monitor
docker compose up -d --build
```

> 仓库不包含 `data/` 下的数据库、路由器密码或任何个人信息；这些路径已在 `.gitignore` 中排除。

### 参与贡献

- Fork 仓库并创建功能分支
- 提交前运行 `python -m unittest discover -s tests -v`
- 发起 Pull Request，说明改动内容和验证方式

## License

MIT
