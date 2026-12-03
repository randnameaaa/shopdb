# Git 协作速查（两个人够用）

> 目标：不背命令，照着敲。出问题先 `git status` 看自己在哪一步。

## 0. 第一次准备（每人一次）

```bash
git clone <仓库地址>
cd shopdb

python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt

cp .env.example .env            # 然后填自己的数据库地址和密码
```

`.env` 不会被提交，两个人的密码各写各的。

```bash
git config --global user.name  "你的名字"
git config --global user.email "你的邮箱"
```

## 1. 每天开工前

```bash
git checkout main
git pull
```

先拉最新代码，再开自己的分支。

## 2. 做功能：开分支

```bash
git checkout -b feature/product-api
```

分支名用 `feature/xxx`，一个人一个功能，别在主分支上直接改。

## 3. 改完提交

```bash
git status                      # 看改了哪些文件
git add .                       # 或 git add 具体文件
git commit -m "feat: 商品列表接口"
```

提交信息前缀：`feat:` 新功能、`fix:` 修 bug、`docs:` 文档、`chore:` 杂项。

## 4. 推到远端

```bash
git push -u origin feature/product-api
```

第一次推会提示创建 PR 的链接，点进去，写清楚改了什么，让另一个人 review。

## 5. 合并

- 另一个人在 GitHub 上点 **Review → Approve**；
- 再点 **Merge pull request**；
- 本地切回 main 拉最新：

```bash
git checkout main
git pull
```

## 6. 两个人的分支冲突了怎么办

先在本地把 main 合进自己的分支：

```bash
git checkout feature/product-api
git pull origin main
```

冲突的文件会被标出来（`<<<<<<<` / `=======` / `>>>>>>>`），手工改完：

```bash
git add 冲突的文件
git commit -m "merge: 解决与 main 的冲突"
git push
```

> 减少冲突的办法：**别两个人同时改同一个文件**。按目录分工（一人 `app/routers/`，一人 `app/services/`），或者改之前先在群里说一声。

## 7. 常用回退

```bash
git restore 文件名              # 撤销还没 add 的修改
git restore --staged 文件名     # 撤销 add
git log --oneline -10           # 看最近提交
git diff                        # 看改了什么
```

已经 commit 但没 push，想改提交信息：

```bash
git commit --amend -m "新的信息"
```

## 8. 红线（做了很难救）

- **不要** `git push -f` 到 main；
- **不要**提交 `.env`、密码、`.venv`、`data/`（`.gitignore` 已挡住，但别手动 `git add -f`）；
- **不要**两个人同时改 `sql/schema.sql`，改之前说一声。
