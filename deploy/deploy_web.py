"""
把 Web 应用部署到云服务器（Ubuntu）。

本地执行：
    DEPLOY_HOST=... DEPLOY_USER=ubuntu DEPLOY_PASSWORD=... python _deploy/deploy_web.py

做的事：
1. 打包 app/ sql/ requirements.txt
2. 上传并解压到 /opt/shopdb
3. 建 venv 装依赖
4. 写 .env（600 权限）
5. 注册 systemd 服务 shopdb，开机自启
6. 本机 curl 健康检查
"""

from __future__ import annotations

import os
import secrets
import sys
import tarfile
import tempfile
import time

import paramiko

HOST = os.environ["DEPLOY_HOST"]
USER = os.environ.get("DEPLOY_USER", "ubuntu")
PASSWORD = os.environ.get("DEPLOY_PASSWORD", "")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
EMBEDDING_PROVIDER = os.environ.get("EMBEDDING_PROVIDER", "local_hash")
EMBEDDING_BASE_URL = os.environ.get(
    "EMBEDDING_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"
)
EMBEDDING_API_KEY = os.environ.get("EMBEDDING_API_KEY", "")
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "text-embedding-v3")
EMBEDDING_DIM = os.environ.get("EMBEDDING_DIM", "1024")
REMOTE_DIR = "/opt/shopdb"
PORT = 8000

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARBALL = os.path.join(tempfile.gettempdir(), "shopdb_app.tar.gz")


def build_tarball() -> None:
    with tarfile.open(TARBALL, "w:gz") as tar:
        for name in ("app", "sql", "scripts", "requirements.txt", "requirements-web.txt"):
            tar.add(os.path.join(ROOT, name), arcname=name)
    print(f"[本地] 打包完成 {os.path.getsize(TARBALL) / 1024:.0f} KB")


def run(client, cmd: str, timeout: int = 1800) -> str:
    stdin, stdout, stderr = client.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    code = stdout.channel.recv_exit_status()
    if out.strip():
        print(out.strip()[-3000:])
    if code != 0:
        print(f"[stderr] {err.strip()[-2000:]}")
        raise RuntimeError(f"命令失败({code}): {cmd[:80]}")
    return out


def main() -> int:
    build_tarball()

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, username=USER, password=PASSWORD, timeout=20,
                   look_for_keys=False, allow_agent=False)

    print("[1/6] 准备目录")
    run(client, f"sudo mkdir -p {REMOTE_DIR} && sudo chown -R {USER}:{USER} {REMOTE_DIR}")

    print("[2/6] 上传并解压")
    sftp = client.open_sftp()
    sftp.put(TARBALL, "/tmp/shopdb_app.tar.gz")
    sftp.close()
    run(client, f"tar xzf /tmp/shopdb_app.tar.gz -C {REMOTE_DIR} && ls {REMOTE_DIR}")

    print("[3/6] 创建虚拟环境并安装依赖")
    run(client, f"test -d {REMOTE_DIR}/venv || python3 -m venv {REMOTE_DIR}/venv", timeout=300)
    run(client,
        f"{REMOTE_DIR}/venv/bin/pip install -q --upgrade pip -i https://pypi.tuna.tsinghua.edu.cn/simple && "
        f"{REMOTE_DIR}/venv/bin/pip install -q -r {REMOTE_DIR}/requirements-web.txt "
        f"-i https://pypi.tuna.tsinghua.edu.cn/simple",
        timeout=1800)
    run(client, f"{REMOTE_DIR}/venv/bin/python -c \"import fastapi,uvicorn,jinja2,pymysql;print('deps ok')\"")

    print("[4/6] 写 .env")
    # 先读服务器上已有配置，避免每次部署把 Embedding 配置和会话密钥覆盖回默认值
    sftp = client.open_sftp()
    remote_env: dict[str, str] = {}
    try:
        with sftp.file(f"{REMOTE_DIR}/.env", "r") as f:
            for line in f.read().decode("utf-8", "replace").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    remote_env[k.strip()] = v.strip()
    except IOError:
        pass
    sftp.close()

    def pick(name: str, default: str = "") -> str:
        """本地环境变量 > 服务器已有配置 > 默认值。"""
        return os.environ.get(name) or remote_env.get(name) or default

    app_secret = pick("APP_SECRET_KEY") or secrets.token_hex(32)
    env = f"""SEEKDB_BACKEND=server
SEEKDB_HOST=127.0.0.1
SEEKDB_PORT=2881
SEEKDB_USER=root
SEEKDB_TENANT=sys
SEEKDB_PASSWORD={DB_PASSWORD}
SEEKDB_DATABASE=shopdb
APP_SECRET_KEY={app_secret}
EMBEDDING_PROVIDER={pick("EMBEDDING_PROVIDER", "local_hash")}
EMBEDDING_BASE_URL={pick("EMBEDDING_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")}
EMBEDDING_API_KEY={pick("EMBEDDING_API_KEY", "")}
EMBEDDING_MODEL={pick("EMBEDDING_MODEL", "text-embedding-v3")}
EMBEDDING_DIM={pick("EMBEDDING_DIM", "1024")}
EMBEDDING_SEND_DIMENSIONS={pick("EMBEDDING_SEND_DIMENSIONS", "false")}
"""
    # 服务器上手工加的其它变量（如 SEARCH_SEM_FLOOR 调参）原样保留
    generated = {line.split("=", 1)[0] for line in env.splitlines() if "=" in line}
    extra = [
        f"{k}={v}"
        for k, v in remote_env.items()
        if k not in generated and not k.startswith("SEEKDB_")
    ]
    if extra:
        env += "\n".join(extra) + "\n"
        print(f"    保留服务器自定义变量 {len(extra)} 个")

    sftp = client.open_sftp()
    with sftp.file(f"{REMOTE_DIR}/.env.tmp", "w") as f:
        f.write(env)
    sftp.close()
    # 关键：属主必须是运行服务的用户，否则 systemd 读不到 .env
    run(client, f"mv {REMOTE_DIR}/.env.tmp {REMOTE_DIR}/.env && "
                f"chown {USER}:{USER} {REMOTE_DIR}/.env && chmod 600 {REMOTE_DIR}/.env")

    print("[5/6] 注册 systemd 服务")
    unit = f"""[Unit]
Description=ShopDB Web (FastAPI)
After=network.target docker.service

[Service]
User={USER}
WorkingDirectory={REMOTE_DIR}
EnvironmentFile={REMOTE_DIR}/.env
ExecStart={REMOTE_DIR}/venv/bin/uvicorn app.main:app --host 0.0.0.0 --port {PORT} --workers 1
Restart=always
RestartSec=3
StandardOutput=append:/var/log/shopdb.log
StandardError=append:/var/log/shopdb.log

[Install]
WantedBy=multi-user.target
"""
    sftp = client.open_sftp()
    with sftp.file("/tmp/shopdb.service", "w") as f:
        f.write(unit)
    sftp.close()
    run(client, "sudo mv /tmp/shopdb.service /etc/systemd/system/shopdb.service && "
                "sudo systemctl daemon-reload && sudo systemctl enable shopdb >/dev/null && "
                "sudo systemctl restart shopdb")

    print("[6/6] 健康检查")
    for _ in range(20):
        time.sleep(2)
        out = run(client, f"curl -s -m 3 -o /dev/null -w '%{{http_code}}' http://127.0.0.1:{PORT}/healthz || true")
        if "200" in out:
            print("[OK] 服务已启动")
            break
    run(client, f"systemctl is-active shopdb; curl -s -m 5 http://127.0.0.1:{PORT}/healthz; echo")
    run(client, f"ss -lnt | grep {PORT} || true")

    client.close()
    print(f"\n部署完成：http://{HOST}:{PORT}/  （需要在安全组放行 TCP {PORT}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
