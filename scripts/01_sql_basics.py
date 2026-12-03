"""实验 0-2：用 SQL 做增删改查、多表 JOIN、聚合统计和事务。

以"图书借阅"为业务背景，建 4 张有真实关联的表：

    category 类别 ──< book 图书 ──< borrow 借阅记录 >── reader 读者

覆盖实验 0 要求的：建表（主键/外键/CHECK/索引）、插入、修改、删除、
条件查询、多表 JOIN、GROUP BY 统计、事务提交与回滚。

    python 01_sql_basics.py
"""

import common

DB = "lab1_lib"

conn = common.connect("test")
cur = conn.cursor()

print("\n===== 1. 建库、建表（主键 / 外键 / CHECK / 索引）=====")
cur.execute(f"DROP DATABASE IF EXISTS {DB}")
cur.execute(f"CREATE DATABASE {DB}")
cur.execute(f"USE {DB}")
conn.commit()

cur.execute(
    """
    CREATE TABLE category (
        cat_id   INT PRIMARY KEY,
        name     VARCHAR(30) NOT NULL UNIQUE,
        remark   VARCHAR(200)
    )
    """
)
cur.execute(
    """
    CREATE TABLE book (
        book_id     INT PRIMARY KEY AUTO_INCREMENT,
        title       VARCHAR(100) NOT NULL,
        author      VARCHAR(50)  NOT NULL,
        cat_id      INT          NOT NULL,
        price       DECIMAL(8,2) NOT NULL DEFAULT 0,
        total       INT          NOT NULL DEFAULT 0,
        available   INT          NOT NULL DEFAULT 0,
        CONSTRAINT fk_book_cat FOREIGN KEY (cat_id) REFERENCES category(cat_id),
        CONSTRAINT ck_book_stock CHECK (available >= 0 AND available <= total)
    )
    """
)
cur.execute("CREATE INDEX idx_book_title ON book(title)")
cur.execute("CREATE INDEX idx_book_cat ON book(cat_id)")
cur.execute(
    """
    CREATE TABLE reader (
        reader_id   INT PRIMARY KEY AUTO_INCREMENT,
        name        VARCHAR(50) NOT NULL,
        phone       VARCHAR(20),
        max_borrow  INT NOT NULL DEFAULT 3,
        status      VARCHAR(10) NOT NULL DEFAULT '正常'
    )
    """
)
cur.execute(
    """
    CREATE TABLE borrow (
        borrow_id   INT PRIMARY KEY AUTO_INCREMENT,
        book_id     INT NOT NULL,
        reader_id   INT NOT NULL,
        borrow_date DATE NOT NULL,
        due_date    DATE NOT NULL,
        return_date DATE,
        status      VARCHAR(10) NOT NULL DEFAULT '借出',
        CONSTRAINT fk_borrow_book   FOREIGN KEY (book_id)   REFERENCES book(book_id),
        CONSTRAINT fk_borrow_reader FOREIGN KEY (reader_id) REFERENCES reader(reader_id)
    )
    """
)
cur.execute("CREATE INDEX idx_borrow_reader ON borrow(reader_id, status)")
conn.commit()
print("已建表：category / book / reader / borrow，并建立 3 个普通索引")

print("\n===== 2. 插入测试数据 =====")
cur.execute(
    "INSERT INTO category VALUES (1,'科幻','想象类文学'),(2,'科技','计算机与人工智能'),(3,'教材','课程教材')"
)
cur.execute(
    """
    INSERT INTO book(title,author,cat_id,price,total,available) VALUES
      ('三体','刘慈欣',1,45.00,5,5),
      ('银河帝国：基地','阿西莫夫',1,39.80,3,3),
      ('人工智能简史','尼克',2,68.00,4,4),
      ('数据库系统概论','王珊',3,52.00,10,10)
    """
)
cur.execute(
    "INSERT INTO reader(name,phone,max_borrow,status) VALUES "
    "('张三','13800000001',3,'正常'),('李四','13800000002',2,'正常')"
)
conn.commit()
common.rows(cur, "SELECT book_id,title,author,total,available FROM book ORDER BY book_id", "图书列表")

print("\n===== 3. 修改与删除 =====")
common.run(cur, "UPDATE book SET price = price * 0.9 WHERE cat_id = 3", "教材打九折")
common.rows(cur, "SELECT title, price FROM book WHERE cat_id = 3", "改价结果")

print("\n--- 删除：先插一条临时读者再删掉 ---")
common.run(cur, "INSERT INTO reader(name,phone,max_borrow,status) VALUES ('临时用户','13900000000',1,'正常')")
common.run(cur, "DELETE FROM reader WHERE name = '临时用户'")
common.rows(cur, "SELECT reader_id, name FROM reader", "删除后剩余读者")

print("\n===== 4. 多表 JOIN：每本书的类别名 + 当前借出数量 =====")
common.rows(
    cur,
    """
    SELECT b.book_id, b.title, c.name AS category, b.available,
           COUNT(r.borrow_id) AS borrow_times
    FROM book b
    JOIN category c ON b.cat_id = c.cat_id
    LEFT JOIN borrow r ON r.book_id = b.book_id
    GROUP BY b.book_id, b.title, c.name, b.available
    ORDER BY borrow_times DESC, b.book_id
    """,
    "三表 LEFT JOIN + 分组",
)

print("\n===== 5. 聚合统计：各类别藏书量 / 库存 =====")
common.rows(
    cur,
    """
    SELECT c.name AS category,
           COUNT(*)              AS book_kinds,
           SUM(b.total)          AS total_copies,
           SUM(b.available)      AS available_copies,
           ROUND(AVG(b.price),2) AS avg_price
    FROM book b JOIN category c ON b.cat_id = c.cat_id
    GROUP BY c.name
    HAVING SUM(b.total) >= 3
    ORDER BY total_copies DESC
    """,
    "GROUP BY + HAVING",
)

print("\n===== 6. 事务：借书要么全成功，要么全回滚 =====")


def borrow_book(book_id: int, reader_id: int, days: int = 30):
    """借书事务：扣库存 + 写借阅记录，任一步失败就回滚。"""
    conn.begin()
    try:
        cur.execute("SELECT available, title FROM book WHERE book_id = %s FOR UPDATE" % book_id)
        row = cur.fetchone()
        if row is None:
            raise ValueError("图书不存在")
        available, title = row
        if available <= 0:
            raise ValueError(f"《{title}》已无可借库存")

        cur.execute(
            "INSERT INTO borrow(book_id, reader_id, borrow_date, due_date, status) "
            "VALUES (%s, %s, CURDATE(), DATE_ADD(CURDATE(), INTERVAL %d DAY), '借出')" % (book_id, reader_id, days)
        )
        cur.execute("UPDATE book SET available = available - 1 WHERE book_id = %s" % book_id)
        conn.commit()
        print(f"[借书成功] reader={reader_id} book={title}")
    except Exception as exc:  # noqa: BLE001
        conn.rollback()
        print(f"[借书失败，已回滚] {exc}")


common.rows(cur, "SELECT book_id, title, available FROM book WHERE book_id = 1", "借书前 库存")
borrow_book(1, 1)
common.rows(cur, "SELECT book_id, title, available FROM book WHERE book_id = 1", "借书后 库存（应 -1）")
common.rows(cur, "SELECT borrow_id, book_id, reader_id, status FROM borrow", "借阅记录（应 +1）")

print("\n--- 异常场景：把《银河帝国：基地》库存改成 0 再借，事务应回滚 ---")
common.run(cur, "UPDATE book SET available = 0 WHERE book_id = 2")
conn.commit()
before = common.rows(cur, "SELECT COUNT(*) FROM borrow", "借阅记录条数（前）")[0][0]
borrow_book(2, 1)
after = common.rows(cur, "SELECT COUNT(*) FROM borrow", "借阅记录条数（后，应不变）")[0][0]
print("一致性检查:", "通过" if before == after else "失败！出现了脏数据")

print("\n===== 7. 索引的作用：看执行计划 =====")
common.rows(cur, "EXPLAIN SELECT * FROM book WHERE title = '三体'", "走 idx_book_title 索引")
common.rows(cur, "EXPLAIN SELECT * FROM borrow WHERE reader_id = 1 AND status = '借出'", "走 idx_borrow_reader 联合索引")

conn.close()
print("\n[完成] SQL 基础部分结束。")
