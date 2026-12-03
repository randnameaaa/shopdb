# app/

业务系统（阶段三）。目前为空，先占位，避免组员不知道代码该放哪。

计划结构：

```text
app/
├── main.py            ← FastAPI 入口，挂路由、模板、静态文件
├── config.py          ← 读取 .env（复用 scripts/common.py 的思路，不硬编码凭据）
├── db.py              ← 连接池 / 事务上下文管理器
├── auth.py            ← 登录、会话、角色装饰器
├── routers/
│   ├── products.py    ← 商品列表、详情、增改
│   ├── stock.py       ← 入库、出库、流水
│   ├── search.py      ← 语义检索接口
│   └── stats.py       ← 统计与预警
├── services/
│   ├── stock_service.py   ← 出入库事务（锁行 → 校验 → 扣减 → 写单）
│   └── search_service.py  ← 向量化 + 检索 + 回表 + 兜底
├── templates/         ← Jinja2 页面
└── static/            ← CSS / JS / 图片
```

约定：

- 事务只在 service 层开，router 不直接写 SQL。
- 所有权限校验在服务端做，前端隐藏按钮不算。
- 任何异常都转成统一 JSON / 友好页面，不能把堆栈抛给用户。
