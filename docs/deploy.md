# 部署、模型与数据恢复

## 新服务器

普通用户的设备密钥依赖 Web Crypto 和 IndexedDB。请让用户通过固定的 HTTPS 域名访问，保留请求路径、查询参数、X-Recall-Proof 请求头和 X-Recall-Time 响应头。本机可用 127.0.0.1 调试。局域网普通 HTTP 地址无法满足设备密钥的安全上下文要求。域名、协议或端口变化会切换浏览器存储空间，用户可能需要重新申请绑定。

准备安装了 Docker Engine 和 Compose v2 的 Linux 服务器、可用域名与证书。只复制项目代码和部署配置。不要把开发用 `.local`、`.env`、虚拟环境、node_modules、测试原件或 Git 目录放到公开静态目录。Docker 构建上下文仅有 backend 和 frontend。保留一套 API 实例和一个 Uvicorn 进程。启动时将未完成的后台任务标为中断并允许重试。

1. 在新目录复制 `.env.example` 为 `.env`，权限设为 600。用两次独立的 `openssl rand -hex 24` 设置数据库密码和初始管理员密码。数据库密码嵌入连接 URL，推荐使用十六进制。不要覆盖已有环境文件。
2. 将证书链和私钥分别放入 `deploy/certs/fullchain.pem` 和 `deploy/certs/privkey.pem`，限制私钥读取权限。公网部署时显式设置 `BIND_ADDRESS=0.0.0.0`，SSH 隧道模式保持默认回环绑定。设置 `NGINX_CONF=./deploy/https.conf`、`HTTP_PORT=80`、`HTTPS_PORT=443`、`COOKIE_SECURE=true`。只开放所需的入口端口。HTTP 配置仅用于受限开发环境，纯 HTTP 调试需设置 `COOKIE_SECURE=false`。使用已有外部 TLS 代理时可让其转发至内网 HTTP 入口并保留安全 Cookie。
3. 在含 `docker-compose.yml` 的项目根目录执行以下命令。数据库就绪后 API 自动运行 Alembic，前端镜像使用 Nginx 提供生产包和同源反代。持久卷 pgdata 和 uploads 必须一起保存。证书续期后检查 Nginx 配置并重新加载。

```sh
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose exec frontend nginx -t
docker compose logs --tail=60 backend
```

访问站点的 `/api/health` 和登录页。首次登录 admin 后修改初始密码，在邀请管理中为每人指定名字与角色。修改环境变量不会覆盖已有用户密码。空库可在管理页面上传示例和原件，校验通过后自动发布。更新镜像或迁移前先备份。请勿执行删除数据卷的清理命令。

## 模型与费用

生成服务设置 `AI_API_KEY`、`AI_BASE_URL`（含 /v1，不含 /chat/completions）与 `AI_MODEL`。向量另设 `EMBED_MODEL`、`EMBED_BASE_URL` 和 `EMBED_API_KEY`。不同地址需独立密钥。同地址允许共用密钥。环境变更后重建后端并重启反代。管理员可以在网页调整模型名称、输入输出及向量单价、每日费用上限与请求总数。设置保存后，数据库中的模型名优先于环境初值。密钥永远只在服务器上配置。

支持 OpenAI 兼容 JSON 对话和 embeddings。默认停用。启用前确认允许把选中资料或作答发送给指定供应商，并按真实价格填写每百万 Token 单价。后台使用 UTC 日界，逐次调用预留预算，响应带用量时按用量结算，失败及不可计量调用保留预估。供应商账单是最终依据。建议同步设置供应商端限额。紧急停用阻止后续调用，不会撤销已发出的请求。

`AI_TIMEOUT` 默认 50 秒，`AI_RETRIES` 默认 1，最多重试 3 次。资料分析和索引为后台任务。主观题交卷按题依次评分，大量简答题可能超出反代等待时间，重新打开记录检查结果，未判定题可重试。服务未配置或模型无法确定时不编造分数。经过程序核对的空答计零分。

未开启远端向量时使用 384 维本地词项哈希，仅反映用词相似性。更换远端模型后，按文件点击「更新向量」。检索不会混算不同模型或维度。已发布知识点先用本地向量索引，更新向量时可以一并转为远端模型向量。

## 备份和恢复

备份时停止外部写入，等待后台任务结束。以下命令在项目根目录执行。备份包含账号摘要、历史作答、原文和索引，应保存在受限且加密的位置。`.env` 和证书另行保管。

```sh
set -eu
umask 077
b="backups/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$b"
docker compose stop frontend backend
docker compose exec -T postgres pg_dump -U recall -d recall -Fc > "$b/recall.dump"
docker compose run --rm --no-deps -T backend tar -C /data -czf - . > "$b/uploads.tgz"
docker compose start backend frontend
(cd "$b" && sha256sum recall.dump uploads.tgz > SHA256SUMS)
```

恢复时使用新的空项目与空卷，避免覆盖原库。设置正确的备份目录，先核对摘要，再解包。主版本需与备份兼容并安装 vector 扩展。

```sh
set -eu
b=/path/to/backup
(cd "$b" && sha256sum -c SHA256SUMS)
docker compose build
docker compose up -d --wait postgres
docker compose exec -T postgres pg_restore --exit-on-error --no-owner -U recall -d recall < "$b/recall.dump"
docker compose run --rm --no-deps -T backend tar -C /data -xzf - < "$b/uploads.tgz"
docker compose exec -T postgres psql -U recall -d recall -c 'DELETE FROM sessions'
docker compose up -d
```

核对原件下载、解析页数、检索命中、分析版本和测试历史后再切换流量。定期演练恢复，不要只保留同一台机器上的备份。
