#!/usr/bin/env bash
# 在 Ubuntu 云服务器上一键部署 SeekDB（Docker，幂等，可重复执行）
#
# 用法：
#   sudo ROOT_PASSWORD='你的强密码' bash deploy_seekdb_docker.sh
#
# 可选环境变量：
#   ROOT_PASSWORD   必填，root@sys 的密码
#   PORT            宿主机端口，默认 2881
#   BIND            监听地址，默认 127.0.0.1（只允许本机/SSH 隧道；填 0.0.0.0 则公网可连）
#   MEMORY_LIMIT    容器内存限制，默认 2G（2G 小机器建议 1G）
#   CPU_COUNT       CPU 配额，默认 2
#   DATA_DIR        宿主机数据目录，默认 /opt/seekdb
#   CONTAINER       容器名，默认 seekdb
#   IMAGE           镜像，默认 oceanbase/seekdb
#
# 示例（公网直连，务必配合安全组白名单）：
#   sudo BIND=0.0.0.0 ROOT_PASSWORD='xxx' bash deploy_seekdb_docker.sh

set -euo pipefail

PORT="${PORT:-2881}"
BIND="${BIND:-127.0.0.1}"
MEMORY_LIMIT="${MEMORY_LIMIT:-2G}"
CPU_COUNT="${CPU_COUNT:-2}"
DATA_DIR="${DATA_DIR:-/opt/seekdb}"
CONTAINER="${CONTAINER:-seekdb}"
IMAGE="${IMAGE:-oceanbase/seekdb}"

if [[ -z "${ROOT_PASSWORD:-}" ]]; then
  echo "[错误] 必须设置 ROOT_PASSWORD，例如："
  echo "       sudo ROOT_PASSWORD='MyStr0ngPwd' bash $0"
  exit 1
fi

echo "==> 检查环境"
command -v docker >/dev/null 2>&1 || {
  echo "    未检测到 Docker，开始安装 ..."
  curl -fsSL https://get.docker.com | sh
  systemctl enable --now docker
}
ARCH="$(uname -m)"
echo "    架构: $ARCH    Docker: $(docker --version | cut -d, -f1)"
if [[ "$ARCH" != "x86_64" && "$ARCH" != "aarch64" ]]; then
  echo "[警告] 架构 $ARCH 未验证，可能拉不到镜像"
fi

AVAIL_MEM_MB=$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)
echo "    可用内存: ${AVAIL_MEM_MB} MB"
if [[ "$AVAIL_MEM_MB" -lt 1800 ]]; then
  echo "[警告] 可用内存不足 2G，容器可能启动失败；建议 MEMORY_LIMIT=1G 并关闭其他服务"
fi

echo "==> 拉取镜像 $IMAGE（失败会自动换 quay.io / ghcr.io）"
if ! docker pull "$IMAGE"; then
  for alt in "quay.io/oceanbase/seekdb" "ghcr.io/oceanbase/seekdb"; do
    echo "    重试: $alt"
    if docker pull "$alt"; then IMAGE="$alt"; break; fi
  done
fi

echo "==> 准备数据目录 $DATA_DIR"
mkdir -p "$DATA_DIR"

if docker ps -a --format '{{.Names}}' | grep -qx "$CONTAINER"; then
  echo "==> 已存在容器 $CONTAINER，直接启动"
  docker start "$CONTAINER" >/dev/null
else
  echo "==> 启动新容器 $CONTAINER"
  docker run -d --name "$CONTAINER" \
    -p "${BIND}:${PORT}:2881" \
    -e ROOT_PASSWORD="$ROOT_PASSWORD" \
    -e MEMORY_LIMIT="$MEMORY_LIMIT" \
    -e CPU_COUNT="$CPU_COUNT" \
    -v "$DATA_DIR:/var/lib/oceanbase" \
    --restart unless-stopped \
    "$IMAGE" >/dev/null
fi

echo "==> 等待 seekdb 就绪（首次 bootstrap 需要 30~60 秒）"
READY=0
for i in $(seq 1 60); do
  sleep 3
  # 用 bash 的 /dev/tcp 探活，不依赖容器里有没有 mysql 客户端
  if (echo >"/dev/tcp/127.0.0.1/${PORT}") >/dev/null 2>&1; then
    READY=1
    echo "    就绪（约 $((i * 3)) 秒）"
    break
  fi
  if ! docker ps --format '{{.Names}}' | grep -qx "$CONTAINER"; then
    echo "[失败] 容器已退出，查看日志：docker logs $CONTAINER"
    docker logs --tail 30 "$CONTAINER" || true
    exit 1
  fi
done

if [[ "$READY" != "1" ]]; then
  echo "[超时] 容器在跑但端口连不上，查看日志：docker logs -f $CONTAINER"
  exit 1
fi

# 容器里通常自带 mysql 客户端；没有就跳过，不影响使用
docker exec "$CONTAINER" mysql -h127.0.0.1 -uroot -P2881 -p"$ROOT_PASSWORD" \
  -e "SELECT VERSION() AS seekdb_version;" 2>/dev/null \
  || echo "    （容器内无 mysql 客户端，跳过版本查询，不影响使用）"

cat <<EOF

================= 部署完成 =================
容器名   : $CONTAINER
镜像     : $IMAGE
监听     : ${BIND}:${PORT} -> 容器 2881
数据目录 : $DATA_DIR
用户     : root@sys
密码     : （你设置的那个）

下一步（在 Windows 上）：

  # 推荐：SSH 隧道，不开公网端口
  ssh -N -L ${PORT}:127.0.0.1:2881 root@<服务器公网IP>

  # 然后另开一个 PowerShell：
  \$env:SEEKDB_BACKEND="server"
  \$env:SEEKDB_HOST="127.0.0.1"
  \$env:SEEKDB_PORT="${PORT}"
  \$env:SEEKDB_PASSWORD="<你的密码>"

  python 远程连接测试.py

安全提醒：
  * 默认只监听 127.0.0.1，公网连不上是正常的；
  * 若改成 BIND=0.0.0.0，务必在云安全组把 ${PORT} 端口限制为你的家宽 IP；
  * 不要用空密码对公网开放，SeekDB 会被扫描器在数小时内爆破。
============================================
EOF
