# RE:CALL 独立部署版

包含 Vue 网页、FastAPI 后端、数据库迁移和 Flutter Android 源码。此包用于新建独立实例，不连接原服务。

## 本机启动

安装 Docker 和 Docker Compose v2。在克隆后的项目根目录打开终端。

1. 复制 .env.example 为 .env。Windows PowerShell 可运行 `Copy-Item .env.example .env`，Linux 和 macOS 可运行 `cp .env.example .env`。
2. 打开 .env，分别设置 POSTGRES_PASSWORD 和 ADMIN_PASSWORD。建议使用两个不同的至少 24 位随机字母数字组合，避免数据库地址转义问题。本机 HTTP 测试使用 COOKIE_SECURE=false，分享版模板已经设置。AI 参数可以留空。
3. 执行 `docker compose up -d --build`。第一次构建需要联网下载镜像与依赖。数据库迁移会自动执行。
4. 访问 http://127.0.0.1:8080/api/health 检查服务，正常后访问 http://127.0.0.1:8080/ 。账号为 admin，首次密码为上面填写的 ADMIN_PASSWORD。修改环境变量不会重置已有账号。
5. 在管理员菜单中管理课程，先新建课程并上传自己的资料，再通过邀请创建学生账号。注册时首台自动批准，普通账号最多五台设备。
6. 排错使用 `docker compose logs --tail 100 backend`。停止可执行 `docker compose down`，保留数据卷。

## 安卓调试

安装 Flutter、Android SDK 和 JDK 17，进入 mobile 目录执行以下命令。电脑需先启动上述网页服务，手机开启 USB 调试。

    flutter pub get
    adb reverse tcp:8080 tcp:8080
    flutter run --dart-define=RECALL_URL=http://127.0.0.1:8080

发布到公网前按 docs/deploy.md 设置自己的域名和 HTTPS，并将 COOKIE_SECURE 改回 true。正式构建时使用自己的签名、应用标识和 HTTPS 服务地址，地址末尾不带 /api。

## 数据与配置

新数据库从空课程列表开始。仓库只提供独立部署所需的应用代码、通用资源和配置模板。API 接口实现保留，未附带原站点地址、用户记录、课程内容、数据库备份或有效凭据。AI 功能需自行配置。请勿提交 .env、证书、上传文件和签名密钥。
